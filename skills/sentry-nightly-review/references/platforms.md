# Platform notes

The review works the same on every platform. What changes is how each SDK names releases, what its crashes look like, how its frames point at your code, and which of its errors are rarely bugs. Read the section for each value in `sentry.platforms`. When that list is empty, work out the platform from the first issue you open: the SDK name in its latest event (such as `sentry.python.django` or `sentry.java.android`) or the shape of its frames.

A value matches on the part before the first hyphen, so `python-django` and `python-fastapi` both use the Python notes.

| Value | Notes | Usual `releases.kind` |
|---|---|---|
| `ruby` | [Ruby](#ruby) | `server` |
| `python` | [Python](#python) | `server` |
| `node` | [Node.js](#nodejs) | `server` |
| `javascript` | [JavaScript in the browser](#javascript-in-the-browser) | `server` |
| `electron` | [Electron](#electron) | `client` |
| `java` | [Java and Kotlin on the server](#java-and-kotlin-on-the-server) | `server` |
| `android` | [Android](#android) | `client` |
| `apple`, `cocoa` | [iOS and macOS](#ios-and-macos) | `client` |
| `dotnet`, `csharp` | [.NET](#net) | `server` |
| `go` | [Go](#go) | `server`, or `client` for a CLI |
| `rust` | [Rust](#rust) | `server`, or `client` for a CLI |
| `php` | [PHP](#php) | `server` |
| `native`, `minidump` | [C and C++](#c-and-c) | `client`, or `server` for a daemon |

Other platforms, such as Flutter, React Native, Unity or Elixir, get the general rules in this file and in `sentry.md`.

## Every platform

- Release names: the version is the part after the last `@`, and a name without one (a commit SHA, a build number) is all version. If your versions contain hyphens for another reason, such as dates (`2026-12-23.1`), set `releases.prerelease_patterns` to something narrower, such as `["*-rc*", "*-beta*"]`. With the default `*-*`, every release would count as a test build.
- Log lines: most SDKs can turn error-level log lines into issues: Python logging, Logback and Log4j2 on the JVM, `ILogger` in .NET, `tracing` in Rust. A logged message with no exception under it is often a deliberate report (see "Telling things apart" in `sentry.md`).
- Failed outgoing requests: the Android, Apple and .NET SDKs report the app's own HTTP requests that get a 500 to 599 response as errors, with the URL and status code. The fault is usually in the service that answered. Name that service in the report.
- Paths: build and deploy folders (`/var/www/app/`, `/home/runner/work/app/app/`, `C:\build\`) often come before the repository path. Match `code.in_app_paths` against the part inside the repository.
- Symbols: compiled and minified code (browser JavaScript, Android, Apple, Rust, C and C++) needs source maps, mapping files or debug files uploaded for every build. Without them, frames show addresses or minified names, and one error can split into several issues. When frames look like that, say so in the report: it is a build setup problem, not a bug in the app.

## Ruby

- Releases: without `config.release`, sentry-ruby uses `SENTRY_RELEASE`, then Kamal's `KAMAL_VERSION`, then the git commit, then Capistrano's `REVISION` file, then the Heroku commit. Most apps end up with commit SHAs, so the latest release is the newest by date.
- Filtered before Sentry: sentry-rails drops routing errors, `ActiveRecord::RecordNotFound`, `ActionController::BadRequest`, `ActionController::ParameterMissing`, unknown formats, MIME types and HTTP methods, and parameters that don't parse. If these show up, the app replaced `config.excluded_exceptions` instead of adding to it.
- Background jobs: sentry-sidekiq reports every failed attempt unless `report_after_job_retries` is on, so a job that keeps failing sends an event per retry (Sidekiq retries 25 times by default). Judge job failures by jobs and affected users, not by events.
- Frames: paths relative to the app root, such as `app/models/order.rb`. Gem frames are outside your code.

## Python

- Releases: without `release`, sentry-python uses `SENTRY_RELEASE`, then the git commit, then hosting variables such as `HEROKU_SLUG_COMMIT`. Usually commit SHAs.
- Log lines: sentry-python 2.x sends every `logging` record at ERROR or above as an event, Django's own log lines included. Later versions send log records to Sentry Logs and create issues only when `event_level` is set. Check the SDK version in the event before you call a logged message a new bug.
- Django: scanners that reach the server by IP address produce `Invalid HTTP_HOST header` log lines, which Django logs at error level. They are noise.
- Celery: a failing periodic task fails again on every run, so its event count follows the schedule more than the impact. Events carry the task name; use it to find the code.
- Frames: module paths relative to the project, such as `shop/orders/views.py`. Frames under `site-packages` are outside your code.

## Node.js

- Releases: the SDK reads `SENTRY_RELEASE`, and the Sentry bundler plugins inject a release at build time, detected from CI variables or the git commit.
- Crashes: an uncaught exception ends the process after the SDK reports it, so on a server it means a restart and dropped requests. Unhandled promise rejections are reported too, and in the default `warn` mode the process keeps running.
- Filtered before Sentry: the Express integration reports 5xx errors and errors without a status, not 3xx or 4xx. NestJS treats every `HttpException` as expected and doesn't report it, whatever its status, so even a thrown `InternalServerErrorException` stays out of Sentry.
- Frames: TypeScript builds report the compiled files (`dist/`) unless source maps were uploaded; map them back to `src/` for the code check. `node_modules` is outside your code. `get_event_stacktrace` can come back empty for Node events; `get_issue_details` has the frames.
- Network errors: `ECONNRESET`, `ETIMEDOUT` and `socket hang up` usually come from a call to another service. Name the service, not the line that made the call.

## JavaScript in the browser

- Releases: set at build time, usually by a Sentry bundler plugin, from CI variables or the git commit. A deploy replaces the bundle, but open tabs run the old one until they reload, so older releases fade over hours, not minutes.
- Frames: minified unless source maps were uploaded for that release. Minified names change with each build, so the same error can open a new issue on each release.
- Filtered before Sentry: the SDK drops `Script error.` (a script from another origin without CORS headers), `ResizeObserver loop completed with undelivered notifications`, and a few errors known to come from ad blockers, in-app browsers and extensions.
- Noise: browser extensions (frames from `chrome-extension://` or `moz-extension://`), third-party scripts and bots. Rejections with a value that is not an `Error` arrive as `Non-Error promise rejection captured`, usually without a useful stack.
- Deploys: `ChunkLoadError` or `Failed to fetch dynamically imported module` right after a deploy usually means open tabs asking for chunks the deploy removed. The fix is in how the app handles it (a reload), not in the chunk.
- Next.js, Nuxt, SvelteKit and Remix report from the server as well; use the Node.js notes for those events.

## Electron

- One app, three sources: the main process (use the Node.js notes), the renderer (the browser notes), and native crashes from Chromium or Node, which arrive as minidumps (the C and C++ notes).
- Releases: the SDK names releases `appName@version`. People update on their own schedule, so use `client` and watch stale releases.

## Java and Kotlin on the server

- Releases: with Spring Boot's git information (the git-commit-id plugin), the release is the commit ID. Otherwise it is whatever `sentry.release` says.
- Filtered before Sentry: since sentry-spring 4.2, exceptions that an `@ExceptionHandler` handled are not reported. What arrives is what no handler resolved, plus log lines.
- Log lines: in Spring Boot, the Logback and Log4j2 integrations send ERROR records as events. Tomcat and Spring log some client problems at that level, such as `ClientAbortException` when a client hangs up before the response is written.
- Frames: `com.acme.billing.InvoiceService.issue(InvoiceService.java:42)` gives a package, a class and a file name, not a folder. Put package prefixes such as `com.acme.` in `code.in_app_paths`, and find the file under `src/main/java/` or `src/main/kotlin/` from its package.

## Android

- Releases: by default `package@versionName+versionCode`, such as `com.acme.shop@4.18.0+41800`. Set `releases.package` to the package name. A staged rollout keeps the newest release on a small share of devices for days, so compare its share of events with its share of users, not raw totals.
- ANRs: the main thread blocked for five seconds. On Android 11 and later the SDK reads them from the system on the next launch (mechanism `AppExitInfo`), so they arrive late and match the Play Console. Older Android versions use a watchdog (mechanism `ANR`) that reports false positives. ANRs whose stack has only system frames are grouped into one issue. A fatal ANR ends the app: rank it with unhandled crashes.
- Obfuscation: without the R8 or ProGuard mapping for a build, frames read like `a.b.c` and grouping suffers. The Sentry Gradle plugin uploads mappings.
- Native crashes from NDK code arrive as signals such as `SIGSEGV`; use the C and C++ notes.
- Frames: package names. Put `com.acme.shop.` in `code.in_app_paths` and find files under `app/src/main/java/` or `app/src/main/kotlin/`.
- Noise: network errors the app reports from its own catch blocks, such as `UnknownHostException` or `SocketTimeoutException`, mostly mean the device was offline.

## iOS and macOS

- Releases: by default `CFBundleIdentifier@CFBundleShortVersionString+CFBundleVersion`, such as `com.acme.shop@4.18.0+812`. Set `releases.package` to the bundle ID.
- App hangs: `App Hanging` events when the main thread is blocked, on by default since SDK 8.0.0.
- Watchdog terminations: `WatchdogTermination: The OS watchdog terminated your app, possibly because it overused RAM.` The SDK infers these on the next launch from heuristics, and only for an app that was in the foreground. Memory pressure is the usual cause. They carry no stack of the moment the app was killed, so read the breadcrumbs and memory context before you blame a line of code. They end the app: rank them with unhandled crashes.
- Symbolication: frames need the dSYM of each build. Without it they show addresses instead of function names.
- Frames: the module (your app target) and a file name, without folders. Put the module name in `code.in_app_paths` and find the file with `git ls-files`.

## .NET

- Releases: without `Release`, the SDK uses `SENTRY_RELEASE`, then the entry assembly's informational version, then its assembly version, as `<assembly-name>@<version>`, such as `Acme.Payments@2.4.1`. Set `releases.package` to the assembly name. If the version part never changes between deploys, the project doesn't set a version, and release comparisons tell you nothing.
- Log lines: `ILogger` entries at or above `MinimumEventLevel` (Error unless changed) become events.
- Cancellation: `OperationCanceledException` or `TaskCanceledException` from a request the client aborted is noise. A `TaskCanceledException` from `HttpClient` that mentions `HttpClient.Timeout` is a timeout of an outgoing call, which is not noise.
- Client disconnects: `BadHttpRequestException: Unexpected end of request content` and `ConnectionResetException` mean the client went away.
- Frames: namespaces and methods, such as `Acme.Payments.Orders.OrderService.PlaceAsync`; async methods add compiler-generated frames around them. Put namespace prefixes such as `Acme.Payments.` in `code.in_app_paths`. `System.*` and `Microsoft.*` frames are outside your code.

## Go

- Releases: without `Release`, the SDK derives one from environment variables or the git repository in the working directory. Compiled binaries usually get it at build time, for example with `-ldflags "-X main.release=..."`.
- Titles: the Go type of the error comes first, such as `*errors.errorString` or `*fmt.wrapError`. The message after it is what identifies the error.
- Stacks: errors from `errors.New` and `fmt.Errorf` carry no stack, so the frames show where the error was reported, not where it started. The wrapped message (`fetch order: query: context deadline exceeded`) is the better trail.
- Panics: the SDK's HTTP middleware recovers them and reports them at level fatal. Runtime panics have runtime types, such as `runtime.boundsError` (index out of range) or `runtime.errorString` (nil pointer dereference).
- Frames: function names carry the module path. Put it in `code.in_app_paths`, such as `github.com/acme/ingest/`.
- Noise: `context canceled` means the caller went away. `context deadline exceeded` is a timeout and is not noise.

## Rust

- Releases: `sentry::release_name!()` names releases after the crate, `crate-name@version`; `SENTRY_RELEASE` also works. Set `releases.package` to the crate name.
- Panics: the panic integration, on by default, reports them as unhandled at level fatal, with the type `panic`.
- Errors: `capture_error` and the `anyhow` integration send the error with its `source()` chain. Error-level `tracing` events become issues when the app adds the error layer (older versions of sentry-tracing did it by default). Each `error!` line is then an issue, and one with a constant message is often a deliberate report.
- Frames: function paths such as `acme_router::proxy::forward`, with the crate name in underscores. File and line need debug information in the release build (for example `debug = "line-tables-only"` in the release profile) or debug files uploaded to Sentry.
- Noise: `Broken pipe (os error 32)` and `Connection reset by peer (os error 104)` when the app logs client disconnects at error level.

## PHP

- Releases: read from `SENTRY_RELEASE` unless the config sets one.
- Laravel: exceptions reach Sentry through Laravel's exception handler, so whatever Laravel doesn't report never arrives: HTTP exceptions such as 404 and 405, validation and authentication failures, missing models, and anything in `dontReport`. A failing queued job can report each attempt, so count jobs, not events.
- PHP errors: warnings and notices that `error_reporting()` covers arrive as events; the SDK's `error_types` option changes which.
- Frames: file paths, absolute (`/var/www/html/app/...`) unless the SDK's `prefixes` option strips the project folder. `vendor/` is outside your code.

## C and C++

- Releases: the app sets the release when it starts the SDK.
- Crashes: arrive as minidumps or crash reports, unhandled and at level fatal, titled by the signal or exception: `SIGSEGV` or `SIGABRT` on Linux, macOS and Android, `EXCEPTION_ACCESS_VIOLATION_READ` or `EXCEPTION_STACK_OVERFLOW` on Windows.
- Symbols: every build needs its debug files uploaded (PDB, dSYM or ELF debug information), plus the binaries for unwind information. Without them, frames are addresses and one crash can scatter across many issues. Sentry lists the missing files under Project Settings > Processing Issues.
- Outside your code: crashes whose top frames sit in a graphics driver, a DLL injected by an overlay or antivirus, or the operating system. Each frame names its module (the binary); check it before you blame your code.
- Frames: source paths from the build machine, often absolute and with backslashes on Windows.
