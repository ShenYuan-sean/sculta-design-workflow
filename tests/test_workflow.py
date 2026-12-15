import hashlib
import lzma
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from workflow import inside, prepare_cad, snapshot, verify_inputs


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.source = self.root / "part.step"
        self.archive = self.root / "part.step.xz"
        self.plan = {"inputs": {"part.step": hashlib.sha256(b"sample").hexdigest()},
                     "compressed": ["part.step"]}

    def test_inside(self):
        self.assertEqual(inside(self.root, "parts/../part.step"), self.source)
        for name in ("../outside", self.root.parent / "outside"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                inside(self.root, name)

    def test_check_then_restore(self):
        self.archive.write_bytes(lzma.compress(b"sample"))
        verify_inputs(self.root, self.plan)
        self.assertFalse(self.source.exists())
        verify_inputs(self.root, self.plan, restore=True)
        self.assertEqual(self.source.read_bytes(), b"sample")

    def test_plain_input_requires_matching_hash(self):
        plan = {"inputs": self.plan["inputs"]}
        self.source.write_bytes(b"sample")
        verify_inputs(self.root, plan)
        self.source.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            verify_inputs(self.root, plan)

    def test_wrong_archive_hash_prevents_extraction(self):
        self.archive.write_bytes(lzma.compress(b"different"))
        with self.assertRaises(ValueError):
            verify_inputs(self.root, self.plan, restore=True)
        self.assertFalse(self.source.exists())

    def test_restore_preserves_existing_edits(self):
        self.archive.write_bytes(lzma.compress(b"sample"))
        self.source.write_bytes(b"local edits")
        with self.assertRaises(ValueError):
            verify_inputs(self.root, self.plan, restore=True)
        self.assertEqual(self.source.read_bytes(), b"local edits")

    def test_snapshot_uses_working_files_without_caches(self):
        repo = self.root / "project"
        dest = self.root / "snapshot"
        subprocess.run(["git", "init", "-q", repo], check=True, cwd=self.root)
        (repo / ".gitignore").write_bytes(b"build/\n")
        (repo / "part.sculta").write_bytes(b"original")
        subprocess.run(["git", "-c", "core.autocrlf=false", "add", ".gitignore", "part.sculta"],
                       check=True, cwd=repo)
        (repo / "part.sculta").write_bytes(b"edited")
        (repo / "notes").mkdir()
        (repo / "notes/new file.md").write_bytes(b"new")
        (repo / "build").mkdir()
        (repo / "build/cache.bin").write_bytes(b"ignored")

        snapshot(repo, dest)
        self.assertEqual((dest / ".gitignore").read_bytes(), b"build/\n")
        self.assertEqual((dest / "part.sculta").read_bytes(), b"edited")
        self.assertEqual((dest / "notes/new file.md").read_bytes(), b"new")
        self.assertFalse((dest / "build").exists())
        self.assertFalse((dest / ".git").exists())

    def test_cad_preflight_only_downloads_on_cache_miss(self):
        for cache_miss in (False, True):
            with self.subTest(cache_miss=cache_miss), patch("workflow.subprocess.run") as call:
                call.side_effect = [subprocess.CompletedProcess([], int(cache_miss)),
                                    subprocess.CompletedProcess([], 0)]
                command = prepare_cad(self.root, self.root)
                self.assertIn("--offline", command)
                self.assertIn("--offline", call.call_args_list[0].args[0])
                self.assertEqual(call.call_count, 2 if cache_miss else 1)
                if cache_miss:
                    self.assertNotIn("--offline", call.call_args_list[1].args[0])
