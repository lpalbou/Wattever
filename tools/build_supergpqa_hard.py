"""Build corpora/capabilities/supergpqa-hard600.jsonl from SuperGPQA-all.jsonl (preparation only).

    python3 tools/build_supergpqa_hard.py /path/to/SuperGPQA-all.jsonl

Takes the 600 "hard" items with the lowest SHA-256 rank of (seed, uuid): a population-proportional
sample of the 7,050 hard items, independent of answers or model results.
"""
import hashlib
import json
import os
import sys

REVISION = "4430d4458112c7d4497fdcf94d7cc223313d6acf"
SEED = 20261123
COUNT = 600
FIELDS = ("uuid", "question", "options", "answer_letter", "discipline", "field", "subfield", "is_calculation")


def main(path):
    raw = open(path, "rb").read()
    rows = [json.loads(line) for line in raw.decode("utf-8").split("\n") if line.strip()]
    hard = [row for row in rows if row["difficulty"] == "hard"]
    ranked = sorted(hard, key=lambda r: hashlib.sha256(("%d:%s" % (SEED, r["uuid"])).encode()).hexdigest())[:COUNT]
    target = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "corpora", "capabilities", "supergpqa-hard600.jsonl")
    with open(target, "w", encoding="utf-8") as fh:
        for row in sorted(ranked, key=lambda r: r["uuid"]):
            fh.write(json.dumps({key: row[key] for key in FIELDS}, ensure_ascii=False, sort_keys=True) + "\n")
    print(json.dumps({"revision": REVISION, "upstream_sha256": hashlib.sha256(raw).hexdigest(), "items": len(rows), "hard": len(hard),
                      "selected": COUNT, "sha256": hashlib.sha256(open(target, "rb").read()).hexdigest()}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
