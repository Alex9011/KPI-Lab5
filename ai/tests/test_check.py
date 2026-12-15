"""Negative tests for the component model checker, not the library application.

Each test works on a temporary copy; no checked-in diagram is damaged.
"""
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


class CheckerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="lab5-check-")
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name) / "project"
        shutil.copytree(
            ROOT, self.project,
            ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"),
        )

    def run_check(self, *args):
        return subprocess.run(
            [sys.executable, "ai/check.py", *map(str, args)],
            cwd=self.project, capture_output=True, text=True,
            encoding="utf-8", errors="replace",
        )

    def assert_fail(self, message, *args):
        result = self.run_check(*args)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        self.assertIn(message, result.stdout, result.stdout + result.stderr)

    def source(self):
        return self.project / "component.puml"

    def audit(self):
        return self.project / "ai/audit.md"

    def audit_row(self, dep_id):
        text = self.audit().read_text(encoding="utf-8")
        return next(
            (line for line in text.splitlines()
             if re.match(r"^\|\s*" + dep_id + r"\s*\|", line)),
            None,
        )

    def test_valid_model(self):
        result = self.run_check("--source-only")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_reverse_dependency(self):
        source = self.source().read_text(encoding="utf-8")
        source = source.replace("@enduml", "LibraryDB <.. UI\n@enduml")
        self.source().write_text(source, encoding="utf-8", newline="\n")
        self.assert_fail("Unexpected diagram edge", "--source-only")

    def test_reverse_dependency_without_spaces(self):
        source = self.source().read_text(encoding="utf-8")
        source = source.replace("@enduml", "LibraryDB<..UI\n@enduml")
        self.source().write_text(source, encoding="utf-8", newline="\n")
        self.assert_fail("Unexpected diagram edge", "--source-only")

    def test_wrong_provider(self):
        row = self.audit_row("D04")
        self.assertIsNotNone(row)
        cells = row.strip().strip("|").split("|")
        self.assertNotEqual(cells[2].strip(), "LibraryDB")
        cells[2] = " LibraryDB "
        changed = "|" + "|".join(cells) + "|"
        text = self.audit().read_text(encoding="utf-8")
        self.audit().write_text(text.replace(row, changed, 1), encoding="utf-8", newline="\n")
        self.assert_fail("Audit dependency mismatch: D04", "--source-only")

    def test_duplicate_dependency(self):
        row = self.audit_row("D04")
        self.assertIsNotNone(row)
        text = self.audit().read_text(encoding="utf-8")
        self.audit().write_text(text.replace(row, row + "\n" + row, 1),
                                encoding="utf-8", newline="\n")
        self.assert_fail("Duplicate audit dependency: D04", "--source-only")

    def test_valid_svg(self):
        svg = self.project / "render/component.svg"
        result = self.run_check("--compare-svg", svg)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_svg_missing_arrow_with_same_label(self):
        svg = (self.project / "render/component.svg").read_text(encoding="utf-8")
        groups = re.findall(r'<g\b[^>]*class="link"[^>]*>.*?</g>', svg, re.S)
        link = next((group for group in groups if re.search(r">D04(?:</text>|<)", group)), None)
        self.assertIsNotNone(link, "Expected D04 link in the official PlantUML SVG")
        altered, count = re.subn(r"<(?:path|polygon|polyline|line)\b[^>]*/>", "", link, count=1)
        self.assertEqual(count, 1, "Expected a geometry element in D04")
        self.assertIn("D04", altered)
        copy = Path(self.temp.name) / "fresh-altered.svg"
        copy.write_text(svg.replace(link, altered, 1), encoding="utf-8", newline="\n")
        self.assert_fail("Committed SVG differs from fresh render", "--compare-svg", copy)

    def test_stale_render_manifest(self):
        source = self.source().read_bytes()
        self.source().write_bytes(source.replace(b"@enduml", b"\n@enduml"))
        self.assert_fail("Source or render hash differs from manifest")


if __name__ == "__main__":
    unittest.main()
