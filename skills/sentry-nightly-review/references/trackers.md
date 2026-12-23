# Trackers

Each section covers the same jobs: search, read recent comments, comment, create, and reopen. Tool names differ between MCP servers and their versions, so find them with ToolSearch and read the schemas first.

Comments and tickets written by this review contain "Sentry review" in their first or last line. Treat any comment whose first line contains "sentry review", in any letter case, as one from an earlier run when you apply the cooldown. A person's comment that happens to match only delays the next routine comment.

Text search in every tracker is fuzzy. A hit can share only a few words with the query, or mention the short ID in passing ("see ACME-API-1G6"). Read the summary and description before you count a hit as a match.

## Jira (Atlassian MCP)

- Pass `tracker.jira.site` (for example `acme.atlassian.net`) as the `cloudId`.
- Search with `searchJiraIssuesUsingJql`. Pass `fields: [summary, status, labels, updated]` and `maxResults` of about 5. Add `issuelinks` only when you follow a duplicate: parent and link fields bring whole nested issues with them. If the tool supports `responseFields` or a compact `view`, use them.
- Example queries, with `OPS` as the project:
  - short ID: `project = OPS AND text ~ "\"ACME-API-1G6\"" ORDER BY updated DESC`
  - exception and message: `project = OPS AND text ~ "TypeError" AND text ~ "\"reading 'id'\""`
  - open tickets from earlier runs: `project = OPS AND labels = sentry AND statusCategory != Done ORDER BY updated DESC`
- Recent comments: `listJiraIssueComments`, newest first.
- Comment: `addCommentToJiraIssue` or `addOrEditJiraIssueComment`, in Markdown.
- Create: `createJiraIssue` with project, issue type, summary, Markdown description, labels, and the parent when `tracker.jira.parent` is set. New tickets start in the workflow's first status. Move them with `transitionJiraIssue` to `tracker.triage_status` when it is set.
- Reopen: `transitionJiraIssue` to `tracker.reopen_to`, only from a status listed in `tracker.reopen_from`. Status names belong to your workflow, so copy them from the board exactly.
- Closing date: the `resolutiondate` field, or the last status change in the changelog.
- Duplicates: in `issuelinks`, a ticket that "duplicates" another one points to the ticket that is still alive.

## GitHub Issues (gh CLI or GitHub MCP)

- Search: `gh issue list -R acme/api --state all --search "ACME-API-1G6 in:title,body" --json number,title,state,stateReason,closedAt,labels,updatedAt`
- Recent comments: `gh issue view 123 -R acme/api --json comments`
- Comment: `gh issue comment 123 -R acme/api --body-file comment.md`
- Create: `gh issue create -R acme/api --title "..." --body-file ticket.md --label sentry`. The labels must already exist in the repository.
- Reopen: `gh issue reopen 123 -R acme/api`. GitHub records why an issue was closed: `COMPLETED`, `NOT_PLANNED` or `DUPLICATE`. Put `completed` in `tracker.reopen_from` to reopen fixed issues only. The other two are decisions a person made.
- `tracker.triage_status` and `tracker.reopen_to` don't apply. Use labels for triage.

## Linear (Linear MCP)

- Search issues by text: the short ID first, then the exception and message. Limit the search to `tracker.linear.team`.
- Read the issue's comments for the cooldown, then comment in Markdown.
- Create with the team, title, Markdown description, labels, and `tracker.linear.project` when set. Move the issue to `tracker.triage_status` when it is set.
- Workflow states have types: backlog, unstarted, started, completed and canceled. Reopen only from states listed in `tracker.reopen_from` (state names or types). A canceled issue is a decision; leave it closed.

## No tracker

With `tracker.type: none`, the run is report-only. The report lists the issues that would need a ticket.
