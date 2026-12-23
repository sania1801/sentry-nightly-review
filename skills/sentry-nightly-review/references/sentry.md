# Sentry queries and pitfalls

Tool and parameter names below come from the Sentry MCP server and change between versions. Find the tools with ToolSearch ("sentry issues", "sentry errors") and read their schemas before the first call.

## Queries

Replace `24h` with the window. Add `environment:<env>` when `sentry.environment` is set, and pass the region URL when `sentry.region_url` is set. `search_issues` returns 10 issues unless you set `limit`, so ask for 50 (the maximum is 100).

| Purpose | Tool | Query and parameters |
|---|---|---|
| Active issues in the window | `search_issues` | `is:unresolved lastSeen:-24h`, sort `freq`, period `24h`, limit 50 |
| 90-day counts and real first-seen dates | `search_issues` | the same query, period `90d` |
| New issues | `search_issues` | `firstSeen:-24h`, sort `freq`, period `24h` |
| Unhandled issues | `search_issues` | `is:unresolved error.unhandled:true lastSeen:-24h`, period `24h` |
| Level of each issue | `search_errors` | fields `issue`, `level`, `count()`; empty query; period `24h` |
| Events and users per release | `search_errors` | fields `release`, `count()`, `count_unique(user)`; empty query; sort `-count()`; period `24h`, then `7d` |
| Events per issue for other windows | `search_errors` | fields `issue`, `count()`; any period, for example `72h` |
| Several issues at once | `search_errors` | query `issue:[ACME-API-1G6,ACME-API-1G7]` |
| One issue in detail | `get_issue_details` | lifetime count, first and last seen, handled or not, linked external issues, and the stack frames of the latest event |
| Release split for one issue | `get_issue_tag_values` | tag `release` |
| Releases and their dates | `find_releases` | newest first |

The window total (for the at-a-glance numbers and the quiet-day test) and the 7-day daily average (the 7-day total divided by 7) both come from the per-release query, so they measure the same events.

## Pitfalls seen in real runs

- Parameter names differ between tools: `search_issues` takes `projectSlugOrId`, while `search_errors` and `find_releases` take `projectSlug`.
- `search_issues` accepts only fixed periods: 1h, 24h, 7d, 14d, 30d and 90d. For a 72-hour window, take per-issue counts from `search_errors` (fields `issue`, `count()`, period `72h`) and list the issues with `search_issues`, query `lastSeen:-72h`, period `7d`.
- Check the echo of every query. A misspelled parameter can be dropped without an error, and the search then falls back to its defaults (14 days, every project). `search_issues` echoes the query, sort, period and project in `executedSearch`. `search_errors` echoes the query and time range but not the project; check that its `url` contains `project=<numeric id>`, not `project=-1`.
- With a period set, event counts and first and last seen are cut to that period: an issue that started months ago shows a first-seen date at the start of the period. Take real first-seen dates from the 90-day listing or from `get_issue_details`.
- Issue listings include neither the level nor the handled flag. Get levels from the level query and the handled flag from the unhandled query.
- `get_event_stacktrace` can come back empty for some platforms (Node and Electron events, for example). `get_issue_details` includes the frames of the latest event.
- `usersImpacted` counts only events that carry user context. If the app doesn't set a user, or the user ID is filtered, the count is 0, or it tracks devices or IP addresses instead of people.
- Responses for busy projects are long. Ask for the fields you need and keep limits small. When the client saves a large response to a file, read it with a short script instead of loading the whole file.
- Event payloads are full of personal data: user names and emails, the assignee's email in `assignedTo`, home-directory paths in stack traces and tags, signed URLs in breadcrumbs. Copy counts, IDs and code frames into the report, nothing else.

## Latest release

- Release names often look like `package@1.4.2`. Compare the part after the last `@`. Other packages can report into the same project: keep only `releases.package`, or the package with the most events when it isn't set.
- Versions that match `releases.prerelease_patterns` (default `*-*`, as in `1.5.0-rc.1`) are test builds. Ignore them when you pick the latest release and when you judge whether something still happens.
- When versions parse as semantic versions, the latest is the highest. Otherwise (commit SHAs, dates) it is the release with the newest `dateCreated`. `dateReleased` is often empty.
- `find_releases` returns one page (25 releases at the time of writing). If a release you need is missing, take release names from the per-release query.
- If Sentry has no session data for a release, say that crash-free rates are unavailable. Don't estimate them.
- Compare a release's share of events with its share of affected users. A release that 80% of people run will have most of the events without being worse.

## Telling things apart

- Regrouping: Sentry sometimes opens a new group for an old error after an SDK upgrade, a new build path or a fingerprint change. Signs: the same title and culprit, and the old group went quiet when the new one started.
- One problem, several groups: an error caught twice (an inner and an outer handler) or a failure that fails several calls at once shows up as several issues that start together. Merge them into one candidate.
- Cluster: several issues that start together, from one release or one host. Usually one cause, such as a deploy, an outage, an expired credential or a failing dependency. Check one event before you name the cause.
- Deliberate reports: a constant message that the app's own code reports for a normal action, such as a user-initiated reset or a "logged in" line sent at error level. It is telemetry whatever its volume; suggest adding it to `noise.ignore_titles`.
- Outside your code: native crashes, out-of-memory, the operating system, DNS failures and connection resets, a full disk, browser extensions, bots. Ask whether the app handles them well; a ticket for one of these should be about that handling.
- Server and client apps: on a server, one release runs after a deploy, so older releases should go quiet within minutes. Desktop, mobile and CLI apps keep old versions alive for weeks, so their volume says as much about adoption and auto-update as about new bugs.
- Platform specifics: ANRs, app hangs, watchdog terminations, panics, native signals, and the usual noise of each SDK are in `platforms.md`.
