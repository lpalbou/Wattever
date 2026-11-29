"""Split an evaluation set bundle into the individual files a contribution uploads.

Usage: python tools/split_evaluation_bundle.py <bundle.json> [results-dir]
Writes results/evaluations/<set>.json, results/runs/<id>.json and results/capabilities/<id>.json,
refusing to overwrite a different file with the same name. Validate afterwards with tools/validate_results.py.
"""
import json
import sys
from pathlib import Path


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__.strip()); return 2
    bundle = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    if bundle.get("benchmark_kind") != "evaluation_set_bundle":
        print("Not an evaluation set bundle."); return 1
    root = Path(sys.argv[2]) if len(sys.argv) == 3 else Path(__file__).resolve().parents[1] / "results"
    files = [("evaluations", bundle["evaluation_set"])] + [("runs", run) for run in bundle.get("benchmark_runs") or []] + \
            [("capabilities", run) for run in bundle.get("capability_runs") or []]
    for folder, item in files:
        path = root / folder / (item["id"] + ".json")
        text = json.dumps(item, indent=1, ensure_ascii=False, allow_nan=False) + "\n"
        if path.exists() and json.loads(path.read_text(encoding="utf-8")) != item:
            print("Refusing to overwrite a different file: %s" % path); return 1
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        print("wrote", path.relative_to(root.parent) if root.parent in path.parents else path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
