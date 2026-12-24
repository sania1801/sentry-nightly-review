#!/usr/bin/env python3
"""Check a sentry-nightly-review config and print the settings a run will use.

Usage:
    python3 validate_config.py [PATH] [--print]

PATH defaults to .sentry-review.yml, then .claude/sentry-review.yml.
--print writes the effective settings, defaults included, to stdout as JSON.

Exit status: 0 when the config is valid (warnings allowed), 1 when it has
errors, 2 when the file is missing or is not readable YAML.

Requires PyYAML (pip install pyyaml).
"""

from __future__ import annotations

import argparse
import copy
import difflib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

REQUIRED = object()
DEFAULT_PATHS = (".sentry-review.yml", ".claude/sentry-review.yml")


@dataclass(frozen=True)
class Field:
    kind: str  # "str", "int", "bool", or "list" (a list of strings)
    default: object = None
    choices: tuple = ()
    minimum: int | None = None
    maximum: int | None = None


# Every setting, by dotted path. references/config.md documents the same keys
# and defaults; tests/test_validate_config.py keeps the two in step.
SPEC = {
    "version": Field("int", 1, choices=(1,)),
    "project_name": Field("str"),
    "mode": Field("str", "report", choices=("report", "comment", "triage")),
    "sentry.org": Field("str", REQUIRED),
    "sentry.projects": Field("list", REQUIRED),
    "sentry.region_url": Field("str"),
    "sentry.environment": Field("str"),
    "sentry.issue_url": Field("str", "https://{org}.sentry.io/issues/{short_id}/"),
    "sentry.platforms": Field("list", []),
    "window.hours": Field("int", 24, minimum=1, maximum=168),
    "window.weekend_catchup": Field("bool", True),
    "window.timezone": Field("str", "UTC"),
    "releases.kind": Field("str", "server", choices=("server", "client")),
    "releases.package": Field("str"),
    "releases.prerelease_patterns": Field("list", ["*-*"]),
    "releases.stale_after_minor": Field("int", 2, minimum=1, maximum=50),
    "noise.levels": Field("list", ["info", "debug"]),
    "noise.ignore_titles": Field("list", []),
    "noise.ignore_issues": Field("list", []),
    "code.repo_path": Field("str"),
    "code.in_app_paths": Field("list", []),
    "tracker.type": Field("str", "none", choices=("none", "jira", "github", "linear")),
    "tracker.summary_prefix": Field("str", ""),
    "tracker.labels": Field("list", ["sentry"]),
    "tracker.triage_status": Field("str"),
    "tracker.reopen_from": Field("list", []),
    "tracker.reopen_to": Field("str"),
    "tracker.jira.site": Field("str"),
    "tracker.jira.project": Field("str"),
    "tracker.jira.issue_type": Field("str", "Bug"),
    "tracker.jira.parent": Field("str"),
    "tracker.github.repo": Field("str"),
    "tracker.linear.team": Field("str"),
    "tracker.linear.project": Field("str"),
    "limits.max_candidates": Field("int", 5, minimum=1, maximum=20),
    "limits.max_new_tickets": Field("int", 1, minimum=0, maximum=20),
    "limits.max_comments": Field("int", 3, minimum=0, maximum=20),
    "limits.comment_cooldown_days": Field("int", 7, minimum=0, maximum=90),
    "limits.new_ticket_min_events": Field("int", 10, minimum=1),
    "limits.new_ticket_min_users": Field("int", 2, minimum=1),
    "report.destination": Field(
        "str",
        "stdout",
        choices=("stdout", "markdown", "slack_canvas", "slack_message", "github_issue_comment"),
    ),
    "report.title": Field("str", "{project_name} Sentry review: {date}"),
    "report.quiet_day": Field("str", "short", choices=("short", "full")),
    "report.markdown_path": Field("str", "sentry-reviews/{date}.md"),
    "report.slack_channel_id": Field("str"),
    "report.slack_layout_canvas_id": Field("str"),
    "report.github_issue": Field("str"),
    "privacy.person_word": Field("str", "user"),
    "privacy.redact_patterns": Field("list", []),
}

LEVELS = ("fatal", "error", "warning", "info", "debug")
# The first part of a Sentry platform name (python-django -> python) for every
# platform that references/platforms.md has notes for.
PLATFORMS = frozenset({
    "ruby", "python", "node", "javascript", "electron", "java", "android", "apple", "cocoa",
    "dotnet", "csharp", "go", "rust", "php", "native", "minidump",
})
# Platforms whose users install builds and update them on their own schedule.
CLIENT_PLATFORMS = frozenset({"electron", "android", "apple", "cocoa"})
GITHUB_CLOSE_REASONS = ("completed", "not_planned", "duplicate")
SLACK_ID = re.compile(r"[CGD][A-Z0-9]{6,}")
GITHUB_REPO = re.compile(r"[\w.-]+/[\w.-]+")
GITHUB_ISSUE = re.compile(r"[\w.-]+/[\w.-]+#\d+")
# Closed states that record a person's decision rather than a fix.
DECISION = re.compile(r"won'?t|not.?planned|cancel|duplicate|reject|invalid|obsolete", re.IGNORECASE)


def _sections(keys):
    sections = set()
    for key in keys:
        parts = key.split(".")
        for end in range(1, len(parts)):
            sections.add(".".join(parts[:end]))
    return sections


SECTIONS = _sections(SPEC)


class ConfigFileError(Exception):
    """The config file is missing, unreadable, or not valid YAML."""


class Findings:
    def __init__(self):
        self.errors = []
        self.warnings = []

    def error(self, message):
        self.errors.append(message)

    def warn(self, message):
        self.warnings.append(message)

    @property
    def ok(self):
        return not self.errors


def load_yaml(path):
    """Parse a YAML file, refusing duplicate keys instead of keeping the last one."""
    try:
        import yaml
    except ImportError as exc:
        raise ConfigFileError("PyYAML is not installed (pip install pyyaml)") from exc

    class UniqueKeyLoader(yaml.SafeLoader):
        def construct_mapping(self, node, deep=False):
            seen = set()
            for key_node, _ in node.value:
                key = self.construct_object(key_node, deep=deep)
                try:
                    duplicate = key in seen
                    seen.add(key)
                except TypeError:  # unhashable key; PyYAML reports it below
                    continue
                if duplicate:
                    raise yaml.constructor.ConstructorError(
                        None, None, f"duplicate key {key!r}", key_node.start_mark
                    )
            return super().construct_mapping(node, deep=deep)

    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ConfigFileError(f"cannot read {path}: {exc.strerror or exc}") from exc
    try:
        return yaml.load(text, Loader=UniqueKeyLoader)  # a SafeLoader subclass
    except yaml.YAMLError as exc:
        raise ConfigFileError(f"{path} is not valid YAML: {exc}") from exc


def _describe(value):
    if isinstance(value, bool):
        return f"{str(value).lower()} (true/false)"
    if isinstance(value, int):
        return f"{value} (a number)"
    if isinstance(value, str):
        return f"{value!r} (text)"
    if isinstance(value, list):
        return "a list"
    if isinstance(value, dict):
        return "a mapping"
    return type(value).__name__


def _flatten(data, prefix, out, findings):
    for raw_key, value in data.items():
        key = f"{prefix}{raw_key}"
        if key in SECTIONS:
            if value is None:
                continue
            if not isinstance(value, dict):
                findings.error(f"{key}: expected a group of settings, got {_describe(value)}")
                continue
            _flatten(value, f"{key}.", out, findings)
        elif key in SPEC:
            out[key] = value
        else:
            hint = difflib.get_close_matches(key, list(SPEC) + sorted(SECTIONS), n=1)
            suffix = f" (did you mean {hint[0]}?)" if hint else ""
            findings.warn(f"{key}: unknown setting, ignored{suffix}")


def _check_value(key, value, field, findings):
    """Return the value to use, or None after recording an error."""
    if field.kind == "list":
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            findings.error(f"{key}: expected a list of text values, got {_describe(value)}")
            return None
    elif field.kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            findings.error(f"{key}: expected a whole number, got {_describe(value)}")
            return None
        if field.minimum is not None and value < field.minimum:
            findings.error(f"{key}: must be at least {field.minimum}, got {value}")
            return None
        if field.maximum is not None and value > field.maximum:
            findings.error(f"{key}: must be at most {field.maximum}, got {value}")
            return None
    elif field.kind == "bool":
        if not isinstance(value, bool):
            findings.error(f"{key}: expected true or false, got {_describe(value)}")
            return None
    elif not isinstance(value, str):
        findings.error(f"{key}: expected text, got {_describe(value)}")
        return None
    if field.choices and value not in field.choices:
        options = ", ".join(str(choice) for choice in field.choices)
        findings.error(f"{key}: must be one of {options}, got {value!r}")
        return None
    return value


def _known_timezone(name):
    if name == "UTC":
        return True
    try:
        from zoneinfo import ZoneInfo, available_timezones
    except ImportError:
        return True
    if not available_timezones():  # no time zone database to check against
        return True
    try:
        ZoneInfo(name)
    except (ValueError, OSError, LookupError):
        return False
    return True


def _cross_check(v, findings):
    if v["sentry.org"] == "":
        findings.error("sentry.org: required")
    projects = v["sentry.projects"]
    if projects is not None and (not projects or not all(p.strip() for p in projects)):
        findings.error("sentry.projects: list at least one project slug")
    region = v["sentry.region_url"]
    if region and not region.startswith("https://"):
        findings.error(f"sentry.region_url: expected an https:// URL, got {region!r}")
    if "{short_id}" not in v["sentry.issue_url"]:
        findings.error("sentry.issue_url: must contain {short_id}")
    for platform in v["sentry.platforms"]:
        family = platform.strip().lower().split("-")[0]
        if family not in PLATFORMS:
            hint = difflib.get_close_matches(family, sorted(PLATFORMS), n=1)
            suffix = f" (did you mean {hint[0]}?)" if hint else ""
            findings.warn(f"sentry.platforms: no platform notes for {platform!r}{suffix}; the general rules apply")
        elif family in CLIENT_PLATFORMS and v["releases.kind"] == "server":
            findings.warn(
                f"releases.kind: people update {platform} apps on their own schedule, so use client, not server"
            )

    if not _known_timezone(v["window.timezone"]):
        findings.error(
            f"window.timezone: unknown time zone {v['window.timezone']!r}"
            " (use an IANA name such as Europe/Warsaw)"
        )

    for level in v["noise.levels"]:
        if level not in LEVELS:
            findings.error(f"noise.levels: unknown level {level!r} (use {', '.join(LEVELS)})")
        elif level in ("fatal", "error"):
            findings.warn(f"noise.levels: {level!r} hides real errors from the review")

    for pattern in v["privacy.redact_patterns"]:
        try:
            re.compile(pattern)
        except re.error as exc:
            findings.error(f"privacy.redact_patterns: {pattern!r} is not a valid regular expression ({exc})")

    mode = v["mode"]
    tracker = v["tracker.type"]
    if mode in ("comment", "triage") and tracker == "none":
        findings.error(f"mode {mode} needs a tracker: set tracker.type")
    if tracker == "jira":
        for key in ("tracker.jira.site", "tracker.jira.project"):
            if not v[key]:
                findings.error(f"{key}: required when tracker.type is jira")
    elif tracker == "github":
        repo = v["tracker.github.repo"]
        if not repo:
            findings.error("tracker.github.repo: required when tracker.type is github")
        elif not GITHUB_REPO.fullmatch(repo):
            findings.error(f"tracker.github.repo: expected owner/name, got {repo!r}")
        for key in ("tracker.triage_status", "tracker.reopen_to"):
            if v[key]:
                findings.warn(f"{key}: GitHub issues have no workflow statuses, so this is ignored")
        for reason in v["tracker.reopen_from"]:
            if reason.lower() not in GITHUB_CLOSE_REASONS:
                findings.warn(
                    f"tracker.reopen_from: GitHub records {', '.join(GITHUB_CLOSE_REASONS)}"
                    f" as close reasons, not {reason!r}"
                )
    elif tracker == "linear":
        if not v["tracker.linear.team"]:
            findings.error("tracker.linear.team: required when tracker.type is linear")

    if v["tracker.reopen_from"] and tracker in ("jira", "linear") and not v["tracker.reopen_to"]:
        findings.error("tracker.reopen_to: required when tracker.reopen_from is set")
    for status in v["tracker.reopen_from"]:
        if DECISION.search(status):
            findings.warn(
                f"tracker.reopen_from: {status!r} records a person's decision;"
                " the review will reopen those tickets"
            )

    if mode == "triage" and v["limits.max_new_tickets"] == 0:
        findings.warn("limits.max_new_tickets is 0, so triage mode will not file tickets")
    candidates = v["limits.max_candidates"]
    for key in ("limits.max_new_tickets", "limits.max_comments"):
        if v[key] > candidates:
            findings.warn(
                f"{key} is {v[key]}, but a run checks only {candidates} issues"
                f" (limits.max_candidates), so it can't use more than {candidates}"
            )

    if "{date}" not in v["report.title"]:
        findings.warn("report.title has no {date}, so a rerun cannot tell today's report from older ones")
    destination = v["report.destination"]
    if destination in ("slack_canvas", "slack_message"):
        channel = v["report.slack_channel_id"]
        if not channel:
            findings.error(f"report.slack_channel_id: required for {destination}")
        elif not SLACK_ID.fullmatch(channel):
            findings.error(f"report.slack_channel_id: use the channel ID (like C0123456789), not {channel!r}")
    elif destination == "github_issue_comment":
        issue = v["report.github_issue"]
        if not issue:
            findings.error("report.github_issue: required for github_issue_comment")
        elif not GITHUB_ISSUE.fullmatch(issue):
            findings.error(f"report.github_issue: expected owner/repo#number, got {issue!r}")
    elif destination == "markdown" and "{date}" not in v["report.markdown_path"]:
        findings.warn("report.markdown_path has no {date}, so each run overwrites the last report")


def _nest(values):
    nested = {}
    for key, value in values.items():
        node = nested
        *parents, leaf = key.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = value
    return nested


def validate(data):
    """Return (effective settings, findings) for parsed YAML data.

    The settings are None when the top level is not a mapping.
    """
    findings = Findings()
    if data is None:
        data = {}
    if not isinstance(data, dict):
        findings.error(f"expected settings at the top level, got {_describe(data)}")
        return None, findings

    given = {}
    _flatten(data, "", given, findings)

    values = {}
    for key, field in SPEC.items():
        fallback = None if field.default is REQUIRED else copy.deepcopy(field.default)
        value = given.get(key)
        if value is None:
            if field.default is REQUIRED:
                findings.error(f"{key}: required")
            values[key] = fallback
            continue
        checked = _check_value(key, value, field, findings)
        values[key] = fallback if checked is None else checked

    _cross_check(values, findings)
    if not values["project_name"] and values["sentry.projects"]:
        values["project_name"] = values["sentry.projects"][0]
    return _nest(values), findings


def find_default(base="."):
    for name in DEFAULT_PATHS:
        candidate = Path(base) / name
        if candidate.is_file():
            return candidate
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check a sentry-nightly-review config file.")
    parser.add_argument(
        "path",
        nargs="?",
        help="config file (default: .sentry-review.yml, then .claude/sentry-review.yml)",
    )
    parser.add_argument(
        "--print",
        dest="print_settings",
        action="store_true",
        help="print the effective settings, defaults included, as JSON",
    )
    args = parser.parse_args(argv)

    path = Path(args.path) if args.path else find_default()
    if path is None:
        print(f"error: no config found (looked for {', '.join(DEFAULT_PATHS)})", file=sys.stderr)
        return 2
    try:
        data = load_yaml(path)
    except ConfigFileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    settings, findings = validate(data)
    for message in findings.errors:
        print(f"error: {message}", file=sys.stderr)
    for message in findings.warnings:
        print(f"warning: {message}", file=sys.stderr)
    if not findings.ok:
        return 1
    if args.print_settings:
        print(json.dumps(settings, indent=2))
    else:
        count = len(findings.warnings)
        note = f" ({count} warning{'' if count == 1 else 's'})" if count else ""
        print(f"{path}: OK{note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
