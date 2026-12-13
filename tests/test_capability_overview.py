import json
import os
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from types import SimpleNamespace
from unittest.mock import patch

from wattever import capabilities, capability_overview as overview, evaluations, server, store

SUITE_IDS = {"ifeval": "ifeval-v2", "mmlu_pro": "mmlu-pro-direct-balanced1400-v2", "longbench": "longbench-v2-le64k-v3",
             "aime": "aime-2025-2026-v2", "bfcl": "bfcl-v4-ast600-v2", "supergpqa": "supergpqa-hard600-v2"}


def cap_run(run_id, suite_id, outcomes, set_id, status="completed", engine="oMLX", gpus=("Apple M5 Ultra",), elapsed=10.0,
            local=True, review=None, created="2026-12-01T00:00:00+00:00", finished="2026-12-01T00:01:00+00:00", model="fixture-model"):
    """outcomes: {item_id: True/False/None(error)}; items missing from the dict are selected but unanswered."""
    selected = sorted(outcomes)
    results = []
    for item, value in outcomes.items():
        if value == "missing":
            continue
        row = {"item_id": item, "category": "c", "repeat": 0, "status": "ok" if value is not None else "error",
               "elapsed_s": elapsed, "usage": {"completion_tokens": 100}, "finish_reason": "stop"}
        if value is not None:
            row["scoring"] = {"scored": True, "correct": value, "truncated": False}
        results.append(row)
    selected_all = sorted(outcomes)
    summary = capabilities.aggregate(results, selected_all, 1)
    return {"benchmark_kind": "capability", "id": run_id, "created_at": created, "finished_at": finished, "status": status,
            "suite_id": suite_id, "label": run_id,
            "config": {"endpoint_inference_local": local},
            "model_configuration": {"model": {"value": model}, "engine": {"value": engine}, "quantization": {"value": "Q4"},
                                    "reasoning": {"requested": "none"}},
            "protocol": {"selected_item_ids": selected, "max_tokens": 16384, "sampling": {"temperature": 0, "top_p": None, "seed": 0},
                         "suite_digest": "digest-" + suite_id, "scoring_version": "v2", **({"answer_review": review} if review else {})},
            "inference_hardware": {"gpus": [{"name": name} for name in gpus]},
            "evaluation_set": {"id": set_id}, "results": results, "summary": summary}


class OverviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.results = os.path.join(temp.name, "results")
        for folder in ("capabilities", "evaluations", "runs"):
            os.makedirs(os.path.join(self.results, folder))
        for owner, key, value in ((capabilities, "RUNS_DIR", os.path.join(self.results, "capabilities")),
                                  (evaluations, "SETS_DIR", os.path.join(self.results, "evaluations")),
                                  (store, "RUNS_DIR", os.path.join(self.results, "runs"))):
            active = patch.object(owner, key, value)
            active.start()
            self.addCleanup(active.stop)
        overview._MEMORY.clear()
        self.addCleanup(overview._MEMORY.clear)

    def write_run(self, run):
        with open(os.path.join(self.results, "capabilities", run["id"] + ".json"), "w") as fh:
            json.dump(run, fh)

    def write_card(self, set_id, runs, label, model="fixture-model", reasoning="none"):
        for run in runs:
            self.write_run(run)
        manifest = {"benchmark_kind": "evaluation_set", "schema_version": 1, "id": set_id, "created_at": "2026-12-01T00:00:00+00:00",
                    "status": "completed", "label": label, "model": model, "reasoning_effort": reasoning, "profile": "custom",
                    "profile_version": 5, "steps": [{"kind": "capability", "step": run["suite_id"], "run_id": run["id"]} for run in runs]}
        with open(os.path.join(self.results, "evaluations", set_id + ".json"), "w") as fh:
            json.dump(manifest, fh)

    def write_speed(self, run_id, model, engine, gpus, rows, created="2026-12-01T00:00:00+00:00"):
        run = {"id": run_id, "created_at": created, "label": run_id, "status": "completed", "gpu": {}, "host": {}, "config": {},
               "classification": {"gpu_names": list(gpus)},
               "results": [{"model": model, "status": "ok", "concurrency": 1, "model_configuration": {"engine": {"value": engine}}, **row}
                           for row in rows]}
        with open(os.path.join(self.results, "runs", run_id + ".json"), "w") as fh:
            json.dump(run, fh)

    def six(self, set_id, prefix, correct_items, n=4, **kwargs):
        ids = ["q%d" % index for index in range(n)]
        return [cap_run("%s-%s" % (prefix, key), suite, {item: item in correct_items for item in ids}, set_id, **kwargs)
                for key, suite in SUITE_IDS.items()]

    def test_index_rereads_only_changed_files_and_persists(self):
        run = cap_run("cap-a", "ifeval-v2", {"q1": True, "q2": False, "q3": None}, "set-x")
        self.write_run(run)
        entries = overview.capability_entries()
        self.assertEqual(entries["cap-a"]["items"]["codes"], "10x")
        self.assertEqual(entries["cap-a"]["timing"]["duration_s"], 30.0)
        self.assertTrue(os.path.isfile(os.path.join(self.results, ".index", "capabilities.json")))
        with patch.object(overview, "_load_capability", side_effect=AssertionError("unchanged file re-read")):
            overview.capability_entries()
            overview._MEMORY.clear()  # A restart reads the index from disk, still without parsing results.
            self.assertIn("cap-a", overview.capability_entries())
        run["results"][1]["scoring"]["correct"] = True
        run["results"].append({"item_id": "q4", "repeat": 0, "status": "ok", "elapsed_s": 5})
        self.write_run(run)
        self.assertEqual(overview.capability_entries()["cap-a"]["items"]["codes"][:2], "11")
        os.remove(os.path.join(self.results, "capabilities", "cap-a.json"))
        self.assertEqual(overview.capability_entries(), {})

    def test_duration_sums_request_times_and_flags_wall_clock_gaps(self):
        resumed = cap_run("cap-r", "aime-2025-2026-v2", {"q%d" % i: True for i in range(10)}, "set-x", elapsed=30.0,
                          created="2026-12-01T00:00:00+00:00", finished="2026-12-01T00:01:00+00:00")
        resumed["resumed_from"] = {"run_id": "cap-old", "retained_answers": 8}
        self.write_run(resumed)
        timing = overview.capability_entries()["cap-r"]["timing"]
        self.assertEqual(timing["duration_s"], 300.0)  # Retained answers keep their own timings.
        self.assertEqual(timing["wall_s"], 60.0)
        self.assertTrue(timing["wall_differs"])

    def test_list_runs_and_sets_use_the_index(self):
        runs = self.six("set-20261201-000000-aaaaaaaa", "a", {"q0"})
        running = dict(runs[0], status="running")
        self.write_card("set-20261201-000000-aaaaaaaa", [running] + runs[1:], "M5 · oMLX · fixture")
        listed = capabilities.CapabilityRunner().list_runs()
        self.assertEqual(len(listed), 6)
        self.assertEqual({row["id"]: row["status"] for row in listed}["a-ifeval"], "interrupted")
        full = {row["id"]: row for row in capabilities.CapabilityRunner().list_runs(full=True)}
        self.assertEqual({row["id"]: row["summary"] for row in listed}, {key: value["summary"] for key, value in full.items()})
        sets = evaluations.list_sets()
        self.assertEqual(sets[0]["steps"][1]["result"]["accuracy"], 0.25)

    def test_overview_cards_means_codes_and_flags(self):
        self.write_card("set-20261201-000000-aaaaaaaa", self.six("set-20261201-000000-aaaaaaaa", "a", {"q0", "q1"}, n=4),
                        "M5 Ultra 96GB · oMLX · fixture")
        partial = self.six("set-20261201-000000-bbbbbbbb", "b", {"q0"}, n=2)[:4]
        partial[0]["status"] = "cancelled"
        self.write_card("set-20261201-000000-bbbbbbbb", partial, "M5 Ultra 96GB · oMLX · fixture", reasoning="high")
        legacy = cap_run("c-lb2", "longbench-v2-le64k-v2", {"q0": True}, "set-20261201-000000-cccccccc")
        aime = cap_run("c-aime", "aime-2025-2026-v2", {"q0": True}, "set-20261201-000000-cccccccc", review="wattever-aime-answer-review-v1")
        newer = cap_run("c-lb3", "longbench-v2-le64k-v3", {"q0": False}, "set-20261201-000000-cccccccc")
        self.write_card("set-20261201-000000-cccccccc", [legacy, newer, aime], "M5 Ultra 96GB · oMLX · fixture")
        data = overview.overview()
        cards = {card["id"]: card for card in data["cards"]}
        full = cards["set-20261201-000000-aaaaaaaa"]
        self.assertTrue(full["complete"])
        self.assertAlmostEqual(full["mean"], 0.5)
        self.assertAlmostEqual(full["mean_se"], ((6 * 0.25 / 4) ** 0.5) / 6)
        self.assertEqual(full["eval_time_s"], 240.0)
        self.assertEqual(full["machine"], "M5 Ultra 96GB")
        self.assertEqual(data["items"]["ifeval"], ["q0", "q1", "q2", "q3"])
        self.assertEqual(full["suites"]["ifeval"]["codes"], "1100")
        part = cards["set-20261201-000000-bbbbbbbb"]
        self.assertFalse(part["complete"])
        self.assertEqual(part["suite_count"], 3)  # The cancelled suite does not count.
        self.assertIsNone(part["mean"])
        self.assertEqual(part["suites"]["ifeval"]["codes"], "10  ")  # Aligned to the suite's union of items.
        self.assertEqual(data["cards"][-1]["complete"], False)
        mixed = cards["set-20261201-000000-cccccccc"]
        self.assertEqual(mixed["suites"]["longbench"]["suite_id"], "longbench-v2-le64k-v3")
        self.assertTrue(mixed["suites"]["aime"]["provisional"])
        restricted = overview.restrict(data, ["c-lb2", "c-aime"])
        only = restricted["cards"][0]
        self.assertEqual(len(restricted["cards"]), 1)
        self.assertEqual(only["suites"]["aime"]["run_id"], "c-aime")
        self.assertNotIn("longbench", only["suites"])  # The v3 result is not published here.

    def test_speed_join_levels(self):
        sizes = [{"target_tokens": 5000, "prefill_tps": 1000.0, "decode_tps": 50.0, "ttft_s": 5.0},
                 {"target_tokens": 5000, "prefill_tps": 1200.0, "decode_tps": 54.0, "ttft_s": 4.0},
                 {"target_tokens": 80000, "prefill_tps": 600.0, "decode_tps": 30.0, "ttft_s": 130.0},
                 {"target_tokens": 80000, "prefill_tps": 9999.0, "decode_tps": 99.0, "ttft_s": 1.0, "mtp": True}]
        self.write_speed("speed-ultra", "fixture-model", "oMLX", ["Apple M5 Ultra"], sizes)
        self.write_speed("speed-max", "fixture-model", "oMLX", ["Apple M5 Max"], [{"target_tokens": 5000, "decode_tps": 1.0}],
                         created="2026-12-09T00:00:00+00:00")
        self.write_speed("speed-unknown", "other-model", "unknown", ["Apple M5 Ultra"], [{"target_tokens": 5000, "decode_tps": 7.0}])
        self.write_speed("speed-cloud", "cloud-model", "OpenAI API (relay)", ["Apple M5 Ultra"], [{"target_tokens": 5000, "decode_tps": 60.0}])
        self.write_card("set-20261201-000000-aaaaaaaa", self.six("set-20261201-000000-aaaaaaaa", "a", {"q0"}), "M5 Ultra 96GB · oMLX · fixture")
        self.write_card("set-20261201-000000-bbbbbbbb", self.six("set-20261201-000000-bbbbbbbb", "b", {"q0"}, model="other-model"),
                        "M5 Ultra 96GB · oMLX · other", model="other-model")
        self.write_card("set-20261201-000000-cccccccc", self.six("set-20261201-000000-cccccccc", "c", {"q0"}, gpus=(), local=False,
                                                                 model="cloud-model", engine="OpenAI API (subscription)"),
                        "Cloud API · OpenAI API · cloud-model", model="cloud-model")
        self.write_card("set-20261201-000000-dddddddd", self.six("set-20261201-000000-dddddddd", "d", {"q0"}, gpus=("NVIDIA GeForce RTX 5070 Ti",)),
                        "2× RTX 5070 Ti · oMLX · fixture")
        cards = {card["id"]: card for card in overview.overview()["cards"]}
        exact = cards["set-20261201-000000-aaaaaaaa"]["speed"]
        self.assertEqual((exact["match"], exact["source_run_id"]), ("exact", "speed-ultra"))  # Never the M5 Max run.
        self.assertEqual((exact["prefill_5k"], exact["decode_5k"], exact["ttft_5k"]), (1100.0, 52.0, 4.5))  # Medians.
        self.assertEqual((exact["decode_80k"], exact["mtp"]), (30.0, False))  # MTP-off rows are preferred.
        self.assertEqual(cards["set-20261201-000000-bbbbbbbb"]["speed"]["match"], "model_only")
        cloud = cards["set-20261201-000000-cccccccc"]
        self.assertTrue(cloud["cloud"])
        self.assertEqual((cloud["speed"]["match"], cloud["speed"]["cloud"], cloud["speed"]["decode_5k"]), ("exact", True, 60.0))
        self.assertEqual(cards["set-20261201-000000-dddddddd"]["speed"]["match"], "none")

    def test_http_route(self):
        self.write_card("set-20261201-000000-aaaaaaaa", self.six("set-20261201-000000-aaaaaaaa", "a", {"q0"}), "M5 · oMLX · fixture")
        for owner, key, value in ((server, "_other_helper_running", lambda port: False),
                                  (server, "CAP_BENCH", capabilities.CapabilityRunner()),
                                  (server, "BENCH", SimpleNamespace(running=False))):
            active = patch.object(owner, key, value)
            active.start()
            self.addCleanup(active.stop)
        httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        with urllib.request.urlopen("http://127.0.0.1:%d/api/capabilities/overview" % httpd.server_port, timeout=5) as response:
            data = json.load(response)
        self.assertEqual([card["id"] for card in data["cards"]], ["set-20261201-000000-aaaaaaaa"])
        self.assertEqual([suite["key"] for suite in data["suites"]], ["ifeval", "mmlu_pro", "longbench", "aime", "bfcl", "supergpqa"])


if __name__ == "__main__":
    unittest.main()
