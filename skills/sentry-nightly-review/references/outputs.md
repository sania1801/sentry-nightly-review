# Report destinations

`report.destination` picks one of the destinations below. `{date}` in titles and paths is the run date in `window.timezone`.

Before publishing anywhere, check whether today's report already exists: a canvas, message or comment with today's title, or the file. If it does (a rerun), update it instead of publishing a second copy. If the destination can't be updated, say so in the final reply and don't publish again.

## stdout

Print the report in the session. Use it to try the skill and for interactive runs.

## markdown

Write the report to `report.markdown_path`, creating folders as needed. Don't commit or push it. A cloud sandbox is deleted when the run ends, so scheduled cloud tasks need another destination.

## slack_canvas

1. Read the last few messages in `report.slack_channel_id` to find the previous report, and mention what changed since then.
2. If `report.slack_layout_canvas_id` is set, read that canvas and follow its structure.
3. Create a canvas titled `report.title`.
4. Read the canvas back. Fix any table that did not render, then post.
5. Post one message in the channel: the canvas link and 3 to 5 bullets (the chat summary in `report-template.md`). Post nowhere else.

Canvas markdown rules:

- A table cell must not start with `>`, `#`, `-`, `+`, `*`, or a number followed by a period. The canvas reads those as block markup and the table breaks. Version numbers count: write `v4.18.0` or put the version in backticks.
- Write links as Markdown links: `[ACME-API-1G6](https://acme.sentry.io/issues/ACME-API-1G6/)`.
- Keep tables to five or six columns.

## slack_message

One message in `report.slack_channel_id`, in the short format from `report-template.md`. Slack collapses long messages, so link to Sentry searches instead of pasting tables.

## github_issue_comment

One comment per run on the issue in `report.github_issue` (`owner/repo#number`), for example `gh issue comment 42 -R acme/api --body-file report.md`. The issue becomes a running log of reports.
