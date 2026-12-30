# State machine for Blood

**Your compiler lets this through, but our state machine doesn’t.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/invitation-night.webp">
  <img src=".github/invitation-day.webp" width="840" alt="An invitation to dinner at Nora’s. It expired on Friday, and it still says: You’re in!">
</picture>

**No unintended state.** You write what something can be and what can happen to it, as Blood enums. Every event is tried in
every state before it may run.

An app keeps `loading`, `error`, `data` and `retrying` apart, and sixteen combinations exist where four mean something. The
other twelve are the bugs: the spinner over the result, the refund for what was never paid, the timer of the last attempt
that ends this one. Here they are one state, and a machine only runs after every event was tried in every state it can come
to. If one is not answered, or a law breaks, it is refused, with the shortest way there.

## Start

It needs Blood 0.0.26 or later.

```bash
blood pkg add github:turbotobias/state-machine-blood@v0.2.3 --path machine --caps Clock
```

To save in SQLite, `package.blood` holds these, and then `blood pkg lock`:

```blood
deps: [
    Dep { name: "machine", source: .Git { url: "https://github.com/turbotobias/state-machine-blood.git", tag: "v0.2.3", path: "machine" }, caps: [.Clock] },
    Dep { name: "machine.sql", source: .Git { url: "https://github.com/turbotobias/state-machine-blood.git", tag: "v0.2.3", path: "sql" }, caps: [.Clock, .Fs, .Stdio] },
    Dep { name: "sql", source: .Blood, caps: [.Clock] },
    Dep { name: "sql.sqlite", source: .Blood, caps: [.Clock, .Fs, .Stdio] },
],
grants: [Grant { via: ["sql.sqlite", "bsqlite"], caps: [.Clock, .Fs, .Stdio] }],
```

This is the invitation on the card. A machine is an enum and a few functions:

```blood
/// An invitation: it runs out after a week, and nobody gets in late.
namespace invite
@derive(Copy, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag", deny_unknown_fields)
pub enum Invite { New, Sent { until: machine.Due }, Accepted, Expired }
@derive(Copy, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag", deny_unknown_fields)
pub enum Event { Send, Accept, Late }
@derive(Copy, Eq, std.Show, std.Draw, std.Json)
@std.Json(tag: "_tag", deny_unknown_fields)
pub enum Job { Mail, Welcome }
@derive(Copy, std.Show, std.Draw)
pub enum Law { NobodyGetsInLate, OnlyGuestsAreWelcomed }

impl machine.Machine<Event, Job, Law> for Invite {
    fn start() -> Self { .New }
    /// What it is after `e`. What is to be done about it goes into `jobs`.
    fn on(s: Self, e: Event, now: machine.Now, mut jobs: Vec<Job>) -> Self {
        match (s, e) {
            (.New, .Send) => { jobs.push(.Mail); .Sent { until: now.plus(7 * 86_400_000) } },
            (.Sent { .. }, .Accept) => { jobs.push(.Welcome); .Accepted },
            (.Sent { .. }, .Late) => .Expired,
            _ => s,
        }
    }
    /// The times it waits for, and the event that comes at each.
    fn due(s: Self) -> Vec<(machine.Due, Event)> { match s { .Sent { until } => [(until, .Late)], _ => [] } }
    /// Every state says which events do nothing there. One too many or too few is refused.
    fn ignores(s: Self) -> Vec<Event> {
        match s { .New => [.Accept, .Late], .Sent { .. } => [.Send], .Accepted | .Expired => [.Send, .Accept, .Late] }
    }
    /// Where it may stay for good.
    fn ends(s: Self) -> bool { s is .Accepted | .Expired }
    /// The laws, each by what would break it.
    fn breaks(law: Law, from: Self, _e: Event, to: Self, jobs: Vec<Job>) -> bool {
        match law {
            .NobodyGetsInLate => from is .Expired && to is .Accepted,
            .OnlyGuestsAreWelcomed => !(to is .Accepted) && jobs.contains(.Welcome),
        }
    }
    /// Only for one that is saved: its table, and one of every kind of state and job ever written there.
    fn saved() -> Option<machine.Saved> {
        .Some(machine.Saved {
            table: "invites",
            states: [r#"{"_tag":"New"}"#, r#"{"_tag":"Sent","until":0}"#, r#"{"_tag":"Accepted"}"#, r#"{"_tag":"Expired"}"#],
            jobs: [r#"{"_tag":"Mail"}"#, r#"{"_tag":"Welcome"}"#],
        })
    }
}
```

`machine.prove` gives the machine, or fails with `Wrong` and the reason. Do it once where the program starts. In a test,
`machine.check` does the same, and shows every move there is:

```blood
test "nobody gets in late" {
    let invites = machine.check<Invite, Event, Job, Law>()
    let moves = invites.moves().clone()
    std.test.expect(moves, "New on Send -> Sent @due + Mail
Sent @due on Accept -> Accepted + Welcome
Sent @due on Late -> Expired")
}
```

Let an expired one in, as on the card. It compiles, and it is refused:

```text
it breaks NobodyGetsInLate: Expired on Accept -> Accepted
```

## Run it

`needs { std.sys.Clock }`, and `provide { std.sys.Host, machine.Outsiders }` where the program starts. In memory:

```blood
let held = invites.hold()
let jobs = invites.hear(mut held, .Send) // [.Mail]
held.state()                             // .Sent
invites.due(held)                        // when to call `invites.wake(mut held)`
```

One step, where you keep the state and the time yourself:

```blood
let then = invites.next(state, now_ms, .Some(.Accept)) // then.state, then.jobs, then.due
```

Saved, where any number of programs share it and any of them may die at any moment:

```blood
provide { sql.sqlite.Open("rows.db", .{ busy_ms: 20_000 }), machine.sql.Tables(["invites"]) } {
    let _ = invites.create("ada")?
    let _ = invites.send("ada", .Send)?
    // From a timer: every deadline that has come, and every job that is owed.
    invites.tick() { id, job => match job { .Mail => mail(id), .Welcome => welcome(id) } }?
}
```

A row and the jobs it owes are saved together or not at all. A job is `.Done`, `.Came { e }` when an event came of it, or
`.Undone { why }`, and then it comes again in a minute. `machine.InMemory` stands in for the database in a test.

## What is refused

| | |
| --- | --- |
| An event that a state forgot | It has to be answered, or named in `ignores` |
| A law that some move breaks | Shown with the move; a law that nothing could break is refused too |
| A state that nothing leaves, or that nothing leads to | Unless it says that it `ends` there |
| A job that nothing asks for | |
| A deadline that never comes, or that comes again for ever | |
| An id in an event that nobody compares | A late answer to an old question would pass for the new one |
| A number or a text without end | Name what it can be; an id, a turn and a time have types of their own |
| A machine that looks at the clock, chance, a file or what an id holds | The same state and event always give the same |
| A saved row or job that a new version can not open | What `saved` lists has to open for ever: only add to it |

**What it can not do:** a job is done at least once, so twice after a crash at the wrong moment. Give its id to whoever does
it.

## When, and how

- **Use it** when two or more values limit each other: flags, a status and a timestamp, a request that is out, a timer, a
  count of tries. One value that nothing depends on stays a plain variable.
- Write down the combinations that mean something. Those are the states, and each holds only what it has. The ones that must
  not be are the laws.
- An answer from outside is three events: yes, no, and nobody knows. It carries the id of what was asked.
- A deadline is a field with `Due` and an entry in `due`, never a timer of your own.
- `on` does nothing itself: it puts jobs in `jobs`, and `tick` does them after they are saved.
- Keep the list of moves in a test. When it changes, read it: that is what your change does.
- One machine lives in one program. Between programs, send events and show what comes out, never the state.

## More

- [examples/order.blood](examples/order.blood): a seat, its hold and its payment, with a law for each way to lose money.
- [shop/shop.blood](shop/shop.blood): a program that sells seats, to be killed whenever you like.
- The same for [TypeScript and Effect](https://github.com/turbotobias/state-machine-ts-effect),
  [Swift](https://github.com/turbotobias/state-machine-swift) and
  [Rust](https://github.com/turbotobias/state-machine-rust), with the same tables.
- [AGENTS.md](AGENTS.md): how to change this repository.
