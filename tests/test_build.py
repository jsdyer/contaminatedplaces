import json
import gzip
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import ROOT, build, metadata


class BuildTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "web", self.root / "web")
        shutil.copyfile(ROOT / "tool.json", self.root / "tool.json")
        (self.root / "data").mkdir()
        shutil.copyfile(ROOT / "data/mine-costs.json", self.root / "data/mine-costs.json")
        self.costs = json.loads((self.root / "data/mine-costs.json").read_text())
        config = json.loads((ROOT / "config/source.json").read_text())
        config.update(minimum_records=2, minimum_provinces=2)
        (self.root / "config").mkdir()
        (self.root / "config/source.json").write_text(json.dumps(config))
        self.rows = [
            dict(id="C1048001", name="Giant Mine", province="Northwest Territories",
                 geo=[62.5, -114.3], country="Canada", status="Active", steps=["02", "03"],
                 fiscal_year=max(self.costs["series"]["C1048001"]), contaminants=["Lead"],
                 media=["Soil"], contamination_media=[["Lead", "Soil"]]),
            dict(id="C2503001", name="Faro Mine", province="Yukon",
                 geo=None, country="Canada", status="Active", steps=["02"],
                 fiscal_year=max(self.costs["series"]["C2503001"]), contaminants=[],
                 media=[], contamination_media=[]),
            dict(id="00000005", name="Overseas", province="", geo=[0, 12.5],
                 country="Gabon", status="Closed", fiscal_year="", steps=[],
                 contaminants=[], media=[], contamination_media=[]),
        ]
        self.status = dict(schema_version=1, count=3, mapped=2, checked_at=self.costs["checked_at"],
                           latest_fiscal_year=max(r["fiscal_year"] for r in self.rows),
                           retrieved=self.costs["checked_at"][:10], source_sha256=self.costs["source_sha256"],
                           sources=[dict(url=config["catalogue_url"], download=config["download_url"])])
        self.save()

    def save(self, update_digest=True):
        raw = json.dumps({"schema_version": 1, "sites": self.rows}).encode()
        if update_digest:
            self.status["sites_sha256"] = hashlib.sha256(raw).hexdigest()
        (self.root / "data/status.json").write_text(json.dumps(self.status))
        (self.root / "data/sites.json.gz").write_bytes(gzip.compress(raw))
        (self.root / "data/mine-costs.json").write_text(json.dumps(self.costs))

    def test_summary_counts_unmapped_overseas_and_missing_years(self):
        self.rows.reverse()
        self.save()
        build(self.root)
        folder = self.root / "dist/data"
        summary = json.loads((folder / "reconciliation.json").read_text())
        self.assertEqual(summary["sites_sha256"], hashlib.sha256((folder / "sites.json").read_bytes()).hexdigest())
        self.assertEqual(summary["source_sha256"], self.costs["source_sha256"])
        self.assertEqual(summary["by_region"], [
            dict(region="Northwest Territories", sites=1, mapped=1),
            dict(region="Outside Canada", sites=1, mapped=1),
            dict(region="Yukon", sites=1, mapped=0)])
        self.assertEqual(sum(r["sites"] for r in summary["by_fiscal_year"]), 3)
        self.assertEqual(summary["by_fiscal_year"][0], dict(year="", sites=1))

    def test_build_rejects_mismatches_before_replacing_dist(self):
        build(self.root)
        path = self.root / "dist/data/reconciliation.json"
        expected = path.read_bytes()
        for target, key, value in [
                (self.status, "count", 2), (self.status, "mapped", 1),
                (self.status, "latest_fiscal_year", "2001-2002"),
                (self.status["sources"][0], "download", "https://example.org/not-the-source.zip"),
                (self.costs, "source_sha256", "7" * 64), (self.costs, "checked_at", "2000-01-01T00:00:00Z"),
                (self.rows[0], "province", "Ontario"), (self.rows[0], "fiscal_year", "2022-2023"),
                (self.rows[0], "contamination_media", [["Lead", "Water"]]),
                (self.rows[0], "geo", [False, 12]), (self.rows[0], "geo", [0, 0]),
                (self.rows[0], "geo", [91, -110]), (self.rows[0], "geo", [62.5]),
                (self.rows[2], "id", "C1048001"), (self.rows[2], "id", ""),
                (self.rows[2], "fiscal_year", "2001-2003"), (self.rows[2], "steps", ["01"])]:
            with self.subTest(key=key, value=value):
                previous = target[key]
                target[key] = value
                self.save()
                with self.assertRaises(ValueError):
                    build(self.root)
                self.assertEqual(path.read_bytes(), expected)
                target[key] = previous

    def test_same_count_swapped_payload_fails_even_if_aggregates_agree(self):
        self.rows[2]["id"] = "00000006"
        self.save(update_digest=False)
        with self.assertRaisesRegex(ValueError, "edition"):
            build(self.root)

    def edit(self, **changes):
        tool = json.loads((self.root / "tool.json").read_text())
        tool.update(changes)
        (self.root / "tool.json").write_text(json.dumps(tool))

    def test_build_is_scoped_to_web_and_escapes_metadata(self):
        (self.root / "private.txt").write_text("must not publish")
        self.edit(title='<img src=x onerror="bad()">')
        build(self.root)
        page = (self.root / "dist/index.html").read_text()
        self.assertIn('&lt;img', page)
        self.assertNotIn('<img', page)
        self.assertNotIn('{{', page)
        self.assertIn('href="./style.css"', page)
        self.assertFalse((self.root / "dist/private.txt").exists())
        self.assertTrue((self.root / "dist/.nojekyll").exists())

    def test_every_public_page_loads_the_shared_counter_once(self):
        build(self.root)
        pages = sorted((self.root / "dist").glob("*.html"))
        self.assertEqual([page.name for page in pages], ["halifax.html", "index.html", "langley.html", "mine-cleanup-costs.html"])
        for page in pages:
            with self.subTest(page=page.name):
                markup = page.read_text()
                self.assertEqual(markup.count('src="/assets/tool-metrics.js"'), 1)
                self.assertIn('src="/assets/tool-metrics.js" referrerpolicy="no-referrer"', markup)

    def test_url_matches_tool_id(self):
        self.edit(url="/different/")
        with self.assertRaises(ValueError): metadata(self.root)

    def test_browser_access_is_explicit(self):
        self.edit(access="install")
        with self.assertRaisesRegex(ValueError, "immediately usable"):
            metadata(self.root)

    def test_failed_build_keeps_existing_output(self):
        build(self.root)
        existing = (self.root / "dist/index.html").read_bytes()
        self.edit(source="javascript:bad()")
        with self.assertRaises(ValueError): build(self.root)
        self.assertEqual((self.root / "dist/index.html").read_bytes(), existing)


if __name__ == "__main__": unittest.main()
