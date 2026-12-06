import json
import gzip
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
        (self.root / "data/status.json").write_text(json.dumps({"count": 1}))
        (self.root / "data/sites.json.gz").write_bytes(gzip.compress(json.dumps({"schema_version": 1, "sites": [{"id": "TEST"}]}).encode()))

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
