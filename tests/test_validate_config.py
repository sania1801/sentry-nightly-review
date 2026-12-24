import copy
import importlib.util
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "sentry-nightly-review"

_spec = importlib.util.spec_from_file_location("validate_config", SKILL / "scripts" / "validate_config.py")
vc = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = vc  # dataclasses look the module up while the class is built
_spec.loader.exec_module(vc)

MINIMAL = {"version": 1, "sentry": {"org": "acme", "projects": ["acme-api"]}}


def config(**settings):
    """MINIMAL plus settings given as dotted keys: config(**{"window.hours": 48})."""
    data = copy.deepcopy(MINIMAL)
    for dotted, value in settings.items():
        node = data
        *parents, leaf = dotted.split(".")
        for part in parents:
            node = node.setdefault(part, {})
        node[leaf] = value
    return data


def run(data):
    return vc.validate(data)


class ValidateTest(unittest.TestCase):
    def assertError(self, data, fragment):
        _, findings = run(data)
        self.assertTrue(
            any(fragment in message for message in findings.errors),
            f"no error containing {fragment!r} in {findings.errors}",
        )

    def assertWarning(self, data, fragment):
        _, findings = run(data)
        self.assertTrue(findings.ok, findings.errors)
        self.assertTrue(
            any(fragment in message for message in findings.warnings),
            f"no warning containing {fragment!r} in {findings.warnings}",
        )

    def assertClean(self, data):
        _, findings = run(data)
        self.assertEqual(findings.errors, [])
        self.assertEqual(findings.warnings, [])

    def test_examples_are_valid(self):
        examples = sorted((ROOT / "examples").glob("*.yml"))
        self.assertGreaterEqual(len(examples), 5)
        for path in examples:
            with self.subTest(example=path.name):
                _, findings = run(vc.load_yaml(path))
                self.assertEqual(findings.errors, [])
                self.assertEqual(findings.warnings, [])

    def test_minimal_config_gets_defaults(self):
        settings, findings = run(MINIMAL)
        self.assertTrue(findings.ok)
        self.assertEqual(settings["mode"], "report")
        self.assertEqual(settings["project_name"], "acme-api")
        self.assertEqual(settings["window"]["hours"], 24)
        self.assertEqual(settings["tracker"]["type"], "none")
        self.assertEqual(settings["report"]["destination"], "stdout")
        self.assertEqual(settings["limits"]["max_new_tickets"], 1)

    def test_defaults_are_not_shared_between_runs(self):
        first, _ = run(MINIMAL)
        first["tracker"]["labels"].append("changed")
        second, _ = run(MINIMAL)
        self.assertEqual(second["tracker"]["labels"], ["sentry"])

    def test_required_keys(self):
        self.assertError({"version": 1}, "sentry.org: required")
        self.assertError({"version": 1}, "sentry.projects: required")
        self.assertError(config(**{"sentry.org": ""}), "sentry.org: required")
        self.assertError(config(**{"sentry.projects": []}), "at least one project")

    def test_empty_or_odd_top_level(self):
        self.assertError(None, "sentry.org: required")
        self.assertError(["a", "b"], "top level")

    def test_single_string_becomes_a_list(self):
        settings, findings = run(config(**{"sentry.projects": "acme-api", "tracker.labels": "bug"}))
        self.assertTrue(findings.ok)
        self.assertEqual(settings["sentry"]["projects"], ["acme-api"])
        self.assertEqual(settings["tracker"]["labels"], ["bug"])

    def test_null_section_takes_defaults(self):
        settings, findings = run(config(noise=None))
        self.assertTrue(findings.ok)
        self.assertEqual(settings["noise"]["levels"], ["info", "debug"])

    def test_section_must_be_a_mapping(self):
        self.assertError(config(window=24), "window: expected a group of settings")

    def test_unknown_key_suggests_the_right_one(self):
        self.assertWarning(config(**{"limits.max_new_ticket": 2}), "did you mean limits.max_new_tickets?")
        self.assertWarning(config(colour="blue"), "colour: unknown setting")

    def test_types(self):
        self.assertError(config(**{"window.hours": "24"}), "expected a whole number")
        self.assertError(config(**{"window.hours": True}), "expected a whole number")
        self.assertError(config(**{"window.weekend_catchup": "yes"}), "expected true or false")
        self.assertError(config(**{"tracker.labels": [1, 2]}), "expected a list of text values")
        self.assertError(config(mode=["report"]), "expected text")

    def test_ranges_and_choices(self):
        self.assertError(config(**{"window.hours": 0}), "at least 1")
        self.assertError(config(**{"window.hours": 500}), "at most 168")
        self.assertError(config(mode="auto"), "must be one of report, comment, triage")
        self.assertError(config(version=2), "must be one of 1")
        self.assertError(config(**{"releases.kind": "mobile"}), "must be one of server, client")

    def test_modes_that_write_need_a_tracker(self):
        self.assertError(config(mode="comment"), "mode comment needs a tracker")
        self.assertError(config(mode="triage"), "mode triage needs a tracker")

    def test_jira(self):
        self.assertError(config(**{"tracker.type": "jira"}), "tracker.jira.site: required")
        self.assertError(config(**{"tracker.type": "jira"}), "tracker.jira.project: required")
        jira = {"tracker.type": "jira", "tracker.jira.site": "acme.atlassian.net", "tracker.jira.project": "OPS"}
        self.assertClean(config(**jira))
        self.assertError(config(**jira, **{"tracker.reopen_from": ["Done"]}), "tracker.reopen_to: required")
        self.assertClean(config(**jira, **{"tracker.reopen_from": ["Done"], "tracker.reopen_to": "Open"}))

    def test_github(self):
        self.assertError(config(**{"tracker.type": "github"}), "tracker.github.repo: required")
        self.assertError(
            config(**{"tracker.type": "github", "tracker.github.repo": "acme"}), "expected owner/name"
        )
        github = {"tracker.type": "github", "tracker.github.repo": "acme/api"}
        self.assertClean(config(**github, **{"tracker.reopen_from": ["completed"]}))
        self.assertWarning(config(**github, **{"tracker.reopen_from": ["Done"]}), "close reasons")
        self.assertWarning(config(**github, **{"tracker.triage_status": "Triage"}), "no workflow statuses")

    def test_linear(self):
        self.assertError(config(**{"tracker.type": "linear"}), "tracker.linear.team: required")
        self.assertClean(config(**{"tracker.type": "linear", "tracker.linear.team": "WEB"}))

    def test_reopening_a_decision_warns(self):
        jira = {"tracker.type": "jira", "tracker.jira.site": "acme.atlassian.net", "tracker.jira.project": "OPS"}
        for status in ("Won't Do", "Wont Fix", "Duplicate", "Canceled", "Rejected"):
            with self.subTest(status=status):
                self.assertWarning(
                    config(**jira, **{"tracker.reopen_from": ["Done", status], "tracker.reopen_to": "Open"}),
                    "records a person's decision",
                )

    def test_limits(self):
        self.assertError(config(**{"limits.max_new_tickets": 21}), "at most 20")
        self.assertClean(config(**{"limits.max_new_tickets": 5}))
        self.assertClean(
            config(**{"limits.max_candidates": 10, "limits.max_new_tickets": 10, "limits.max_comments": 10})
        )
        self.assertWarning(config(**{"limits.max_new_tickets": 6}), "checks only 5 issues")
        self.assertWarning(
            config(**{"limits.max_candidates": 8, "limits.max_comments": 12}),
            "limits.max_comments is 12, but a run checks only 8 issues",
        )
        self.assertWarning(
            config(
                mode="triage",
                **{"limits.max_new_tickets": 0, "tracker.type": "linear", "tracker.linear.team": "WEB"},
            ),
            "will not file tickets",
        )

    def test_slack_destinations_need_a_channel_id(self):
        self.assertError(config(**{"report.destination": "slack_canvas"}), "report.slack_channel_id: required")
        self.assertError(
            config(**{"report.destination": "slack_message", "report.slack_channel_id": "#alerts"}),
            "use the channel ID",
        )
        self.assertClean(config(**{"report.destination": "slack_message", "report.slack_channel_id": "C0123456789"}))

    def test_github_issue_comment_destination(self):
        self.assertError(config(**{"report.destination": "github_issue_comment"}), "report.github_issue: required")
        self.assertError(
            config(**{"report.destination": "github_issue_comment", "report.github_issue": "acme/api"}),
            "expected owner/repo#number",
        )
        self.assertClean(config(**{"report.destination": "github_issue_comment", "report.github_issue": "acme/api#42"}))

    def test_report_paths_and_titles_should_carry_the_date(self):
        self.assertWarning(
            config(**{"report.destination": "markdown", "report.markdown_path": "report.md"}), "overwrites"
        )
        self.assertWarning(config(**{"report.title": "Sentry review"}), "rerun cannot tell")

    def test_noise_levels(self):
        self.assertError(config(**{"noise.levels": ["verbose"]}), "unknown level")
        self.assertWarning(config(**{"noise.levels": ["info", "error"]}), "hides real errors")

    def test_redact_patterns_must_compile(self):
        self.assertError(config(**{"privacy.redact_patterns": ["["]}), "not a valid regular expression")

    def test_sentry_links(self):
        self.assertError(config(**{"sentry.issue_url": "https://acme.sentry.io/issues/"}), "{short_id}")
        self.assertError(config(**{"sentry.region_url": "us.sentry.io"}), "https:// URL")

    def test_platforms(self):
        self.assertClean(config(**{"sentry.platforms": ["python-django", "javascript-react"]}))
        self.assertClean(config(**{"sentry.platforms": "go"}))
        self.assertClean(config(**{"sentry.platforms": ["apple-ios"], "releases.kind": "client"}))
        self.assertWarning(config(**{"sentry.platforms": ["pyhton-django"]}), "did you mean python?")
        self.assertWarning(config(**{"sentry.platforms": ["flutter"]}), "no platform notes for 'flutter'")
        self.assertWarning(config(**{"sentry.platforms": ["android"]}), "use client, not server")

    def test_timezone(self):
        try:
            from zoneinfo import available_timezones
        except ImportError:
            self.skipTest("zoneinfo not available")
        if not available_timezones():
            self.skipTest("no time zone database")
        self.assertClean(config(**{"window.timezone": "Europe/Warsaw"}))
        self.assertError(config(**{"window.timezone": "Mars/Olympus"}), "unknown time zone")


class DocsTest(unittest.TestCase):
    ROW = re.compile(r"^\|\s*`([a-z_.]+)`\s*\|\s*(.+?)\s*\|")

    def documented_keys(self):
        rows, section = {}, None
        for line in (SKILL / "references" / "config.md").read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                section = line[3:].strip()
            elif section == "Keys":
                match = self.ROW.match(line)
                if match:
                    rows[match.group(1)] = match.group(2)
        return rows

    def test_reference_lists_every_key_once_with_its_default(self):
        rows = self.documented_keys()
        self.assertEqual(sorted(rows), sorted(vc.SPEC))
        for key, cell in rows.items():
            with self.subTest(key=key):
                field = vc.SPEC[key]
                if field.default is vc.REQUIRED:
                    self.assertEqual(cell, "required")
                    continue
                literal = re.fullmatch(r"`([^`]*)`", cell)
                if literal:
                    self.assertEqual(yaml.safe_load(literal.group(1)), field.default)

    def test_full_example_sets_every_key(self):
        data = vc.load_yaml(ROOT / "examples" / "full.yml")
        given = {}
        vc._flatten(data, "", given, vc.Findings())
        self.assertEqual(sorted(given), sorted(vc.SPEC))

    def test_platform_notes_cover_every_platform(self):
        text = (SKILL / "references" / "platforms.md").read_text(encoding="utf-8")
        # GitHub's heading anchors: lower case, punctuation dropped, spaces to hyphens.
        anchors = {
            re.sub(r"[^a-z0-9 -]", "", line[3:].strip().lower()).replace(" ", "-")
            for line in text.splitlines()
            if line.startswith("## ")
        }
        listed = set()
        for line in text.splitlines():
            row = re.match(r"^\| (`[a-z]+`(?:, `[a-z]+`)*) \| \[[^\]]+\]\(#([^)]+)\) \|", line)
            if row:
                listed.update(re.findall(r"`([a-z]+)`", row.group(1)))
                self.assertIn(row.group(2), anchors, f"no section for {row.group(2)}")
        self.assertEqual(listed, set(vc.PLATFORMS))
        self.assertLessEqual(vc.CLIENT_PLATFORMS, vc.PLATFORMS)


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, text):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = vc.main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def test_valid_file(self):
        path = self.write("ok.yml", yaml.safe_dump(MINIMAL))
        code, out, _ = self.main(str(path))
        self.assertEqual(code, 0)
        self.assertIn("OK", out)

    def test_print_outputs_json_settings(self):
        path = self.write("ok.yml", yaml.safe_dump(MINIMAL))
        code, out, _ = self.main(str(path), "--print")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["limits"]["max_comments"], 3)

    def test_invalid_file(self):
        path = self.write("bad.yml", "version: 1\nmode: auto\n")
        code, _, err = self.main(str(path))
        self.assertEqual(code, 1)
        self.assertIn("error: sentry.org: required", err)

    def test_unreadable_files(self):
        self.assertEqual(self.main(str(self.dir / "missing.yml"))[0], 2)
        broken = self.write("broken.yml", "sentry: [unclosed\n")
        self.assertEqual(self.main(str(broken))[0], 2)

    def test_duplicate_keys_are_rejected(self):
        path = self.write("dup.yml", "sentry:\n  org: a\n  projects: [b]\nsentry:\n  org: c\n")
        code, _, err = self.main(str(path))
        self.assertEqual(code, 2)
        self.assertIn("duplicate key", err)

    def test_default_locations(self):
        self.assertIsNone(vc.find_default(self.dir))
        nested = self.write(".claude/sentry-review.yml", yaml.safe_dump(MINIMAL))
        self.assertEqual(vc.find_default(self.dir), nested)
        root = self.write(".sentry-review.yml", yaml.safe_dump(MINIMAL))
        self.assertEqual(vc.find_default(self.dir), root)


if __name__ == "__main__":
    unittest.main()
