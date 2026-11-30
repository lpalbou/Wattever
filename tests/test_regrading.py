"""Reference extraction and offline audit contracts."""

import copy
from contextlib import redirect_stdout
from io import StringIO
import json
import re
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from tools.regrade_capabilities import write_new_json
from tools.repair_legacy_capabilities import main as repair_legacy
from wattever import capabilities as cap, identity, reference_grading, regrading


class ReferenceExtractionTests(unittest.TestCase):
    def test_public_tool_evidence_requires_an_exact_fixture_literal(self):
        task = {"prompt": "Use https://fixture.example/lookup", "scorer": {"expected": []}}
        fixture = [{"name": "lookup", "arguments": '{"url":"https://fixture.example/lookup"}'}]
        self.assertTrue(cap._fixture_tool_calls(task, fixture))
        supplied = [{"name": "lookup", "arguments": '{"url":"https://fixture.example/lookup?q=private"}'}]
        self.assertFalse(cap._fixture_tool_calls(task, supplied))
        supplied[0]["arguments"] = '{"header":"Authorization: Basic YTpi"}'
        self.assertFalse(cap._fixture_tool_calls(task, supplied))

    def test_longbench_matches_the_pinned_extractor(self):
        responses = (
            "The correct answer is B",
            "**The correct answer is (B)**",
            "The correct answer is B. The correct answer is (C)",
            "The correct answer is (D). The correct answer is (A)",
            "The correct answer is Banana",
            "the correct answer is B",
            "The correct answer is ( E )",
            "The correct answer is (D",
            "Analysis\nThe correct answer is D — explanation",
            "B",
        )
        for response in responses:
            with self.subTest(response=response):
                clean = response.replace("*", "")
                match = re.search(r"The correct answer is \(([A-D])\)", clean) or re.search(
                    r"The correct answer is ([A-D])", clean)
                self.assertEqual(reference_grading.longbench_answer(response), match[1] if match else None)

    def test_mmlu_apix_prioritizes_the_declared_rule_then_the_last_match(self):
        self.assertEqual(reference_grading.mmlu_pro_answer("Answer: D. The answer is (C). The answer is (B)."), "B")
        self.assertEqual(reference_grading.mmlu_pro_answer("Answer: D. I think so."), "D")
        self.assertEqual(reference_grading.mmlu_pro_answer("I choose E."), "E")
        self.assertIsNone(reference_grading.mmlu_pro_answer("unrecognized response"))


class RegradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        regrading._register_suites()

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for owner, key, value in ((cap, "RUNS_DIR", str(self.folder / "runs")),
                                  (cap.endpoints, "ROUTE_REGISTRY_PATH", str(self.folder / "routes.json"))):
            mocked = patch.object(owner, key, value)
            mocked.start()
            self.addCleanup(mocked.stop)

    def capture(self, suite_id, make_response, repeats=1):
        suite = cap.suite_manifest(suite_id)
        selected, = cap.select_item_ids([task["id"] for task in suite["tasks"]], 1, 0)
        expected = next(task for task in suite["tasks"] if task["id"] == selected)["scorer"]["expected"]
        config = dict(provider="openai", model="fixture", endpoint_base_url="http://127.0.0.1:9/v1",
                      endpoint_id="audit-fixture", endpoint_label="Audit fixture", suite_id=suite_id,
                      sample_size=1, repeats=repeats)
        replies = iter(make_response(expected))
        runner = cap.CapabilityRunner()
        with patch.object(cap.lmstudio, "measure_completion", side_effect=lambda *args, **kwargs: next(replies)):
            runner.start(config)
            runner.thread.join(timeout=20)
        self.assertEqual(runner.run["status"], "completed")
        return runner.run, expected

    def test_longbench_uses_local_text_and_preserves_completion_and_identity(self):
        def replies(expected):
            other = next(letter for letter in "ABCD" if letter != expected)
            text = f"The correct answer is ({expected}). Answer: {other}. Private-looking path: C:\\private\\x.txt"
            return [{"output_text": text, "finish_reason": "stop"},
                    {"output_text": f"The correct answer is ({expected})", "finish_reason": "length"}]

        source, _ = self.capture(regrading.LONGBENCH, replies, repeats=2)
        original = copy.deepcopy(source)
        self.assertTrue(cap.validate_import(source)["results"][0]["audit_response_redacted"])
        audit = regrading.Regrade(source)
        report = audit.compare()
        self.assertEqual(report["wrong_to_right"], 1)
        self.assertEqual(report["outcomes"], {"parsed": 1, "truncated": 1})
        self.assertNotIn("private", json.dumps(report))
        derived = audit.longbench_run()
        self.assertEqual(derived["suite"]["tasks"], source["suite"]["tasks"])
        self.assertEqual(derived, audit.longbench_run())
        self.assertNotEqual(derived["evaluation_key"], source["evaluation_key"])
        self.assertEqual(derived["regrade"]["source_digest"], identity.canonical_digest(original))
        self.assertEqual(derived["summary"]["correct"], 1)
        self.assertEqual(derived["results"][0]["response"], source["results"][0]["response"])
        self.assertFalse(derived["results"][1]["scoring"]["correct"])
        self.assertEqual(source, original)
        dest = self.folder / (derived["id"] + ".json")
        write_new_json(dest, derived)
        with self.assertRaises(FileExistsError):
            write_new_json(dest, {})
        self.assertEqual(json.loads(dest.read_text(encoding="utf-8")), derived)

    def test_aime_review_binds_blind_integer_decisions_to_the_source(self):
        source, expected = self.capture(regrading.AIME, lambda gold: [
            {"output_text": f"The final value is {gold}.", "finish_reason": "stop"},
            {"output_text": f"Answer: {gold}.", "finish_reason": "length"}], repeats=2)
        audit = regrading.Regrade(source)
        packet = audit.blind_packet()
        row, = packet["rows"]
        self.assertEqual(set(row), {"response_id", "response"})
        self.assertEqual(audit.compare()["outcomes"], {"awaiting_review": 1, "truncated": 1})
        review = dict(format=packet["format"], source_digest=packet["source_digest"],
                      answers=[{"response_id": row["response_id"], "answer": int(expected)}])
        report = audit.compare(review)
        self.assertEqual(report["candidate_correct_on_pairs"], 1)
        self.assertEqual(report["paired"], 2)
        repaired = audit.aime_run(review)
        self.assertEqual(repaired["summary"]["correct"], 1)
        self.assertNotEqual(repaired["evaluation_key"], source["evaluation_key"])
        self.assertEqual(repaired["results"][0]["response"], source["results"][0]["response"])
        self.assertEqual(repaired["results"][0]["reviewed_answer"], int(expected))
        self.assertNotIn("reviewed_answer", repaired["results"][1])
        cap.validate_import(cap.export_run(repaired))
        changed = copy.deepcopy(repaired)
        changed["results"][0]["response"] += " altered"
        with self.assertRaisesRegex(ValueError, "match the saved response"):
            cap.validate_import(changed)
        with self.assertRaisesRegex(ValueError, "every normally finished answer"):
            audit.aime_run(dict(review, answers=[]))
        for value in (True, "123", -1, 1000):
            invalid = copy.deepcopy(review)
            invalid["answers"][0]["answer"] = value
            with self.assertRaisesRegex(ValueError, "integer"):
                audit.compare(invalid)
        with self.assertRaisesRegex(ValueError, "exact source"):
            audit.compare(dict(review, source_digest="other"))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit.compare(dict(review, answers=review["answers"] * 2))
        review["answers"][0]["answer"] = None
        self.assertEqual(audit.compare(review)["outcomes"], {"reviewed_no_answer": 1, "truncated": 1})

    def test_running_captures_and_manipulated_suite_ids_are_rejected(self):
        source, _ = self.capture(regrading.AIME, lambda gold: [{"output_text": gold, "finish_reason": "stop"}])
        with self.assertRaisesRegex(ValueError, "running checkpoint"):
            regrading.Regrade(dict(source, status="running"))
        source["suite"]["tasks"][0]["prompt"] += " edited"
        digest = identity.canonical_digest({key: val for key, val in source["suite"].items() if key != "digest"})
        source["suite"]["digest"] = source["suite_digest"] = digest
        with self.assertRaisesRegex(ValueError, "already pinned"):
            regrading.Regrade(source)

    def test_one_time_repair_preserves_sources_and_is_repeatable(self):
        longbench, _ = self.capture(regrading.LONGBENCH, lambda gold: [
            {"output_text": f"The correct answer is {gold} — explanation", "finish_reason": "stop"}])
        aime, expected = self.capture(regrading.AIME, lambda gold: [
            {"output_text": f"The final value is {gold}.", "finish_reason": "stop"}])
        results = self.folder / "historical"
        sources = results / "capabilities"
        sources.mkdir(parents=True)
        audit = self.folder / "audit"
        for run in (longbench, aime):
            write_new_json(sources / (run["id"] + ".json"), run)
        running = {"suite_id": regrading.LONGBENCH, "id": "cap-running", "status": "running"}
        write_new_json(sources / "cap-running.json", running)
        originals = {p: p.read_bytes() for p in sources.glob("*.json")}

        def invoke(*options):
            output = StringIO()
            with redirect_stdout(output):
                status = repair_legacy(["--results-dir", str(results), "--audit-dir", str(audit), *options])
            report = json.loads(output.getvalue())
            return status, {row.get("source_id", row.get("file")): row for row in report["entries"]}

        status, preview = invoke()
        self.assertEqual(status, 0)
        self.assertEqual(preview[longbench["id"]]["action"], "would_install")
        self.assertEqual(preview[running["id"]]["action"], "skipped")
        self.assertFalse(audit.exists())
        self.assertEqual(set(sources.iterdir()), set(originals))

        status, applied = invoke("--apply")
        self.assertEqual(status, 0)
        self.assertEqual(applied[longbench["id"]]["action"], "installed")
        target = sources / applied[longbench["id"]]["result"]
        installed = json.loads(target.read_text(encoding="utf-8"))
        cap.validate_import(installed)
        self.assertEqual(installed["summary"]["correct"], 1)
        self.assertEqual(applied[aime["id"]]["action"], "aime_needs_review")
        packet = json.loads((audit / applied[aime["id"]]["blind_packet"]).read_text(encoding="utf-8"))
        response_id = packet["rows"][0]["response_id"]
        write_new_json(audit / applied[aime["id"]]["review_file"], {
            "format": packet["format"], "source_digest": packet["source_digest"],
            "answers": [{"response_id": response_id, "answer": int(expected)}],
        })

        status, repeated = invoke("--apply")
        self.assertEqual(status, 0)
        self.assertEqual(repeated[longbench["id"]]["action"], "already_present")
        self.assertEqual(repeated[aime["id"]]["action"], "aime_audited")
        self.assertEqual(repeated[aime["id"]]["result_action"], "installed")
        self.assertEqual(repeated[aime["id"]]["candidate_correct_on_pairs"], 1)
        status, again = invoke("--apply")  # The repaired copies now exist; they are outputs, not sources.
        self.assertEqual(status, 0)
        self.assertEqual(set(again), {longbench["id"], aime["id"], running["id"]})
        self.assertEqual(again[aime["id"]]["result_action"], "already_present")
        self.assertEqual({p: p.read_bytes() for p in originals}, originals)
        self.assertEqual(len(list(sources.glob("regrade-*.json"))), 2)

        target.write_text("{}", encoding="utf-8")
        status, conflict = invoke("--apply")
        self.assertEqual(status, 1)
        self.assertEqual(conflict[longbench["id"] + ".json"]["action"], "rejected")
        self.assertEqual(target.read_text(encoding="utf-8"), "{}")
