# Report layout

The title is `report.title` with `{project_name}` and `{date}` filled in. With a single project, short IDs may drop the project prefix; say so once, under the window line.

## Full report

1. Window and summary. The exact window in UTC and a link to the Sentry project, then an "At a glance" block: events, issues, unhandled issues and their events, new issues, ticket actions (in `report` mode, the actions the run would have taken), and a one-line verdict on the latest release.
2. Tickets to look at. New tickets, comments, reopens, decisions to revisit (closed tickets that are firing again), possible matches that need a person, and candidates left over after a limit.
3. New issues. First seen in the window, with regroupings pointing to the older issue.
4. Ongoing errors by volume. A table: issue link, error, events in the window, events in 90 days, affected users, handled or unhandled, ticket and its status.
5. What stands out. Clusters, groups Sentry should merge, stale releases, spikes against the 7-day average.
6. Noise and telemetry. Excluded events by reason, with their share of all events, plus deliberate reports worth adding to `noise.ignore_titles`.
7. Latest release. Events in the window, a 7-day comparison with the two previous releases, issues first seen on it, and the crash-free rate if Sentry has session data.
8. Notes. Config warnings, what was and wasn't checked, assumptions, and limits of the data.

Give facts with numbers and links. Mark inferences in the text ("likely", "points to").

## Short format (quiet day)

```
<title>
Window: <start> to <end> UTC.
<N> events from <M> issues. Nothing unhandled, nothing new above the ticket thresholds.
Latest release <version>: <events> events, <verdict>.
<Ticket actions, or "No ticket changes.">
```

## Chat summary

For the Slack message next to a canvas, and as the opening of the final reply:

```
- <N> events from <M> issues in the last <hours>h; <U> unhandled (<events> events).
- New: <count>, and the one that matters, with its ticket.
- Tickets: <new ticket>, <comments>, <reopens>, or "no changes".
- Release <version>: <verdict in a few words>.
```
