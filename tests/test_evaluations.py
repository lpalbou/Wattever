import copy
import json
import os
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from wattever import capabilities, datasets, evaluations, server, store


def speed_run(run_id, tag=None):
    run = {"id": run_id, "created_at": "2026-11-28T00:00:00+00:00", "status": "completed", "host": {},
           "classification": {"hardware_class": "machine"}, "gpu": {"name": "GPU"},
           "config": {"provider": "openai", "endpoint_inference_local": False},
           "results": [{"model": "fixture-model", "status": "ok", "decode_tps": 12.0, "target_tokens": 512, "concurrency": 1}]}
    if tag: run["evaluation_set"] = tag
    return run


class FakeSpeedBench:
    """Stands in for runner.BenchRunner: saves one speed result tagged like the real runner."""
    def __init__(self):
        self.configs, self.thread = [], None

    @property
    def running(self):
        return bool(self.thread and self.thread.is_alive())

    def start(self, config, evaluation_set=None):
        self.configs.append(copy.deepcopy(config))
        run_id = "speed-%d" % len(self.configs)
        store.save(speed_run(run_id, evaluation_set))
        self.thread = threading.Thread(target=time.sleep, args=(0.05,))
        self.thread.start()
        return run_id

    def cancel(self):
        pass


def answer(model, prompt, *args, **kwargs):
    rule = next(task["scorer"] for task in capabilities.CORE_TASKS if task["prompt"] == prompt)
    value = json.dumps(rule["expected"]) if rule["kind"] == "json_exact" else str(rule["expected"])
    return {"output_text": value, "finish_reason": "stop", "prompt_tokens": 10, "completion_tokens": 2}


TINY = {"quick": {"title": "Quick", "description": "test",
                  "suites": [("wattever-core-v1", 6, 256, 3, 512, 1), ("wattever-core-v1", 0, 256, 0, 512, 2)]}}


class EvaluationSetTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = temp.name
        for owner, key, value in ((capabilities, "RUNS_DIR", os.path.join(self.root, "capabilities")),
                                  (store, "RUNS_DIR", os.path.join(self.root, "runs")),
                                  (store, "TRASH_DIR", os.path.join(self.root, ".trash")),
                                  (evaluations, "SETS_DIR", os.path.join(self.root, "evaluations")),
                                  (capabilities.endpoints, "ROUTE_REGISTRY_PATH", os.path.join(self.root, "private", "routes.json"))):
            active = patch.object(owner, key, value)
            active.start()
            self.addCleanup(active.stop)
        os.makedirs(os.path.join(self.root, "capabilities"))
        self.cap = capabilities.CapabilityRunner()
        self.speed = FakeSpeedBench()
        self.base = {"provider": "openai", "endpoint_base_url": "http://localhost:9/v1", "endpoint_id": "test-route",
                     "endpoint_label": "Fixture", "model": "fixture-model", "endpoint_inference_local": False}

    def run_set(self, body):
        queue = evaluations.EvaluationQueue(self.speed, lambda: self.cap)
        with patch.object(evaluations, "PROFILES", TINY), patch.object(capabilities.lmstudio, "measure_completion", side_effect=answer):
            set_id = queue.start(body)
            queue.thread.join(timeout=10)
        self.assertFalse(queue.running)
        return set_id, evaluations.load_manifest(set_id)

    def test_profiles_nest_reasoning_subsets_inside_reasoning_off_subsets(self):
        datasets.register_bundled_suites()
        for profile in evaluations.PROFILES:
            off = {s["suite_id"]: s for s in evaluations.plan(profile, "none", False)}
            on = {s["suite_id"]: s for s in evaluations.plan(profile, "low", False)}
            for suite_id, step in on.items():
                ids = sorted(task["id"] for task in capabilities.suite_manifest(suite_id)["tasks"])
                on_ids = set(capabilities.select_item_ids(ids, step["sample_size"], 0))
                off_ids = set(capabilities.select_item_ids(ids, off[suite_id]["sample_size"], 0))
                self.assertLessEqual(on_ids, off_ids, (profile, suite_id))
                self.assertGreater(step["max_tokens"], off[suite_id]["max_tokens"], "reasoning needs a larger budget")
        self.assertEqual(evaluations.plan("quick", "none", True)[0]["kind"], "speed")
        with self.assertRaises(ValueError): evaluations.plan("medium")

    def test_set_runs_speed_then_suites_and_tags_every_result(self):
        set_id, manifest = self.run_set(dict(self.base, profile="quick", label="M5 Ultra · fixture"))
        self.assertEqual(manifest["status"], "completed")
        self.assertEqual([s["kind"] for s in manifest["steps"]], ["speed", "capability", "capability"])
        self.assertNotIn("localhost", json.dumps(manifest))
        self.assertEqual(self.speed.configs[0]["models"], ["fixture-model"])
        self.assertEqual(self.speed.configs[0]["sizes"], evaluations.SPEED_SIZES["quick"])
        self.assertEqual(self.speed.configs[0]["concurrency_levels"], [1, 2])
        self.assertEqual(self.speed.configs[0]["repeats"], 1)
        speed = store.load(manifest["steps"][0]["run_id"])
        self.assertEqual(speed["evaluation_set"]["id"], set_id)
        self.assertEqual(speed["evaluation_set"]["step"], "speed")
        first, second = (self.cap.load(step["run_id"]) for step in manifest["steps"][1:])
        self.assertEqual(first["protocol"]["sample_size_requested"], 6)
        self.assertEqual(first["protocol"]["max_tokens"], 256)
        self.assertEqual(first["protocol"]["sampling"]["temperature"], 0)
        self.assertEqual(second["summary"]["planned"], 24)
        for run in (first, second):
            self.assertEqual(run["evaluation_set"]["id"], set_id)
            capabilities.validate_import(run)
        described = evaluations.list_sets()[0]
        self.assertEqual(described["steps"][1]["result"]["accuracy"], 1)

    def test_several_models_run_one_set_each_in_order(self):
        queue = evaluations.EvaluationQueue(self.speed, lambda: self.cap)
        body = {key: value for key, value in self.base.items() if key != "model"}
        with patch.object(evaluations, "PROFILES", TINY), patch.object(capabilities.lmstudio, "measure_completion", side_effect=answer):
            first = queue.start(dict(body, profile="quick", models=["model-a", "model-b"]))
            queued = queue.status()
            queue.thread.join(timeout=10)
        self.assertEqual(len(queued["set_ids"]), 2)
        self.assertEqual(queued["set_ids"][0], first)
        manifests = [evaluations.load_manifest(set_id) for set_id in queued["set_ids"]]
        self.assertEqual([m["model"] for m in manifests], ["model-a", "model-b"])
        self.assertEqual([m["status"] for m in manifests], ["completed", "completed"])
        self.assertEqual([c["models"] for c in self.speed.configs], [["model-a"], ["model-b"]])
        with self.assertRaises(ValueError): queue.start(dict(body, profile="quick", models=["model-a", "model-a"]))

    def test_speed_only_and_capabilities_only_sets(self):
        _, speed = self.run_set(dict(self.base, profile="quick", include_capabilities=False))
        self.assertEqual([s["kind"] for s in speed["steps"]], ["speed"])
        self.assertIsNone(speed["reasoning_sampling"])
        _, caps = self.run_set(dict(self.base, profile="quick", include_speed=False))
        self.assertEqual({s["kind"] for s in caps["steps"]}, {"capability"})
        with self.assertRaises(ValueError): evaluations.plan("quick", "none", False, False)

    def test_full_speed_queue_uses_two_repeats_and_two_query_concurrency(self):
        queue = evaluations.EvaluationQueue(self.speed, lambda: self.cap)
        set_id = queue.start(dict(self.base, profile="full", include_capabilities=False,
                                  concurrency_levels=[99], repeats=99, max_tokens=999))
        queue.thread.join(timeout=10)
        self.assertFalse(queue.running)
        manifest = evaluations.load_manifest(set_id)
        self.assertEqual(manifest["status"], "completed")
        self.assertEqual(manifest["profile_version"], 2)
        cfg = self.speed.configs[0]
        self.assertEqual(cfg["sizes"], [512, 5000, 10000, 20000, 40000, 80000, 120000])
        self.assertEqual(cfg["concurrency_levels"], [1, 2])
        self.assertEqual(cfg["repeats"], 2)
        self.assertEqual(cfg["max_tokens"], 256)
        self.assertTrue(cfg["warmup"])

    def test_resuming_a_version_one_speed_step_keeps_its_original_workload(self):
        queue = evaluations.EvaluationQueue(self.speed, lambda: self.cap)
        manifest, _ = queue._prepare(dict(self.base, profile="full", include_capabilities=False), "fixture-model")
        manifest["profile_version"] = 1
        manifest["steps"][0].update(concurrency_levels=[1], repeats=1, status="error")
        evaluations.save_manifest(manifest)
        queue.start(dict(self.base, resume_set_id=manifest["id"]))
        queue.thread.join(timeout=10)
        self.assertFalse(queue.running)
        self.assertEqual(self.speed.configs[0]["concurrency_levels"], [1])
        self.assertEqual(self.speed.configs[0]["repeats"], 1)
        self.assertEqual(evaluations.load_manifest(manifest["id"])["profile_version"], 1)

    def test_cancel_marks_queued_sets_cancelled(self):
        queue = evaluations.EvaluationQueue(self.speed, lambda: self.cap)
        body = {key: value for key, value in self.base.items() if key != "model"}
        queue.cancel_event.set()  # Cancelled before the queue thread reaches the second set.
        with patch.object(evaluations, "PROFILES", TINY), patch.object(capabilities.lmstudio, "measure_completion", side_effect=answer), \
                patch.object(queue.cancel_event, "clear"):
            queue.start(dict(body, profile="quick", include_capabilities=False, models=["model-a", "model-b"]))
            ids = queue.status()["set_ids"]
            queue.thread.join(timeout=10)
        self.assertEqual([evaluations.load_manifest(i)["status"] for i in ids], ["cancelled", "cancelled"])
        self.assertTrue(evaluations.interrupted({"status": "queued"}))

    def test_reasoning_set_uses_reasoning_budgets_sampling_and_repeats(self):
        _, manifest = self.run_set(dict(self.base, profile="quick", include_speed=False, endpoint_reasoning_effort="low"))
        self.assertEqual(manifest["reasoning_sampling"], evaluations.REASONING_SAMPLING)
        first, second = (self.cap.load(step["run_id"]) for step in manifest["steps"])
        self.assertEqual(first["protocol"]["sample_size_requested"], 3)
        self.assertEqual(first["protocol"]["max_tokens"], 512)
        self.assertEqual(first["protocol"]["sampling"]["temperature"], 0.6)
        self.assertTrue(first["protocol"]["sampling"]["send_seed"])
        self.assertEqual(second["protocol"]["repeats"], 2)
        self.assertEqual(self.speed.configs, [])

    def test_export_shares_speed_capabilities_or_both_and_imports_elsewhere(self):
        set_id, manifest = self.run_set(dict(self.base, profile="quick"))
        both = evaluations.export(set_id)
        speed_only = evaluations.export(set_id, ["speed"])
        caps_only = evaluations.export(set_id, ["capability"])
        self.assertEqual((len(both["benchmark_runs"]), len(both["capability_runs"])), (1, 2))
        self.assertEqual((len(speed_only["benchmark_runs"]), len(speed_only["capability_runs"])), (1, 0))
        self.assertEqual([s["kind"] for s in caps_only["evaluation_set"]["steps"]], ["capability", "capability"])
        self.assertNotIn("localhost:9", json.dumps(both))
        with self.assertRaises(ValueError): evaluations.export(set_id, ["energy"])
        # A second machine: empty result folders, then import speed first and capabilities later.
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        with patch.object(capabilities, "RUNS_DIR", os.path.join(other.name, "capabilities")), \
             patch.object(store, "RUNS_DIR", os.path.join(other.name, "runs")), \
             patch.object(evaluations, "SETS_DIR", os.path.join(other.name, "evaluations")):
            os.makedirs(os.path.join(other.name, "capabilities"))
            runner = capabilities.CapabilityRunner()
            result = evaluations.import_bundle(speed_only, runner)
            self.assertEqual(result["benchmark_runs"], ["speed-1"])
            result = evaluations.import_bundle(caps_only, runner)
            self.assertEqual(len(result["capability_runs"]), 2)
            merged = evaluations.load_manifest(set_id)
            self.assertEqual([s["kind"] for s in merged["steps"]], ["speed", "capability", "capability"])
            self.assertEqual(evaluations.import_bundle(both, runner)["evaluation_set"], set_id, "re-import is idempotent")

    def test_import_rejects_tampered_or_mismatched_bundles(self):
        set_id, _ = self.run_set(dict(self.base, profile="quick"))
        bundle = evaluations.export(set_id)
        tampered = copy.deepcopy(bundle)
        tampered["capability_runs"][0]["results"][0]["response"] = "wrong"
        with self.assertRaises(ValueError): evaluations.import_bundle(tampered, self.cap)
        missing = copy.deepcopy(bundle)
        missing["benchmark_runs"] = []
        with self.assertRaises(ValueError): evaluations.import_bundle(missing, self.cap)
        untagged = copy.deepcopy(bundle)
        untagged["benchmark_runs"][0].pop("evaluation_set")
        with self.assertRaises(ValueError): evaluations.import_bundle(untagged, self.cap)
        leaky = copy.deepcopy(bundle)
        leaky["evaluation_set"]["label"] = "see http://192.168.1.20:8000/v1"
        with self.assertRaises(ValueError): evaluations.import_bundle(leaky, self.cap)

    def test_group_links_results_that_were_run_separately(self):
        store.save(speed_run("speed-old"))
        with patch.object(capabilities.lmstudio, "measure_completion", side_effect=answer):
            run_id = self.cap.start(dict(self.base, suite_id="wattever-core-v1", sample_size=4))
            self.cap.thread.join(timeout=5)
        with patch.object(store, "backup") as backup:
            described = evaluations.group({"label": "Earlier runs", "benchmark_run_ids": ["speed-old"], "capability_run_ids": [run_id]})
        backup.assert_called_once_with("speed-old")
        self.assertEqual(described["profile"], "custom")
        self.assertEqual(store.load("speed-old")["evaluation_set"]["id"], described["id"])
        self.assertEqual(self.cap.load(run_id)["evaluation_set"]["step"], "wattever-core-v1")
        capabilities.validate_import(self.cap.load(run_id))
        with patch.object(store, "backup"), self.assertRaises(ValueError):
            evaluations.group({"benchmark_run_ids": ["speed-old"]})  # Already in another set.
        with self.assertRaises(ValueError): evaluations.group({"capability_run_ids": ["missing"]})

    def test_split_bundle_gives_contribution_files_that_validate(self):
        import subprocess, sys
        set_id, _ = self.run_set(dict(self.base, profile="quick"))
        bundle_path = os.path.join(self.root, "bundle.json")
        with open(bundle_path, "w", encoding="utf-8") as fh: json.dump(evaluations.export(set_id, ["capability"]), fh)
        target = os.path.join(self.root, "contribution", "results")
        tool = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools", "split_evaluation_bundle.py")
        subprocess.run([sys.executable, tool, bundle_path, target], check=True, capture_output=True)
        with open(os.path.join(target, "evaluations", set_id + ".json"), encoding="utf-8") as fh: manifest = json.load(fh)
        self.assertEqual(evaluations.validate_manifest_files(manifest, target), [])
        os.remove(os.path.join(target, "capabilities", manifest["steps"][0]["run_id"] + ".json"))
        self.assertEqual(len(evaluations.validate_manifest_files(manifest, target)), 1)

    def test_tags_reject_unknown_fields_and_private_text(self):
        good = {"id": "set-20261128-120000-0123abcd", "profile": "quick", "profile_version": 1, "step": "ifeval-v2"}
        self.assertEqual(evaluations.validate_tag(good), good)
        for bad in (dict(good, id="../x"), dict(good, profile="huge"), dict(good, step="a b"), dict(good, extra=1),
                    dict(good, label="x" * 161)):
            with self.assertRaises(ValueError): evaluations.validate_tag(bad)

    def test_resume_runs_only_unfinished_steps(self):
        set_id, manifest = self.run_set(dict(self.base, profile="quick"))
        manifest["steps"][2]["status"] = "error"
        manifest["status"] = "running"
        evaluations.save_manifest(manifest)
        before = len(self.speed.configs)
        _, resumed = self.run_set(dict(self.base, resume_set_id=set_id))
        self.assertEqual(len(self.speed.configs), before, "completed speed step is not repeated")
        self.assertEqual(resumed["status"], "completed")
        self.assertEqual(resumed["steps"][1]["run_id"], manifest["steps"][1]["run_id"])
        self.assertNotEqual(resumed["steps"][2]["run_id"], manifest["steps"][2]["run_id"])


class EvaluationApiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        for owner, key, value in ((evaluations, "SETS_DIR", temp.name), (server, "EVAL_QUEUE", None),
                                  (server, "_other_helper_running", lambda port: False)):
            active = patch.object(owner, key, value)
            active.start()
            self.addCleanup(active.stop)
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.base = "http://127.0.0.1:%d" % self.httpd.server_port

    def test_profiles_are_discoverable_and_a_running_set_blocks_other_work(self):
        with urllib.request.urlopen(self.base + "/api/evaluations", timeout=120) as response:  # The first call registers the bundled suites.
            payload = json.load(response)
        self.assertEqual(set(payload["profiles"]), {"quick", "full"})
        for name, repeats in (("quick", 1), ("full", 2)):
            speed = payload["profiles"][name]["speed"]
            self.assertEqual(speed["concurrency_levels"], [1, 2])
            self.assertEqual(speed["repeats"], repeats)
            self.assertEqual(speed["sizes"], payload["profiles"][name]["speed_sizes"])
        quick = payload["profiles"]["quick"]["plans"]["none"]
        self.assertEqual([step["suite_id"] for step in quick][:2], ["ifeval-v2", "mmlu-pro-direct-balanced1400-v2"])
        self.assertFalse(payload["status"]["running"])
        busy = type("Busy", (), {"running": True})()
        with patch.object(server, "EVAL_QUEUE", busy):
            self.assertTrue(server._any_running())
            request = urllib.request.Request(self.base + "/api/capabilities/start", data=b"{}", headers={"Content-Type": "application/json"})
            with self.assertRaises(urllib.error.HTTPError) as error:
                urllib.request.urlopen(request, timeout=60)
            self.assertEqual(error.exception.code, 409)


if __name__ == "__main__":
    unittest.main()
