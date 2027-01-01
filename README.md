# Blood Machine

**Blood’s compiler lets this through.**

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/invitation-night.webp">
  <img src=".github/invitation-day.webp" width="840" alt="An invitation to dinner at Nora’s. It expired on Friday, and it still says: You’re in!">
</picture>
</p>

## The idea

An invitation has four **states**. Three **events** can happen to it.

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/moves-night.svg">
  <img src=".github/moves-day.svg" width="640" alt="New becomes Sent on Send. Sent becomes Accepted on Accept, or Expired on Late, after 7 days. From Expired to Accepted there is no way: it is refused.">
</picture>
</p>

Four states times three events is 12 boxes. We try all 12.

| | Send | Accept | Late |
| --- | --- | --- | --- |
| **New** | **Sent** | stays | stays |
| **Sent** | stays | **Accepted** | **Expired** |
| **Accepted** | stays | stays | stays |
| **Expired** | stays | stays | stays |

The bug on the card is in one box: **Expired** and **Accept**.

Forget a box, and your test fails. Break a rule, and your test fails.

### When to use it

| Use it | Don’t |
| --- | --- |
| A payment, a booking, an invitation | One value that nothing depends on |
| Loading, error and retry together | A plain on and off switch |
| Anything with a timer | A sum or a list |

## Why

Most apps use loose flags: `loading`, `error`, `data`, `retrying`. Each is on or off. That makes 16 combinations.

<p>
<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/flags-night.svg">
  <img src=".github/flags-day.svg" width="640" alt="All 16 combinations of four flags. In 4 of them one flag is on, and they make sense. The other 12 are bugs, such as loading and data at once.">
</picture>
</p>

| The bug | What went wrong |
| --- | --- |
| A spinner on top of the result | `loading` and `data` are both on |
| A refund for something nobody paid | The refund never asked if it was paid |
| A new try that stops too early | The timer of the old try was still running |

Here there are no loose flags. There is one state at a time.

## Install

**With an agent.** Paste this:

```text
Use https://github.com/turbotobias/blood-machine here. Its README says when and how.
```

**By hand.**

```bash
blood pkg add github:turbotobias/blood-machine@v0.3.0 --path machine --caps Clock
```

It needs Blood 0.0.30 or later.

<details>
<summary><b>To save in SQLite</b></summary>

Put this in `package.blood`. Then run `blood pkg lock`.

```blood
deps: [
    Dep { name: "machine", source: .Git { url: "https://github.com/turbotobias/blood-machine.git", tag: "v0.3.0", path: "machine" }, caps: [.Clock] },
    Dep { name: "machine.sql", source: .Git { url: "https://github.com/turbotobias/blood-machine.git", tag: "v0.3.0", path: "sql" }, caps: [.Clock, .Fs, .Random, .Stdio] },
    Dep { name: "sql", source: .Blood, caps: [.Clock] },
    Dep { name: "sql.sqlite", source: .Blood, caps: [.Clock, .Fs, .Random, .Stdio] },
],
grants: [Grant { via: ["sql.sqlite", "bsqlite"], caps: [.Clock, .Fs, .Random, .Stdio] }],
```

</details>

## Write it

This is the invitation on the card. Give it a file of its own. The `@derive` lines are in the whole file.

**1. What can it be?**

```blood
pub enum Invite { New, Sent { until: machine.Due }, Accepted, Expired }
fn start() -> Self { .New }
```

**2. What can happen?**

```blood
pub enum Event { Send, Accept, Late }
```

**3. What work does it ask for?**

```blood
pub enum Job { Mail, Welcome }
```

**4. What happens when?**

```blood
fn on(s: Self, e: Event, now: machine.Now, mut jobs: Vec<Job>) -> Self {
    match (s, e) {
        (.New, .Send) => { jobs.push(.Mail); .Sent { until: now.plus(7 * 86_400_000) } },
        (.Sent { .. }, .Accept) => { jobs.push(.Welcome); .Accepted },
        (.Sent { .. }, .Late) => .Expired,
        _ => s,
    }
}
```

**5. What comes by itself, and when?**

```blood
fn due(s: Self) -> Vec<(machine.Due, Event)> { match s { .Sent { until } => [(until, .Late)], _ => [] } }
```

No timer? Leave it out.

**6. When does nothing happen?**

```blood
fn ignores(s: Self) -> Vec<Event> {
    match s { .New => [.Accept, .Late], .Sent { .. } => [.Send], .Accepted | .Expired => [.Send, .Accept, .Late] }
}
```

Does it only sometimes do nothing? It goes in the list too.

**7. Where may it end?**

```blood
fn ends(s: Self) -> bool { s is .Accepted | .Expired }
```

It never ends? Leave it out.

**8. What must never happen?**

Each rule says what would break it. It can look at `from`, `e`, `to` and `jobs`.

```blood
pub enum Law { NobodyGetsInLate, OnlyGuestsAreWelcomed }
fn breaks(law: Law, from: Self, _e: Event, to: Self, jobs: Vec<Job>) -> bool {
    match law {
        .NobodyGetsInLate => from is .Expired && to is .Accepted,
        .OnlyGuestsAreWelcomed => !(to is .Accepted) && jobs.contains(.Welcome),
    }
}
```

<details>
<summary><b>The whole file</b></summary>

```blood
/// An invitation. It runs out after a week. Nobody gets in late.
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
    /// What happens when? Work goes into `jobs`.
    fn on(s: Self, e: Event, now: machine.Now, mut jobs: Vec<Job>) -> Self {
        match (s, e) {
            (.New, .Send) => { jobs.push(.Mail); .Sent { until: now.plus(7 * 86_400_000) } },
            (.Sent { .. }, .Accept) => { jobs.push(.Welcome); .Accepted },
            (.Sent { .. }, .Late) => .Expired,
            _ => s,
        }
    }
    /// What comes by itself, and when?
    fn due(s: Self) -> Vec<(machine.Due, Event)> { match s { .Sent { until } => [(until, .Late)], _ => [] } }
    /// When does nothing happen?
    fn ignores(s: Self) -> Vec<Event> {
        match s { .New => [.Accept, .Late], .Sent { .. } => [.Send], .Accepted | .Expired => [.Send, .Accept, .Late] }
    }
    /// Where may it end?
    fn ends(s: Self) -> bool { s is .Accepted | .Expired }
    /// What must never happen?
    fn breaks(law: Law, from: Self, _e: Event, to: Self, jobs: Vec<Job>) -> bool {
        match law {
            .NobodyGetsInLate => from is .Expired && to is .Accepted,
            .OnlyGuestsAreWelcomed => !(to is .Accepted) && jobs.contains(.Welcome),
        }
    }
    /// Only if you save it: its table, and one of each state and job you ever saved.
    fn saved() -> Option<machine.Saved> {
        .Some(machine.Saved {
            table: "invites",
            states: [r#"{"_tag":"New"}"#, r#"{"_tag":"Sent","until":0}"#, r#"{"_tag":"Accepted"}"#, r#"{"_tag":"Expired"}"#],
            jobs: [r#"{"_tag":"Mail"}"#, r#"{"_tag":"Welcome"}"#],
        })
    }
}
```

</details>

## When two answers can come

You send a photo. It is slow, so you send it again. Now two answers can come. Only the last one counts.

Give each try an id. Keep it in the state. Compare it when the answer comes.

```blood
pub enum Photo { Idle, Sending { id: machine.Id }, Sent }
pub enum Event { Send { id: machine.Id }, Arrived { id: machine.Id } }
fn on(s: Self, e: Event, _now: machine.Now, mut jobs: Vec<Job>) -> Self {
    match (s, e) {
        (.Idle | .Sending { .. }, .Send { id }) => { jobs.push(.Put { id }); .Sending { id } },
        // An old answer has another id. Nothing happens.
        (.Sending { id: last }, .Arrived { id }) if id == last => .Sent,
        _ => s,
    }
}
fn ignores(s: Self) -> Vec<Event> {
    match s { .Sent => [.Send { id: machine.any }, .Arrived { id: machine.any }], _ => [.Arrived { id: machine.any }] }
}
```

The test tries both: the same id, and another one.

A state, an event and a job can hold these:

| It says | Use | Compare | Make one |
| --- | --- | --- | --- |
| Which one | `machine.Id` | `a == b` | `machine.Id.new("42")?` |
| Which came first | `machine.Turn` | `a.newer(b)` | `machine.Turn.new(7)` |
| Until when | `machine.Due` | It goes in `due` | `now.plus(60_000)` |
| One of a few words | An enum of your own | `a is .Lost` | `.Lost` |

Make ids and turns outside the machine, and send them in.

## Test it

```blood
test "nobody gets in late" {
    let invites = machine.check<Invite, Event, Job, Law>()
    let moves = invites.moves().clone()
    std.test.expect(moves, "New on Send -> Sent @due + Mail
Sent @due on Accept -> Accepted + Welcome
Sent @due on Late -> Expired")
}
```

No list yet? Leave it empty. The failed test shows you the list.

Now let a late guest in, as on the card. It compiles. The test says no:

```text
it breaks NobodyGetsInLate: Expired on Accept -> Accepted
```

Your program checks it too, once, when it starts. `machine.prove` gives you the machine, or says what is wrong.

## Run it

It needs a clock: `needs { std.sys.Clock }`. Where your program starts: `provide { std.sys.Host, machine.Outsiders }`.

**In a program.** You keep it, and tell it what happened. It gives you the jobs to do.

```blood
let invites = machine.prove<Invite, Event, Job, Law>()?

let held = invites.hold()
let jobs = invites.hear(mut held, .Send) // [.Mail]
held.state()                             // .Sent
invites.due(held)                        // when to call `invites.wake(mut held)`
```

**One step at a time.** You keep the state and the time yourself.

```blood
let then = invites.next(state, now_ms, .Some(.Accept)) // then.state, then.jobs, then.due
```

**In a database.** Many copies of your program can share it. Any of them can crash.

Add its table to the machine, and one of each state and job. Later, only add to this list. Never remove.

```blood
fn saved() -> Option<machine.Saved> {
    .Some(machine.Saved {
        table: "invites",
        states: [r#"{"_tag":"New"}"#, r#"{"_tag":"Sent","until":0}"#, r#"{"_tag":"Accepted"}"#, r#"{"_tag":"Expired"}"#],
        jobs: [r#"{"_tag":"Mail"}"#, r#"{"_tag":"Welcome"}"#],
    })
}
```

Then:

```blood
provide { sql.sqlite.Open("rows.db", .{ busy_ms: 20_000 }), machine.sql.Tables(["invites"]) } {
    let _ = invites.create("ada")?
    let _ = invites.send("ada", .Send)?
    // Every minute: do what is due.
    invites.tick() { id, job, key => match job { .Mail => mail(id, key), .Welcome => welcome(id, key) } }?
}
```

| A job answers | When |
| --- | --- |
| `.Done` | It is done |
| `.Came { e }` | It is done, and this event came of it |
| `.Undone { why }` | It failed |

It is saved in SQLite. In a test, use `machine.InMemory` instead.

The state and its jobs are saved together, or not at all. A job's answer and its “done” are saved together too.

A job that fails is tried again after a minute, with the same `key`. No other job has that key. Give it to whoever does the job. Many mail and payment services skip a key they have seen.

## What it can’t do, on purpose

| It can’t | Why not |
| --- | --- |
| **Do a job exactly once** | Nobody can. Your app can crash after the mail is sent, but before that is saved. So the job runs again, with the same `key`. Give the key to the mail service, and it skips the second one |
| **Look outside itself** | The same box must always give the same answer. If it could look at the clock or your variables, testing every box would prove nothing |
| **Take any number or text** | There would be no end of boxes to try. Name the values it can have, or keep it outside and send its id |
| **Be shared by an app and its server** | You update one before the other. Then they no longer agree on the states. Send events instead |
| **Save anywhere but SQLite** | It must survive a crash in the middle. We keep one, and test it hard |

## Good habits

| Do | Not |
| --- | --- |
| An answer from outside is three events: **yes**, **no**, **don’t know** | Treat “don’t know” as “no” |
| Give each question an id, and each answer the same id | Trust the last answer |
| Put a deadline in the state, with `Due` | Start your own timer |
| Ask for work in `jobs` | Do work inside `on` |
| Keep the list of moves in your test. When it changes, read it | Update it without reading |
| Let an app and its server send each other events | Share one machine between them |

## More

| Look at | What it is |
| --- | --- |
| [A seat and its payment](examples/order.blood) | A bigger example, with a rule for each way to lose money |
| [A shop](shop/shop.blood) | A program that sells seats. Kill it whenever you like |
| [TypeScript](https://github.com/turbotobias/typescript-machine) · [Swift](https://github.com/turbotobias/swift-machine) · [Rust](https://github.com/turbotobias/rust-machine) | The same, in other languages |
| [AGENTS.md](AGENTS.md) | How to change this repository |
