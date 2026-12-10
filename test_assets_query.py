"""Offline tests for the asset query WHERE-builder and path helpers.

These never open the real ComfyUI database: ``_build_where`` only produces a
SQL string and parameters, and the media roots are redirected to a temp dir.

Run with the ComfyUI venv:

    & "D:\\AI\\ComfyUI\\venv\\Scripts\\python.exe" -X utf8 test_assets_query.py
"""

from __future__ import annotations

import importlib.util
import os
import sys
import tempfile
import types
import unittest
from datetime import datetime
from pathlib import Path


PACK_DIR = Path(__file__).resolve().parent
COMFY_ROOT = PACK_DIR.parents[1]
sys.path.insert(0, str(COMFY_ROOT))
os.environ["WAXA_DISABLE_ROUTES"] = "1"

pkg = types.ModuleType("waxa_test_pkg")
pkg.__path__ = [str(PACK_DIR)]
sys.modules["waxa_test_pkg"] = pkg

spec = importlib.util.spec_from_file_location(
    "waxa_test_pkg.assets_query", PACK_DIR / "assets_query.py"
)
assets_query = importlib.util.module_from_spec(spec)
sys.modules["waxa_test_pkg.assets_query"] = assets_query
spec.loader.exec_module(assets_query)

import folder_paths  # noqa: E402


class RootPrefixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="waxa-query-test-")
        self.roots = {
            "output": os.path.join(self.tmp, "output"),
            "input": os.path.join(self.tmp, "input"),
            "temp": os.path.join(self.tmp, "temp"),
        }
        for path in self.roots.values():
            os.makedirs(path, exist_ok=True)
        self._originals = {
            name: getattr(folder_paths, f"get_{name}_directory")
            for name in self.roots
        }
        for name, path in self.roots.items():
            setattr(
                folder_paths,
                f"get_{name}_directory",
                lambda p=path: p,
            )

    def tearDown(self):
        for name, fn in self._originals.items():
            setattr(folder_paths, f"get_{name}_directory", fn)

    def test_prefix_variants_cover_both_separators(self):
        native = os.path.join(self.roots["output"], "")
        variants = assets_query._prefix_variants(native)
        self.assertIn(native, variants)
        if os.sep == "\\":
            self.assertIn(native.replace("\\", "/"), variants)
        else:
            self.assertIn(native.replace("/", "\\"), variants)

    def test_media_source_matches_both_separator_shapes(self):
        where, params = assets_query._build_where({"source": "media"})
        sql = " ".join(where)
        self.assertIn("ac.path >= ?", sql)
        # Every root contributes an OR branch; the parameter list must carry
        # both the native and the alternate separator prefix.
        self.assertGreaterEqual(sql.count("ac.path >= ?"), 6)
        joined = "\n".join(p for p in params if isinstance(p, str))
        for name in ("output", "input", "temp"):
            native = os.path.join(self.roots[name], "")
            self.assertIn(native, joined)
            if os.sep == "\\":
                self.assertIn(native.replace("\\", "/"), joined)

    def test_single_source_uses_one_root(self):
        where, params = assets_query._build_where({"source": "input"})
        sql = " ".join(where)
        self.assertIn("ac.path >= ?", sql)
        joined = "\n".join(p for p in params if isinstance(p, str))
        self.assertIn(os.path.join(self.roots["input"], ""), joined)
        self.assertNotIn(self.roots["output"], joined)

    def test_all_source_has_no_path_range(self):
        where, _ = assets_query._build_where({"source": "all"})
        self.assertFalse(any("ac.path >=" in clause for clause in where))

    def test_folder_recursive_and_non_recursive(self):
        recursive_sql, recursive_params = assets_query._build_where(
            {"source": "output", "folder": "sub/dir", "folder_recursive": "1"}
        )
        self.assertNotIn("instr(substr", " ".join(recursive_sql))
        joined = "\n".join(p for p in recursive_params if isinstance(p, str))
        self.assertIn(os.path.join(self.roots["output"], "sub", "dir", ""), joined)

        flat_sql, flat_params = assets_query._build_where(
            {"source": "output", "folder": "sub/dir", "folder_recursive": "0"}
        )
        flat = " ".join(flat_sql)
        self.assertIn("char(92)", flat)
        self.assertIn("'/')", flat)
        # The non-recursive offset is a numeric parameter.
        self.assertTrue(any(isinstance(p, int) for p in flat_params))

    def test_folder_traversal_is_normalised(self):
        self.assertEqual(
            assets_query._relative_folder("a/../../b"), "b"
        )
        self.assertEqual(assets_query._relative_folder("/a/b/"), "a/b")
        self.assertEqual(assets_query._relative_folder("a\\b\\c"), "a/b/c")
        self.assertEqual(assets_query._relative_folder("../.."), "")


class FilterClauseTests(unittest.TestCase):
    def test_rating_tags_search(self):
        where, params = assets_query._build_where(
            {
                "source": "all",
                "rating": "5",
                "tags": "a, b",
                "q": "cat",
                "search_field": "name",
            }
        )
        sql = " ".join(where)
        self.assertIn("waxa_rating", sql)
        self.assertIn("asset_tags", sql)
        self.assertIn("a.name like", sql)
        self.assertTrue(any("cat" in str(p) for p in params))
        # Both comma-separated tags become independent EXISTS clauses.
        self.assertEqual(sql.count("exists (select 1 from asset_tags"), 2)

    def test_tag_search_field(self):
        where, _ = assets_query._build_where(
            {"source": "all", "q": "dog", "search_field": "tag"}
        )
        self.assertIn("asset_tags st", " ".join(where))

    def test_meta_flags(self):
        where, _ = assets_query._build_where(
            {
                "source": "all",
                "has_meta": "1",
                "has_workflow": "1",
                "has_prompt": "1",
            }
        )
        sql = " ".join(where)
        self.assertIn("a.system_metadata is not null", sql)
        # Workflow/prompt sidecar filters are added by the caller only when an
        # index exists; _build_where itself only handles has_meta.
        self.assertNotIn("f.has_workflow", sql)

    def test_day_bounds_are_local_and_inclusive(self):
        start = assets_query._day_bounds_ns("2026-12-10", end=False)
        end = assets_query._day_bounds_ns("2026-12-10", end=True)
        self.assertEqual(
            start,
            int(datetime(2026, 12, 10, 0, 0, 0).timestamp() * 1_000_000_000),
        )
        self.assertEqual(
            end,
            int(
                datetime(2026, 12, 10, 23, 59, 59, 999999).timestamp()
                * 1_000_000_000
            ),
        )
        self.assertIsNone(assets_query._day_bounds_ns("not-a-date", end=False))
        self.assertIsNone(assets_query._day_bounds_ns("", end=False))


if __name__ == "__main__":
    unittest.main(verbosity=2)
