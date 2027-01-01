"""Break one thing at a time in a copy, and see that a test refuses it. The unbroken ones run first.

    python3 break.py [words of the ones to run]
"""
import os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
R = lambda a, z: (a, z)
MACHINES = {'order': 'nobody pays for nothing, and nobody sits for free', 'draft': 'the newest text is what is kept'}
IN_A_MACHINE = [
('order','a kind of state not in saved',[R('                r#"{"seat":{"_tag":"Sold"},"charge":{"_tag":"Taken","receipt":"a"}}"#,\n','')]),
('order','a kind of job not in saved',[R('                r#"{"_tag":"GiveBack","receipt":"a"}"#,\n','')]),
('order','a job that nothing asks for',[R('OnItsWay, NoSeat }','OnItsWay, NoSeat, Never }')]),
('order','a field renamed','again>twice'),
('order','a job renamed that may be owed','GiveBack>PayBack'),
('order','a table with a name for SQL',[R('table: "orders"','table: "orders; drop table x"')]),
('order','hold runs out while the bank has it',[R('(.Held { .. }, .Asked { .. }, .Late) => Order { seat: .Held { until: now.plus(900_000) }, ..s },','(.Held { .. }, .Asked { .. }, .Late) => Order { seat: .Free, ..s },')]),
('order','paid, and the seat forgotten',[R('Order { seat: .Sold, charge: .Taken { receipt } }','Order { charge: .Taken { receipt }, ..s }')]),
('order','given back without giving',[R('{ jobs.push(.GiveBack { receipt }); Order.start() }','Order.start()')]),
('order','a number in an event',[R('Refused, Late }','Refused, Late, Code { code: u64 } }')]),
('order','a number with no end',[R('pub charge: Charge }','pub charge: Charge, pub tries: u64 = 0 }')]),
('order','A LAW THAT CATCHES NOTHING',[R('.HeldWhileTheBankHasIt => from.charge is .Asked { .. } && to.seat is .Free','.HeldWhileTheBankHasIt => from.charge is .Asked { .. } && from.seat is .Free')]),
('order','a second payment kept, and nobody told',[R('            (_, .Taken { receipt }, .Paid { receipt: second }) if second != receipt => { jobs.push(.GiveBack { receipt: second }); s },\n','')]),
('order','a law with no end',[R('    NoMoneyIsForgotten,\n}','    NoMoneyIsForgotten,\n    Counts { n: u64 },\n}'),R('            .NoMoneyIsForgotten =>','            .Counts { .. } => false,\n            .NoMoneyIsForgotten =>')]),
('order','an event that every state ignores',[R('Refused, Late }','Refused, Late, Unheard }'),R('[.Leave, .Refused, .Late]','[.Leave, .Refused, .Late, .Unheard]'),R('[.Hold, .Refused]','[.Hold, .Refused, .Unheard]'),R('=> [.Hold],','=> [.Hold, .Unheard],'),R('[.Paid { receipt: machine.any }, .Refused, .Late]','[.Paid { receipt: machine.any }, .Refused, .Late, .Unheard]')]),
('order','a state that opens as another',[R('pub charge: Charge }','pub charge: Charge, @std.Json(omit_empty) pub mark: Option<bool> = .Some(true) }'),R('.Hold) => Order {','.Hold) => Order { mark: .None,')]),
('order','a job that opens as another',[R('Say { why: Why }','Say { why: Why, @std.Json(omit_empty) mark: Option<bool> = .Some(true) }'),R('.Say { why: .NoSeat }','.Say { why: .NoSeat, mark: .None }')]),
('order','a job forgotten',[R('                jobs.push(.Ask { ask })\n','')]),
('order','a job about another id',[R('jobs.push(.Ask { ask: next })','jobs.push(.Ask { ask })')]),
('order','another job than the one it owes',[R('jobs.push(.Say { why: .NoSeat })','jobs.push(.Say { why: .AlreadyPaid })')]),
('order','it comes again at once',[R('(.Held { .. }, .Asked { .. }, .Late) => Order { seat: .Held { until: now.plus(900_000) }, ..s },','(.Held { until }, .Asked { .. }, .Late) => Order { seat: .Held { until }, ..s },')]),
('draft','a job forgotten the second time',[R('if turn.newer(last) => { jobs.push(.Keep); ','if turn.newer(last) => { ')]),
('draft','an older one wins',[R('if turn.newer(last) =>','=>'),R('[.Wrote { turn: machine.Turn.new(0) }]','[]')]),
('draft','an event forgotten in one state',[R('(.Saved { .. }, .Clear) => .Empty,','')]),
('order','UNPROVED: made by hand',None),('order','UNPROVED: a state put in',None),
]
HAND = {
'UNPROVED: made by hand': 'let p = machine.Proved<order.Order, order.Event, order.Job, order.Law> { kinds: std.Set.new<str>(), moves: "", table: .None }',
'UNPROVED: a state put in': 'let h = machine.Held<order.Order> { at: std.Default.default() }'}
TIC = r'''/// Two times that wake each other, so that it never gets to what it was told.
namespace tictoc
@derive(Copy, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag")
pub enum Clocked { Tic { until: machine.Due }, Toc { until: machine.Due }, Off }
@derive(Copy, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag")
pub enum Event { Start, Tic, Toc, Stop }
@derive(Copy, Eq, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag")
pub enum Job { Nothing }
@derive(Copy, std.Show, std.Draw)
pub enum Law { StopStops }
impl machine.Machine<Event, Job, Law> for Clocked {
    fn start() -> Self { .Off }
    fn on(s: Self, e: Event, now: machine.Now, mut _jobs: Vec<Job>) -> Self {
        match (s, e) {
            (.Off, .Start) => .Tic { until: now.plus(5) },
            (.Tic { until }, .Tic) => .Toc { until },
            (.Toc { until }, .Toc) => .Tic { until },
            (.Tic { .. } | .Toc { .. }, .Stop) => .Off,
            _ => s,
        }
    }
    fn due(s: Self) -> Vec<(machine.Due, Event)> { match s { .Tic { until } => [(until, .Tic)], .Toc { until } => [(until, .Toc)], .Off => [] } }
    fn ignores(s: Self) -> Vec<Event> { match s { .Off => [.Tic, .Toc, .Stop], .Tic { .. } => [.Toc, .Start], .Toc { .. } => [.Tic, .Start] } }
    fn breaks(law: Law, _from: Self, e: Event, to: Self, _jobs: Vec<Job>) -> bool { match law { .StopStops => e is .Stop && !(to is .Off) } }
}
test "tic toc" { let _ = machine.check<Clocked, Event, Job, Law>() }
'''
# Wrong only when all five ids differ. The proof has four, so it has to say that this is too many.
FIVE = r'''/// Five ids at once: wrong only when all five differ, which four ids can not show.
namespace five
@derive(Copy, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag", deny_unknown_fields)
pub enum Five { None, All { a: machine.Id, b: machine.Id, c: machine.Id, d: machine.Id } }
@derive(Copy, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag", deny_unknown_fields)
pub enum Event { Set { a: machine.Id, b: machine.Id, c: machine.Id, d: machine.Id }, Fifth { e: machine.Id }, Clear }
@derive(Copy, Eq, std.Show, std.Draw, std.Json)
pub enum Job { Nothing }
@derive(Copy, std.Show, std.Draw)
pub enum Law { OnlyItsOwnClears }
fn apart(a: machine.Id, b: machine.Id, c: machine.Id, d: machine.Id, e: machine.Id) -> bool {
    a != b && a != c && a != d && a != e && b != c && b != d && b != e && c != d && c != e && d != e
}
impl machine.Machine<Event, Job, Law> for Five {
    fn start() -> Self { .None }
    fn on(s: Self, e: Event, _now: machine.Now, mut _jobs: Vec<Job>) -> Self {
        match (s, e) {
            (.None, .Set { a, b, c, d }) => .All { a, b, c, d },
            (.All { a, .. }, .Fifth { e }) if e == a => .None,
            (.All { a, b, c, d }, .Fifth { e }) if apart(a, b, c, d, e) => .None,
            (.All { .. }, .Clear) => .None,
            _ => s,
        }
    }
    fn ignores(s: Self) -> Vec<Event> {
        match s { .None => [.Fifth { e: machine.any }, .Clear], .All { .. } => [.Set { a: machine.any, b: machine.any, c: machine.any, d: machine.any }, .Fifth { e: machine.any }] }
    }
    fn breaks(_law: Law, from: Self, e: Event, to: Self, _jobs: Vec<Job>) -> bool {
        from is .All { a, .. } && e is .Fifth { e: other } && other != a && to is .None
    }
}
test "five ids" { let _ = machine.check<Five, Event, Job, Law>() }
'''
# Each has to be refused for its own reason, and not because the change itself is broken.
WHY = {
'a kind of state not in saved': 'it can be saved as', 'a kind of job not in saved': 'it can owe', 'a field renamed': 'does not open any more',
'a job renamed that may be owed': 'may still be owed', 'a table with a name for SQL': 'a table is named', 'hold runs out while the bank has it': 'it breaks HeldWhile',
'paid, and the seat forgotten': 'it breaks PaidAndSold', 'given back without giving': 'it breaks GivenBack', 'a number in an event': 'an event holds a number',
'a number with no end': 'a state holds a number', 'A LAW THAT CATCHES NOTHING': 'it says nothing', 'a second payment kept, and nobody told': 'it breaks NoMoney',
'a law with no end': 'a law holds a number', 'an event that every state ignores': 'no state answers', 'a state that opens as another': 'opens as something else',
'a job that opens as another': 'the job', 'an older one wins': 'it breaks TheNewestStays', 'an event forgotten in one state': 'does not say so', 'made by hand': 'sealed',
'a state put in': 'sealed', 'more ids at once than it is tried with': 'more ids at once',
'it comes again at once': 'comes again at once', 'two times that wake each other': 'comes again at once'}
# These no rule refuses: they are seen in the list of moves, as one line that is another.
WHY |= {
'a job forgotten': '+Held @due Unasked on Pay #1 -> Held @due Asked #1', 'a job about another id': 'Asked #2 again + Ask #1',
'another job than the one it owes': 'nothing asks for NoSeat', 'a job that nothing asks for': 'nothing asks for Never', 'a job forgotten the second time': '+Saved ~1 on Wrote ~2 -> Saved ~2'}
S, M = 'machine/saved.blood', 'machine/memory.blood'
T = ['machine.two tell it something, and either dies anywhere', 'machine.two tell it the same', 'machine.one tells it something while another does the jobs', 'machine.two do the jobs', 'order.a hold runs out by itself', 'order.one that cannot be opened stops nothing else, and is told', 'order.it is saved, and does what it owes', 'machine.sql.the tables say what the rows in memory say, whatever is asked in whatever order', 'draft.a move sees only its own jobs', 'order.a job is tried again with the same key, and no other has it', 'order.a job with no answer, or one that changes nothing, is done once', 'machine.sql.a job keeps its key, and no other has it', 'machine.one does a job while another tells it something']
IN_SAVING = [
('the revision is not looked at',M,'if row.revision == revision =>','if row.revision >= 0 && revision >= 0 =>',[0]),
('somebody else was first, and nobody notices',S,'        if same || Rows.save(m.place(), id, .Some(row.revision), text, m.due(held), [std.json.encode(j) for j in jobs], did)? { return (move held).at }','        let _ = Rows.save(m.place(), id, .Some(row.revision), text, m.due(held), [std.json.encode(j) for j in jobs], did)?\n        return (move held).at',[0]),
('the jobs are not kept with the row',S,'m.due(held), [std.json.encode(j) for j in jobs], did)?','m.due(held), [], did)?',[2]),
('done before it is done',S,'        let left: Option<str> = try {','        Rows.done(m.place(), owed.n)?\n        let left: Option<str> = try {',[2]),
('a job is never marked done',S,'.Done => { Rows.done(m.place(), owed.n)?; .None }','.Done => .None',[10]),
('its answer is saved, and the job is still owed',S,'.Some(e.clone()), .Some(owed.n))?','.Some(e.clone()), .None)?',[2]),
('its answer is saved, and then that it is done',S,'.Some(e.clone()), .Some(owed.n))?;','.Some(e.clone()), .None)?; Rows.done(m.place(), owed.n)?;',[2]),
('an answer that changes nothing, and the job is still owed',S,'jobs.len() == 0 && did is .None','jobs.len() == 0',[10]),
('another job is done with the key of the first',S,'std.json.decode<J>(owed.job)?, owed.key)','std.json.decode<J>(owed.job)?, owed.id)',[12]),
('SQL: done, and its answer was not saved','sql/tables.blood','if saved && did is .Some(n)','if did is .Some(n)',[7]),
('SQL: its answer is saved, and the job is still owed','sql/tables.blood','if saved && did is .Some(n)','if !saved && did is .Some(n)',[7]),
('SQL: another key each time','sql/tables.blood','set at = $again where','set at = $again, key = lower(hex(randomblob(16))) where',[11]),
('SQL: a key that another job has','sql/tables.blood','default (lower(hex(randomblob(16))))',"default 'a key'",[11]),
('SQL: a key that is the same in every database','sql/tables.blood','returning n, key, id, job','returning n, cast(n as text) as key, id, job',[11]),
('the deadline is not saved',S,'text, m.due(held), [std','text, .None, [std',[4]),
('a bad row stops the others',S,'Unknown { text } => undone.push("$id is $text: nothing that this machine can be"), _ => ? }','_ => ? }',[5]),
('a state that was never proved is opened',S,'    if !m.kinds.contains(kind(std.text.show(at))) { fail Unknown { text: text.clone() } }\n','',[5]),
('a second one replaces the first',M,'(.None, .None) =>','(_, .None) =>',[6]),
('a move sees the jobs of the one before','machine/machine.blood','Machine.on(h.at, e, now, mut own)','Machine.on(h.at, e, now, mut jobs)',[8]),
('SQL: the revision is not looked at','sql/tables.blood','where id = $id and revision = $revision','where id = $id and $revision >= 0',[7]),
('SQL: a deadline a moment late','sql/tables.blood','where due <= $now','where due < $now',[7]),
('SQL: a job is not put off','sql/tables.blood','set at = $again where','set at = $again - $again where',[7]),
('SQL: the jobs of a row that was not saved','sql/tables.blood','        if saved { for','        if saved || !saved { for',[7]),
]


def run(name, change, cmd):
    d = os.path.join(TMP, re.sub('[^A-Za-z]+', '-', name))
    shutil.copytree(HERE, d, ignore=shutil.ignore_patterns('.blood'))
    if os.path.isdir(HERE + '/.blood/pkgs'): shutil.copytree(HERE + '/.blood/pkgs', d + '/.blood/pkgs', symlinks=True)
    change(d)
    r = subprocess.run(cmd, cwd=d, capture_output=True, text=True); said = r.stdout + r.stderr
    lines = [l.strip() for l in said.split('\n')]
    keep = [l for l in lines if l.startswith('+') and ' -> ' in l] + [lines[i + 1] or l for i, l in enumerate(lines[:-1]) if 'assert failed' in l] + [l for l in lines if 'rejected' in l]
    shutil.rmtree(d)
    return name, r.returncode, (keep or [said[-300:]])[0][:300]


def put(d, f, pairs):
    p = f'{d}/{f}'; t = open(p).read()
    if isinstance(pairs, str):
        i = t.index('    fn saved()'); t = t[:i].replace(*pairs.split('>')) + t[i:]; pairs = []
    for a, z in pairs:
        assert t.count(a) == 1, (f, a, t.count(a)); t = t.replace(a, z)
    open(p, 'w').write(t)


def by_hand(d, name): open(f'{d}/examples/hand_tests.blood', 'w').write('namespace hand\ntest "by hand" { ' + HAND[name] + ' }\n')


todo = []
for m, name, change in IN_A_MACHINE:
    if change is None: todo.append((name, lambda d, n=name: by_hand(d, n), ['blood', 'check']))
    else: todo.append((f'{m}: {name}', lambda d, m=m, c=change: put(d, f'examples/{m}.blood', c), ['blood', 'test', f'{m}.{MACHINES[m]}']))
todo.append(('more ids at once than it is tried with', lambda d: open(d + '/examples/five_tests.blood', 'w').write(FIVE), ['blood', 'test', 'five.five ids']))
todo.append(('two times that wake each other', lambda d: open(d + '/examples/tictoc_tests.blood', 'w').write(TIC), ['blood', 'test', 'tictoc.tic toc']))
for name, f, a, z, tests in IN_SAVING:
    todo.append((name, lambda d, f=f, a=a, z=z: put(d, f, [(a, z)]), ['blood', 'test', T[tests[0]]]))
words = sys.argv[1:]
todo = [t for t in todo if not words or any(w in t[0] for w in words)]
whole = [('unbroken ' + t, lambda d: None, ['blood', 'test', t]) for t in T + [f'{m}.{t}' for m, t in MACHINES.items()]]

with tempfile.TemporaryDirectory() as TMP, ThreadPoolExecutor(5) as ex:
    for name, rc, why in ex.map(lambda t: run(*t), whole):
        if rc: sys.exit(f'{name} fails: {why}')
    print(f'{len(whole)} unbroken pass')
    missed = 0
    for name, rc, why in ex.map(lambda t: run(*t), todo):
        right = rc and WHY.get(name.split(': ')[-1], '') in why
        missed += not right
        print(('caught      ' if right else 'NOT CAUGHT  ') + name + ('\n            ' + why if rc else ''), flush=True)
print(f'{len(todo) - missed} of {len(todo)} caught')
sys.exit(missed > 0)
