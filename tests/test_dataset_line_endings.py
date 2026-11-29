"""Windows checkouts must retain the pinned dataset and generated prompt identities."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from wattever import datasets
from wattever.identity import canonical_digest


class DatasetLineEndingTests(unittest.TestCase):
    def test_jsonl_accepts_lf_and_crlf_but_rejects_changed_content(self):
        expected = [{"question": "alpha\u2028beta", "answer": "line one\nline two"}, {"answer": 42}]
        raw = ("\n".join(json.dumps(row, ensure_ascii=False) for row in expected) + "\n").encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        with tempfile.TemporaryDirectory() as folder, patch.object(datasets, "DATA", Path(folder)):
            path = Path(folder, "sample.jsonl")
            for newline in (b"\n", b"\r\n"):
                with self.subTest(newline=newline):
                    path.write_bytes(raw.replace(b"\n", newline))
                    self.assertEqual(datasets._rows(path.name, digest, 2), expected)
                    path.write_bytes(path.read_bytes().replace(b"42", b"43"))
                    with self.assertRaisesRegex(ValueError, "checksum"):
                        datasets._rows(path.name, digest, 2)

    def test_long_context_prompts_are_identical_with_lf_and_crlf(self):
        filename = "agentic-ai-oct2026.full.md"
        raw = (datasets.DATA.parent / filename).read_bytes().replace(b"\r\n", b"\n")
        self.assertEqual(hashlib.sha256(raw).hexdigest(), datasets.FILLER_SHA256)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, filename)
            with patch.object(datasets, "DATA", Path(folder, "capabilities")):
                digests = []
                for newline in (b"\n", b"\r\n"):
                    path.write_bytes(raw.replace(b"\n", newline))
                    tasks = datasets._longctx_tasks()
                    self.assertEqual(len(tasks), 60)
                    self.assertTrue(all("\r" not in task["prompt"] for task in tasks))
                    digests.append(canonical_digest(tasks))
                self.assertEqual(*digests)
                path.write_bytes(path.read_bytes() + b"Changed filler content.")
                with self.assertRaisesRegex(ValueError, "checksum"):
                    datasets._longctx_tasks()


if __name__ == "__main__":
    unittest.main()
