# New ticket

Title:

```
<tracker.summary_prefix> <what happens, in plain words> (<SHORT_ID>)
```

Keep it under 100 characters and describe the effect, for example "Export fails when a file name contains a slash". An exception class on its own tells the reader little.

Body:

```
## Summary
<One or two sentences: what fails, where, and how many <person_word>s it reaches.>

## Sentry
- Issue: [<SHORT_ID>](<link>), first seen <date>, <handled | unhandled>, level <level>
- Window <start> to <end> UTC: <N> events, <U> <person_word>s
- Last 90 days: <N> events, <U> <person_word>s
- Releases: <the latest release and its count; where the other events come from>
- Linked in Sentry: <links, or "none">

## What the error shows
<First-party frames as file:function, the failing call, and any error code or status.
Say plainly when the crash happens inside a library, the runtime or the operating system.>

## Code
<Only if checked: where the frame lives on the default branch, and commits since the
release that touch it. Mark any fix as unverified.>

## Suggested direction
<Verified facts first. Label guesses as guesses.>

## Duplicate check
<What you searched for, what you found, and why each related ticket doesn't cover this.>

Found by the Sentry review on <date>.
```

Leave the assignee and priority empty. Add the labels from `tracker.labels` and the parent from `tracker.jira.parent` when set.
