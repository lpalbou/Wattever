"""Replay supported graders on a saved capability result without inference."""

import argparse
from contextlib import suppress
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from wattever.capabilities import _strict_json
from wattever.regrading import Regrade


def read_json(path):
    return _strict_json(path.read_text(encoding="utf-8-sig"))


def write_new_json(path, value):
    path = path.resolve()
    if path.is_relative_to((ROOT / "results").resolve()):
        raise ValueError("Write audit files outside the live results directory.")
    payload = json.dumps(value, ensure_ascii=False, indent=1, allow_nan=False) + "\n"
    stream = path.open("x", encoding="utf-8", newline="\n")
    try:
        with stream:
            stream.write(payload)
    except OSError:
        with suppress(OSError):
            path.unlink(missing_ok=True)
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("capture", type=Path, help="finished capability JSON with original responses")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--blind-output", type=Path, help="write a private, answer-key-free AIME review packet")
    output.add_argument("--review", type=Path, help="compare independently extracted AIME answers")
    output.add_argument("--write-run", type=Path, metavar="DIRECTORY",
                        help="also write a private LongBench result with original answers to an existing directory")
    args = parser.parse_args(argv)
    try:
        audit = Regrade(read_json(args.capture))
        if args.blind_output:
            write_new_json(args.blind_output, audit.blind_packet())
            return 0
        report = audit.compare(read_json(args.review) if args.review else None)
        if args.write_run:
            derived = audit.longbench_run()
            write_new_json(args.write_run / (derived["id"] + ".json"), derived)
            report["derived_run_id"] = derived["id"]
        print(json.dumps(report, indent=1, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.exit(1, f"Audit failed: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
