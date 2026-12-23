# Recurrence comment

```
Sentry review, <date>: <SHORT_ID> is still happening.

- Window <start> to <end> UTC: <N> events, <U> <person_word>s, <handled | unhandled>
- Last 90 days: <N> events. Latest release <version>: <count> events.
- Match: <"same stack as this ticket" | "possible match: <what differs>">
- Stale build: <"mostly from <version>" | "no">
- Why now: <"first comment" | "cooldown passed" | "reached <version>" | "events doubled" | "now unhandled" | "back on <version>, created after this ticket was closed">
- Status: <"left as <status>" | "moved from <status> to <status> because <reason>">
```

Keep it under ten lines. When several Sentry issues map to one ticket, write one comment with a group of lines per issue.
