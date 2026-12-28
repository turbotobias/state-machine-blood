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
('draft','an older one wins',[R('if turn.newer(last) =>','=>')]),
('draft','an event forgotten in one state',[R('(.Saved { .. }, .Clear) => .Empty,','')]),
('order','UNPROVED: made by hand',None),('order','UNPROVED: a state put in',None),
]
HAND = {
'UNPROVED: made by hand': 'let p = no.Proved<order.Order, order.Event, order.Job, order.Law> { kinds: std.Set.new<str>(), moves: "", table: .None }',
'UNPROVED: a state put in': 'let h = no.Held<order.Order> { at: std.Default.default() }'}
S, M = 'no/saved.blood', 'no/memory.blood'
T = ['no.two tell it something, and either dies anywhere', 'no.two tell it the same', 'no.one tells it something while another does the jobs', 'no.two do the jobs', 'order.a hold runs out by itself', 'order.one that cannot be opened stops nothing else, and is told', 'order.it is saved, and does what it owes', 'no.sql.the tables say what the rows in memory say, whatever is asked in whatever order']
IN_SAVING = [
('the revision is not looked at',M,'if row.revision == revision =>','if row.revision >= 0 && revision >= 0 =>',[0]),
('somebody else was first, and nobody notices',S,'[std.json.encode(j) for j in jobs])? { return held.at.clone() }','[std.json.encode(j) for j in jobs])? { return held.at.clone() }\n        return held.at.clone()',[0]),
('the jobs are not kept with the row',S,'m.due(held), [std.json.encode(j) for j in jobs])?','m.due(held), [])?',[2]),
('done before it is done',S,'        match work(owed.id, job) {','        Rows.done(m.place(), owed.n)?\n        match work(owed.id, job) {',[2]),
('done before its answer is saved',S,'            .Came { e } => try { let _','            .Came { e } => try { Rows.done(m.place(), owed.n)?; let _',[2]),
('a job is never marked done',S,'        Rows.done(m.place(), owed.n)?\n    }','    }',[2]),
('the deadline is not saved',S,'text, m.due(held), [std','text, .None, [std',[4]),
('a bad row stops the others',S,'Unknown { text } => undone.push("$id is $text: nothing that this machine can be"), _ => ? }','_ => ? }',[5]),
('a state that was never proved is opened',S,'    if !m.kinds.contains(kind(std.text.show(at), true)) { fail Unknown { text: text.clone() } }\n','',[5]),
('a second one replaces the first',M,'(.None, .None) =>','(_, .None) =>',[6]),
('SQL: the revision is not looked at','sql/tables.blood','where id = ?1 and revision = ?4','where id = ?1 and ?4 >= 0',[7]),
('SQL: a deadline a moment late','sql/tables.blood','where due <= ?1','where due < ?1',[7]),
('SQL: a job is not put off','sql/tables.blood','set at = ?1 where','set at = ?1 - ?1 where',[7]),
('SQL: the jobs of a row that was not saved','sql/tables.blood','        if rows == 1 {','        if rows >= 0 {',[7]),
]


def run(name, change, cmd):
    d = os.path.join(TMP, re.sub('[^A-Za-z]+', '-', name))
    shutil.copytree(HERE, d, ignore=shutil.ignore_patterns('.blood'))
    if os.path.isdir(HERE + '/.blood/pkgs'): shutil.copytree(HERE + '/.blood/pkgs', d + '/.blood/pkgs', symlinks=True)
    change(d)
    r = subprocess.run(cmd, cwd=d, capture_output=True, text=True); said = r.stdout + r.stderr
    keep = [l.strip() for l in said.split('\n') if ' != ""' in l or 'rejected' in l or 'assert failed' in l or 'first diff' in l]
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
        missed += rc == 0
        print(('caught      ' if rc else 'NOT CAUGHT  ') + name + ('\n            ' + why if rc else ''), flush=True)
print(f'{len(todo) - missed} of {len(todo)} caught')
sys.exit(missed > 0)
