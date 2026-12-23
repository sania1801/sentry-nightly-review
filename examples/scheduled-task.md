# Running the review on a schedule

## Claude Code scheduled task (cloud)

1. Put the skill in the repository the task checks out: copy `skills/sentry-nightly-review` to `.claude/skills/sentry-nightly-review`, next to your `.sentry-review.yml`, and commit both.
2. Create the task with `/schedule` in Claude Code. Pick that repository, add the Sentry connector and the ones your tracker and report destination need, and set a schedule such as `0 6 * * 1-5` (06:00 UTC on weekdays).
3. Keep the prompt short; the skill already has the rules for unattended runs:

   ```
   Run the sentry-nightly-review skill with .sentry-review.yml. This is an unattended scheduled run: nobody can answer questions.
   ```

4. Pick `slack_canvas`, `slack_message` or `github_issue_comment` as the destination. A Markdown file written in the cloud sandbox is deleted when the run ends.

## Local cron with headless Claude Code

```
0 6 * * 1-5  cd /path/to/repo && claude -p "Run the sentry-nightly-review skill with .sentry-review.yml. This is an unattended scheduled run." --permission-mode dontAsk --allowedTools "<tools, see below>" >> "$HOME/sentry-review.log" 2>&1
```

With `--permission-mode dontAsk`, a tool that isn't on the allow list is refused instead of prompting, so the list is the whole set of things the run can do.

## Allow only what the mode needs

MCP tools are named `mcp__<server>__<tool>`, where `<server>` is the name the server has in your setup (`claude mcp list` shows it).

| Needed for | Tools |
|---|---|
| Every run | `Skill`, `Read`, `Bash(date *)`; Sentry reads: `search_issues`, `search_errors`, `get_issue_details`, `get_issue_tag_values`, `get_event_stacktrace`, `find_releases`; the tracker's search and read tools |
| Config check | `Bash(python3 *)`. Leave it out if the run shouldn't execute scripts; the skill then reads the YAML itself. |
| Code check | `Bash(git log *)`, `Bash(git show *)`, `Bash(git grep *)` |
| `comment` mode | the tracker's comment tool |
| `triage` mode | the tracker's create and transition tools (on GitHub, `gh issue create` and `gh issue reopen`) |
| Destination | `Write` for `markdown`; Slack canvas create, read and update plus send message for `slack_canvas`; send message for `slack_message`; `Bash(gh issue comment *)` for `github_issue_comment` |

Don't allow Sentry's write tools (updating, assigning or resolving issues). The skill never needs them.

## Rolling out

- Week 1: `mode: report`. Read each report and check the tickets it says it would comment on or file.
- Week 2: `mode: comment`.
- After that: `mode: triage` with `limits.max_new_tickets: 1`. Read every ticket it files during the first few weeks.
