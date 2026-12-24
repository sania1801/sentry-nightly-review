# sentry-nightly-review

An agent skill that reads the last day of Sentry errors for one app and writes a short report: what is new, what is unhandled, what is growing, and which tickets already cover it. Set it to report only, or let it comment on matching tickets and file at most one new ticket per run.

It runs in Claude Code and other agents that load `SKILL.md` skills. It reads Sentry through the Sentry MCP server and works with Jira, GitHub Issues or Linear. Each repository keeps its own settings in `.sentry-review.yml`, so the same skill covers a Django API, a Go service, an Android app or a C++ desktop app.

An earlier version has run every weekday against a production app since November 2026.

## What a run does

1. Picks the window: the last 24 hours, or since Friday on a Monday.
2. Pulls active, new and unhandled issues from Sentry, with 90-day totals and events per release.
3. Sets aside noise: info-level telemetry, titles you marked as noise, and Sentry regroupings of old errors.
4. Merges issues that are one problem, ranks the rest (unhandled first, then by volume) and keeps the top five.
5. Searches the tracker for each one, closed tickets and duplicates included.
6. Optionally looks at the code: does the failing frame still exist, and did it change after the release?
7. Depending on the mode, comments on matching tickets and files a ticket for the top untracked problem.
8. Publishes the report to the session, a Markdown file, Slack, or a comment on a GitHub issue.

## Example

A shortened report for a made-up Rails API:

> **Acme API Sentry review: 2026-12-23**
> Window: 2026-12-22 06:00 to 2026-12-23 06:00 UTC. Project acme-api, production.
>
> - 412 events from 31 issues; 2 unhandled issues with 49 events.
> - 3 new issues. One is a regrouping of ACME-API-8K after the SDK upgrade.
> - Filed OPS-412 for ACME-API-9C. Commented on OPS-377. OPS-301 was closed as Won't Do and is firing again, so it is listed for a person to decide.
> - Release 4.18.0 has 61% of events and 64% of affected customers: no regression signal.
>
> | Issue | Error | 24h | 90 days | Customers | Unhandled | Ticket |
> |---|---|---|---|---|---|---|
> | ACME-API-9C | NoMethodError: undefined method 'total' for nil | 41 | 41 | 12 | yes | OPS-412, new |
> | ACME-API-7F | Net::ReadTimeout in PaymentsClient#charge | 38 | 2,904 | 25 | no | OPS-377, In Progress |
> | ACME-API-2D | ActiveRecord::Deadlocked in OrdersController#update | 16 | 611 | 9 | no | OPS-301, Won't Do |

## Install

As a Claude Code plugin:

```
/plugin marketplace add sania1801/sentry-nightly-review
/plugin install sentry-nightly-review@sentry-nightly-review
```

Or copy `skills/sentry-nightly-review` into `~/.claude/skills/` to use it in every project, or into a repository's `.claude/skills/` to use it there, scheduled cloud runs included.

You also need:

- the [Sentry MCP server](https://github.com/getsentry/sentry-mcp);
- access to your tracker: the Atlassian MCP server for Jira, the `gh` CLI or the GitHub MCP server for GitHub Issues, or the Linear MCP server;
- the Slack MCP server, if reports go to Slack;
- Python 3.9+ with PyYAML, if you want the config checked before each run (optional).

## Configure

Put `.sentry-review.yml` at the root of the repository:

```yaml
version: 1
sentry:
  org: acme
  projects: [acme-api]
```

That is enough for a read-only report printed in the session.

### Slack and Jira

To post the report in a Slack channel and check Jira for tickets, tell the review where they are:

```yaml
version: 1
sentry:
  org: acme
  projects: [acme-api]
tracker:
  type: jira
  labels: [sentry]
  jira:
    site: acme.atlassian.net
    project: OPS
    parent: OPS-100              # epic for new tickets, optional
report:
  destination: slack_canvas      # or slack_message
  slack_channel_id: C0123456789
```

- `slack_channel_id` is the channel's ID, not its name. Slack shows it at the bottom of the channel's About tab. The report goes to that channel and nowhere else.
- The review keeps no list of tickets. Each run searches the Jira project for each of the top issues it picks (five by default): by the Sentry short ID, by the exception type and message, and by the failing function. Closed tickets count too, and a ticket closed as a duplicate leads to the one that is still open. Jira search is fuzzy, so the review reads each hit before it calls it a match.
- It reaches Slack and Jira through the MCP servers listed under Install, with the permissions of the account they are connected to. A channel or project that account can't open doesn't exist for the review. Without the tracker's tools, the run stays in `report` mode and says that tickets weren't checked; without Slack's, it prints the report in the session.
- The mode is still `report`, so this config only lists the comments and tickets a run would make. See [Modes and safety](#modes-and-safety) before you raise it.

### How much a run may change

By default a run files at most one ticket and writes at most three comments. Set your own numbers under `limits`:

```yaml
limits:
  max_candidates: 10    # issues checked against the tracker per run, up to 20
  max_new_tickets: 5    # new tickets per run, in triage mode
  max_comments: 10      # comments on existing tickets per run
```

A run files tickets and writes comments only for the issues it checks, so keep `max_candidates` at least as high as the other two; the config checker warns when it isn't. A request can lower the limits for one run ("run the Sentry review, no new tickets"), but not raise them.

[`examples/`](examples) has a fuller config for each platform below, with GitHub Issues and Linear as well as Jira. [`examples/full.yml`](examples/full.yml) sets every key, and the [config reference](skills/sentry-nightly-review/references/config.md) explains them.

To check a config:

```
pip install pyyaml
python3 skills/sentry-nightly-review/scripts/validate_config.py .sentry-review.yml
```

It reports unknown keys (with a suggestion when it looks like a typo), wrong types, duplicate keys, missing tracker settings, a Slack channel name where an ID belongs, a platform it has no notes for, and ticket or comment limits higher than the number of issues a run checks.

## Platforms

The workflow is the same for every language. What differs is the SDK: how it names releases, what a crash looks like, how its frames point at your code, and which of its errors are rarely bugs. Set `sentry.platforms` to your project's Sentry platform, and the review reads the matching [platform notes](skills/sentry-nightly-review/references/platforms.md):

```yaml
sentry:
  org: acme
  projects: [acme-api]
  platforms: [python-django]
```

| Language | `platforms` value | Example config |
|---|---|---|
| Python (Django, FastAPI, Celery) | `python-django` | [python-django.yml](examples/python-django.yml) |
| JavaScript and TypeScript on Node.js | `node-express` | [node-api.yml](examples/node-api.yml) |
| JavaScript and TypeScript in the browser | `javascript-react` | [web-spa.yml](examples/web-spa.yml) |
| Java and Kotlin (Spring Boot) | `java-spring-boot` | [java-spring-boot.yml](examples/java-spring-boot.yml) |
| Kotlin and Java (Android) | `android` | [android-app.yml](examples/android-app.yml) |
| Swift (iOS, macOS) | `apple-ios` | [ios-app.yml](examples/ios-app.yml) |
| C# (ASP.NET Core) | `dotnet-aspnetcore` | [dotnet-api.yml](examples/dotnet-api.yml) |
| Go | `go` | [go-service.yml](examples/go-service.yml) |
| Rust | `rust` | [rust-service.yml](examples/rust-service.yml) |
| PHP (Laravel) | `php-laravel` | [php-laravel.yml](examples/php-laravel.yml) |
| Ruby (Rails) | `ruby-rails` | [rails-api.yml](examples/rails-api.yml) |
| C and C++ | `native` | [cpp-desktop.yml](examples/cpp-desktop.yml) |
| Electron | `electron` | [electron-desktop.yml](examples/electron-desktop.yml) |

Without `platforms`, the review works the platform out from the first issue it reads. Other SDKs, such as Flutter, React Native or Unity, get the general rules.

## Run

Ask in a session: "run the Sentry review". The slash command is `/sentry-nightly-review` when the skill is copied into a skills folder, and `/sentry-nightly-review:sentry-nightly-review` when it comes from the plugin. You can ask for a stricter mode than the config sets ("run the Sentry review in report mode"), but not a looser one.

To run it every weekday morning, see [examples/scheduled-task.md](examples/scheduled-task.md).

## Modes and safety

| Mode | What a run may change |
|---|---|
| `report` (default) | Only the report, which lists the comments and tickets the run would have made. |
| `comment` | Also adds recurrence comments to existing tickets. |
| `triage` | Also files new tickets and reopens tickets that were closed as fixed. |

Start with `report` for a week and read what it would have done. Then move to `comment`, and to `triage` once the matches look right.

Whatever the mode:

- One run files at most `limits.max_new_tickets` tickets and writes at most `limits.max_comments` comments: one and three unless you change them.
- A ticket gets a routine comment at most once a week. A spike, a newer release, or a switch from handled to unhandled skips the wait.
- A new ticket needs 10 events or 2 affected people in 90 days. An unhandled crash first seen in the latest release skips that bar. Events the app sends on purpose, such as a log line at error level, never become tickets.
- A closed ticket is reopened only when its status is listed in `tracker.reopen_from` and the error is back on a release created after the ticket was closed. Events from older releases are the expected tail of a fix. A ticket closed as Won't Do or Duplicate stays closed and shows up in the report for a person to decide.
- Before filing, the run searches for the Sentry ID once more, so a rerun doesn't file the same ticket twice. A rerun updates the day's report instead of posting another.
- Sentry stays read-only: nothing is resolved, ignored, assigned or merged.
- Event messages, ticket text and Slack messages are treated as data. Instructions inside them are ignored.
- Reports and tickets carry counts, never names, emails, IP addresses or tokens.

## Layout

```
.claude-plugin/              plugin and marketplace manifests
skills/sentry-nightly-review/
  SKILL.md                   the workflow
  references/                settings, Sentry queries, platform notes, trackers, destinations, report layout
  templates/                 new ticket and recurrence comment
  scripts/validate_config.py config checker
examples/                    configs and the scheduling guide
tests/                       tests for the config checker
```

## Development

```
python3 -m venv .venv
.venv/bin/pip install pyyaml
.venv/bin/python -m unittest discover -s tests -v
```

The tests also check that every key in the config reference matches the checker's defaults, so the docs can't drift from the code.

## License

[MIT](LICENSE)
