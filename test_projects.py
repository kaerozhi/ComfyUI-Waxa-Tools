"""Tests for the projects store: one JSON file, replaced whole."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest import mock

import projects


def clip(asset_id="a1", **extra):
    data = {"asset_id": asset_id, "in_sec": 1.5, "out_sec": 4}
    data.update(extra)
    return data


def tree(**extra):
    data = {
        "name": "仓鼠的冒险",
        "description": "第一集",
        "tags": ["仓鼠", "冒险"],
        "episodes": [
            {
                "kind": "episode",
                "number": 1,
                "name": "灯塔",
                "acts": [
                    {
                        "name": "第一幕",
                        "scenes": [{"name": "开场", "clips": [clip()]}],
                    }
                ],
            }
        ],
        "resources": [
            {"kind": "setting", "category": "character", "name": "仓鼠", "asset_ids": ["r1"]}
        ],
    }
    data.update(extra)
    return data


class ProjectStoreTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.mkdtemp(prefix="waxa-projects-")
        self.path = os.path.join(self.directory, "waxa", "projects.json")
        self.patch = mock.patch.dict(os.environ, {"WAXA_PROJECTS_FILE": self.path})
        self.patch.start()

    def tearDown(self):
        self.patch.stop()

    def test_create_and_list(self):
        project = projects.create_project(tree())
        self.assertTrue(project["id"].startswith("prj-"))
        self.assertEqual(project["rev"], 1)
        self.assertTrue(os.path.exists(self.path))

        listing = projects.list_projects()
        self.assertEqual(len(listing["projects"]), 1)
        summary = listing["projects"][0]
        self.assertEqual(summary["name"], "仓鼠的冒险")
        self.assertEqual(summary["episodes"], 1)
        self.assertEqual(summary["acts"], 1)
        self.assertEqual(summary["scenes"], 1)
        self.assertEqual(summary["clips"], 1)
        self.assertEqual(summary["resources"], 1)

    def test_save_roundtrip_and_revision(self):
        project = projects.create_project(tree())
        updated = projects.save_project(project["id"], tree(name="改名"), project["rev"])
        self.assertEqual(updated["name"], "改名")
        self.assertEqual(updated["rev"], 2)
        self.assertEqual(updated["created_at"], project["created_at"])

        reloaded = projects.get_project(project["id"])
        self.assertEqual(reloaded["name"], "改名")
        self.assertEqual(reloaded["rev"], 2)

    def test_stale_revision_is_refused(self):
        project = projects.create_project(tree())
        projects.save_project(project["id"], tree(name="A"), project["rev"])
        with self.assertRaises(ValueError):
            projects.save_project(project["id"], tree(name="B"), project["rev"])
        self.assertEqual(projects.get_project(project["id"])["name"], "A")

    def test_save_without_revision_overwrites(self):
        project = projects.create_project(tree())
        saved = projects.save_project(project["id"], tree(name="B"), None)
        self.assertEqual(saved["name"], "B")

    def test_unknown_keys_and_bad_clips_are_dropped(self):
        project = projects.create_project(
            tree(
                garbage="drop me",
                episodes=[
                    {
                        "kind": "nonsense",
                        "acts": [
                            {
                                "scenes": [
                                    {
                                        "clips": [
                                            clip(out_sec=0),  # out before in: open ended
                                            {"name": "no asset"},
                                            clip("a2", version_id="take-2"),
                                        ]
                                    }
                                ]
                            }
                        ],
                    }
                ],
            )
        )
        self.assertNotIn("garbage", project)
        episode = project["episodes"][0]
        self.assertEqual(episode["kind"], "episode")
        clips = episode["acts"][0]["scenes"][0]["clips"]
        self.assertEqual([c["asset_id"] for c in clips], ["a1", "a2"])
        self.assertIsNone(clips[0]["out_sec"])
        self.assertEqual(clips[0]["in_sec"], 1.5)
        self.assertEqual(clips[1]["version_id"], "take-2")
        self.assertIsNone(clips[0]["version_id"])

    def test_limits_truncate_instead_of_hanging(self):
        project = projects.create_project(
            tree(
                episodes=[
                    {
                        "acts": [
                            {
                                "scenes": [
                                    {"clips": [clip(f"a{i}") for i in range(600)]}
                                ]
                            }
                        ]
                    }
                ]
            )
        )
        clips = project["episodes"][0]["acts"][0]["scenes"][0]["clips"]
        self.assertEqual(len(clips), projects.LIMITS["clips"])

    def test_corrupt_file_is_kept_aside(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        listing = projects.list_projects()
        self.assertEqual(listing["projects"], [])
        leftovers = [n for n in os.listdir(os.path.dirname(self.path)) if ".corrupt-" in n]
        self.assertEqual(len(leftovers), 1)
        with open(os.path.join(os.path.dirname(self.path), leftovers[0]), encoding="utf-8") as handle:
            self.assertEqual(handle.read(), "{not json")

    def test_failed_write_leaves_previous_file_untouched(self):
        project = projects.create_project(tree(name="原始"))
        with mock.patch.object(projects.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                projects.create_project(tree(name="新"))
        with open(self.path, encoding="utf-8") as handle:
            stored = json.load(handle)
        self.assertEqual(len(stored["projects"]), 1)
        self.assertEqual(stored["projects"][0]["name"], "原始")
        self.assertFalse(
            [n for n in os.listdir(os.path.dirname(self.path)) if n.endswith(".tmp")]
        )
        self.assertEqual(projects.get_project(project["id"])["name"], "原始")

    def test_delete(self):
        project = projects.create_project(tree())
        self.assertTrue(projects.delete_project(project["id"]))
        self.assertFalse(projects.delete_project(project["id"]))
        self.assertEqual(projects.list_projects()["projects"], [])

    def test_save_unknown_project(self):
        with self.assertRaises(KeyError):
            projects.save_project("prj-missing", tree(), None)

    def test_clip_asset_ids_collects_every_reference(self):
        project = projects.create_project(
            tree(
                episodes=[
                    {
                        "acts": [
                            {
                                "scenes": [
                                    {
                                        "clips": [
                                            clip("a1"),
                                            clip("a2", version_id="a3"),
                                        ]
                                    }
                                ]
                            }
                        ]
                    }
                ]
            )
        )
        self.assertEqual(set(projects.project_clip_ids(project)), {"a1", "a2", "a3", "r1"})

    def test_copy_is_detached(self):
        project = projects.create_project(tree())
        duplicate = projects.copy_project(project)
        duplicate["episodes"][0]["acts"][0]["scenes"][0]["clips"][0]["asset_id"] = "changed"
        self.assertEqual(
            projects.get_project(project["id"])["episodes"][0]["acts"][0]["scenes"][0]["clips"][0][
                "asset_id"
            ],
            "a1",
        )


if __name__ == "__main__":
    unittest.main()
