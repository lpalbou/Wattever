"""Build corpora/capabilities/bfcl-v4-subset600.jsonl from a BFCL v4 checkout (preparation only).

    python3 tools/build_bfcl_subset.py /path/to/gorilla/berkeley-function-call-leaderboard/bfcl_eval/data

Selects a fixed number of entries per category by SHA-256 rank of (seed, id), independent of answers or any
model result, and stores the upstream question, function docs and ground truth unchanged.
"""
import hashlib
import json
import os
import sys

COMMIT = "6ea57973c7a6097fd7c5915698c54c17c5b1b6c8"
SEED = 20261123
COUNTS = {"simple_python": 100, "multiple": 100, "parallel": 100, "parallel_multiple": 100,
          "live_simple": 50, "live_multiple": 50, "irrelevance": 50, "live_irrelevance": 50}


def rows(path):
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def main(data_dir):
    out, provenance = [], {}
    for category, count in COUNTS.items():
        name = "BFCL_v4_%s.json" % category
        entries = rows(os.path.join(data_dir, name))
        provenance[name] = hashlib.sha256(open(os.path.join(data_dir, name), "rb").read()).hexdigest()
        answers = {}
        answer_path = os.path.join(data_dir, "possible_answer", name)
        if os.path.exists(answer_path):
            answers = {row["id"]: row["ground_truth"] for row in rows(answer_path)}
            provenance["possible_answer/" + name] = hashlib.sha256(open(answer_path, "rb").read()).hexdigest()
        ranked = sorted(entries, key=lambda e: hashlib.sha256(("%d:%s" % (SEED, e["id"])).encode()).hexdigest())
        for entry in sorted(ranked[:count], key=lambda e: e["id"]):
            if len(entry["question"]) != 1:
                raise SystemExit("multi-turn entry in a single-turn category: " + entry["id"])
            out.append({"id": entry["id"], "category": category, "question": entry["question"][0],
                        "function": entry["function"], "ground_truth": answers.get(entry["id"])})
    target = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "corpora", "capabilities", "bfcl-v4-subset600.jsonl")
    with open(target, "w", encoding="utf-8") as fh:
        for row in out:
            fh.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"commit": COMMIT, "seed": SEED, "counts": COUNTS, "items": len(out), "upstream_sha256": provenance,
                      "sha256": hashlib.sha256(open(target, "rb").read()).hexdigest()}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
