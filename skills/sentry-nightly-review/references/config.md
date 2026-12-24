# Configuration reference

Each app keeps its settings in one YAML file. The skill looks for, in order: the path given in the request, `.sentry-review.yml`, then `.claude/sentry-review.yml` in the current repository.

Only `sentry.org` and `sentry.projects` are required. With everything else left at its default, a run changes nothing and prints its report in the session.

## Minimal config

```yaml
version: 1
sentry:
  org: acme
  projects: [acme-api]
```

## Modes

| Mode | What a run may change |
|---|---|
| `report` | Nothing except the report. The report lists the comments and tickets the run would have made. |
| `comment` | The report, plus recurrence comments on tickets that already exist. |
| `triage` | The above, plus new tickets and reopened tickets, within `limits` and `tracker.reopen_from`. |

A request can lower the mode for one run ("run the Sentry review in report mode"). It can't raise it: the config sets the ceiling.

A good rollout: a week in `report` mode while you read what it would have done, then `comment`, then `triage` with one new ticket per run.

## Keys

Placeholders: `{date}` is the run date (YYYY-MM-DD) in `window.timezone`; `{project_name}`, `{org}` and `{short_id}` are what they say. A setting left empty or set to `null` takes its default.

### Top level

| Key | Default | What it does |
|---|---|---|
| `version` | `1` | Config format version. Only `1` exists. |
| `project_name` | first entry of `sentry.projects` | Name used in report titles and ticket text. |
| `mode` | `report` | What a run may change: `report`, `comment` or `triage`. |

### sentry

| Key | Default | What it does |
|---|---|---|
| `sentry.org` | required | Organization slug. |
| `sentry.projects` | required | Project slugs. A single string also works. All listed projects are reviewed as one app. |
| `sentry.platforms` | `[]` | Sentry platform of each project, such as `python-django`, `java-spring-boot` or `apple-ios`. The review reads the matching notes in `platforms.md`. Empty means it works the platform out from the issues. |
| `sentry.region_url` | `null` | Region URL for Sentry MCP setups that need one, such as `https://us.sentry.io` or `https://de.sentry.io`. |
| `sentry.environment` | `null` | Limits every query to one environment, such as `production`. |
| `sentry.issue_url` | `"https://{org}.sentry.io/issues/{short_id}/"` | Link template for issues in reports and tickets. |

### window

| Key | Default | What it does |
|---|---|---|
| `window.hours` | `24` | Hours to look back, from 1 to 168. |
| `window.weekend_catchup` | `true` | On Mondays, add 48 hours so the weekend is covered. |
| `window.timezone` | `UTC` | Time zone that decides when it is Monday and what `{date}` is. An IANA name such as `Europe/Warsaw`. |

### releases

| Key | Default | What it does |
|---|---|---|
| `releases.kind` | `server` | `server` when one version runs at a time (APIs, web apps). `client` when people update on their own schedule (desktop, mobile, CLI). |
| `releases.package` | `null` | Package name before the `@` in release names, such as `acme-desktop`. Releases of other packages that report into the same project are ignored. Empty means the package with the most events. |
| `releases.prerelease_patterns` | `["*-*"]` | Glob patterns for test builds, matched against the version after the last `@`. The default catches `1.5.0-rc.1` and `1.5.0-beta`. Narrow it if your versions contain hyphens for another reason, such as dates. |
| `releases.stale_after_minor` | `2` | Client apps only: a release this many minor versions behind the latest counts as stale. |

### noise

| Key | Default | What it does |
|---|---|---|
| `noise.levels` | `["info", "debug"]` | Event levels that are telemetry, not errors. They are counted and never become candidates. |
| `noise.ignore_titles` | `[]` | Substrings of issue titles that are known noise. |
| `noise.ignore_issues` | `[]` | Short IDs of issues that are known noise. |

### code

| Key | Default | What it does |
|---|---|---|
| `code.repo_path` | `null` | Path to the app's git repository; `.` is the current folder. Leave it empty to skip the code check. |
| `code.in_app_paths` | `[]` | Path or module prefixes of your own code: `app/` or `src/`, a package such as `com.acme.`, a Go module such as `github.com/acme/api/`. Empty means Sentry's in_app flag decides. |

### tracker

| Key | Default | What it does |
|---|---|---|
| `tracker.type` | `none` | `none`, `jira`, `github` or `linear`. With `none`, only `report` mode is possible. |
| `tracker.summary_prefix` | `""` | Text put before every new ticket title, such as `API:`. |
| `tracker.labels` | `["sentry"]` | Labels for new tickets. On GitHub they must already exist. |
| `tracker.triage_status` | `null` | Jira or Linear status to move a new ticket to right after creating it. |
| `tracker.reopen_from` | `[]` | Closed statuses the review may reopen (on GitHub: close reasons such as `completed`). Empty means never reopen. |
| `tracker.reopen_to` | `null` | Status for reopened Jira or Linear tickets. Required when `tracker.reopen_from` is set for those trackers. |
| `tracker.jira.site` | `null` | Jira site, such as `acme.atlassian.net`. Required for Jira. |
| `tracker.jira.project` | `null` | Project key, such as `OPS`. Required for Jira. |
| `tracker.jira.issue_type` | `Bug` | Issue type for new tickets. |
| `tracker.jira.parent` | `null` | Epic or parent key for new tickets. |
| `tracker.github.repo` | `null` | Repository as `owner/name`. Required for GitHub. |
| `tracker.linear.team` | `null` | Team key. Required for Linear. |
| `tracker.linear.project` | `null` | Project for new issues. |

Keep Won't Do, Duplicate, Not Planned and Canceled out of `tracker.reopen_from`. A person closed those on purpose, so the review comments on them and lists them in the report instead of reopening them. The validator warns when one of them is listed.

### limits

| Key | Default | What it does |
|---|---|---|
| `limits.max_candidates` | `5` | Issues checked against the tracker per run, up to 20. Tickets and comments go only to these issues, so keep it at least as high as `max_new_tickets` and `max_comments`. |
| `limits.max_new_tickets` | `1` | New tickets per run, in `triage` mode, up to 20. `0` turns filing off. |
| `limits.max_comments` | `3` | Comments on existing tickets per run, up to 20. `0` turns commenting off. |
| `limits.comment_cooldown_days` | `7` | Days before the same ticket gets another routine comment. A spike, a newer release, or a switch from handled to unhandled skips the wait. |
| `limits.new_ticket_min_events` | `10` | A new ticket needs at least this many events in 90 days... |
| `limits.new_ticket_min_users` | `2` | ...or at least this many affected people. An unhandled crash first seen on the latest release skips both thresholds. |

### report

| Key | Default | What it does |
|---|---|---|
| `report.destination` | `stdout` | `stdout`, `markdown`, `slack_canvas`, `slack_message` or `github_issue_comment`. See `outputs.md`. |
| `report.title` | `"{project_name} Sentry review: {date}"` | Report title. Keep `{date}` in it: reruns find today's report by its title. |
| `report.quiet_day` | `short` | `short` publishes a few lines on a day with nothing to act on; `full` always publishes the whole report. |
| `report.markdown_path` | `sentry-reviews/{date}.md` | File for the `markdown` destination. |
| `report.slack_channel_id` | `null` | Channel ID for the Slack destinations, not the channel name. Slack shows it at the bottom of the channel's About tab. |
| `report.slack_layout_canvas_id` | `null` | An existing canvas whose structure new reports should copy. |
| `report.github_issue` | `null` | `owner/repo#number` of the issue that collects reports, for `github_issue_comment`. |

### privacy

| Key | Default | What it does |
|---|---|---|
| `privacy.person_word` | `user` | Word for an affected person in reports and tickets: user, customer, driver, patient. |
| `privacy.redact_patterns` | `[]` | Extra regular expressions. Whatever they match is removed from anything the run writes. |

## Checking a config

```
pip install pyyaml
python3 scripts/validate_config.py .sentry-review.yml          # errors and warnings
python3 scripts/validate_config.py .sentry-review.yml --print  # settings with defaults, as JSON
```

The validator catches unknown keys (with a suggestion for typos), wrong types, duplicate keys, a mode that needs a tracker without one, ticket or comment limits above `limits.max_candidates`, a Slack channel name where an ID belongs, decision statuses in `tracker.reopen_from`, a platform it has no notes for, and a mobile or desktop platform with `server` releases.
