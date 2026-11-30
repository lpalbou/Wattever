"""One-time backfill for saved LongBench and AIME results from before profile v5."""

import argparse
from contextlib import suppress
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.regrade_capabilities import read_json
from wattever import identity, regrading


def _existing_output(path, value):
    if identity.canonical_digest(read_json(path)) != identity.canonical_digest(value):
        raise ValueError(f"Existing output differs: {path.name}")
    return "already_present"


def install_json(path, value, apply=True):
    """Publish a complete file atomically and accept only identical existing files."""
    if path.exists():
        return _existing_output(path, value)
    if not apply:
        return "would_install"
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=path.parent,
                                prefix=".repair-", suffix=".tmp", delete=False) as stream:
            name = stream.name
            json.dump(value, stream, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
            stream.write("\n")
        try:
            os.link(name, path)
        except FileExistsError:
            return _existing_output(path, value)
    finally:
        if name is not None:
            with suppress(OSError):
                Path(name).unlink(missing_ok=True)
    return "installed"


def repair_capture(path, audit_dir, apply):
    source = read_json(path)
    if not isinstance(source, dict):
        raise ValueError("Expected a capability result object.")
    suite = source.get("suite_id")
    if suite not in (regrading.LONGBENCH, regrading.AIME):
        return None
    if "regrade" in source:
        return None  # A repaired copy written by this tool, not a historical source.
    if source.get("id") != path.stem:
        raise ValueError("Source filename must match the capability ID.")
    entry = {"source_id": path.stem, "suite_id": suite,
             "evaluation_set_id": (source.get("evaluation_set") or {}).get("id")}
    if source.get("status") != "completed":
        return dict(entry, action="skipped", reason="Source is not a completed capture.")

    audit = regrading.Regrade(source)
    prefix = f"{path.stem}-{audit.source_digest[:16]}"
    if suite == regrading.LONGBENCH:
        report = audit.compare()
        run = audit.longbench_run()
        report["derived_run_id"] = run["id"]
        entry["result"] = run["id"] + ".json"
        entry["evaluation_key"] = run["evaluation_key"]
        entry["action"] = install_json(path.parent / entry["result"], run, apply)
        report_name = prefix + ".longbench-audit.json"
    else:
        review_path = audit_dir / (prefix + ".review.json")
        review = read_json(review_path) if review_path.exists() else None
        report = audit.compare(review)
        entry["awaiting_review"] = report["outcomes"].get("awaiting_review", 0)
        entry["action"] = "aime_needs_review" if entry["awaiting_review"] else "aime_audited"
        if entry["awaiting_review"]:
            packet_name = prefix + ".blind.json"
            entry.update(blind_packet=packet_name, review_file=review_path.name)
            if apply:
                install_json(audit_dir / packet_name, audit.blind_packet())
        elif review is not None and not report["outcomes"].get("incomplete"):
            run = audit.aime_run(review)
            report["derived_run_id"] = run["id"]
            entry["result"] = run["id"] + ".json"
            entry["evaluation_key"] = run["evaluation_key"]
            entry["result_action"] = install_json(path.parent / entry["result"], run, apply)
        review_digest = report.get("review_digest")
        suffix = "-" + review_digest[:16] if review_digest else ""
        report_name = prefix + suffix + ".aime-audit.json"
    entry["audit_file"] = report_name
    if apply:
        install_json(audit_dir / report_name, report)
    for key in ("planned", "paired", "recorded_correct_on_pairs", "candidate_correct_on_pairs",
                "wrong_to_right", "right_to_wrong", "outcomes"):
        entry[key] = report[key]
    return entry


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=ROOT / "results",
                        help="results directory containing capabilities/ (default: this checkout's results/)")
    parser.add_argument("--audit-dir", type=Path, default=ROOT / "untracked" / "legacy-capability-repair",
                        help="private directory for audit reports and AIME review files")
    parser.add_argument("--apply", action="store_true", help="install repaired copies and write audit files")
    args = parser.parse_args(argv)
    results_dir = args.results_dir.resolve()
    source_dir = results_dir / "capabilities"
    audit_dir = args.audit_dir.resolve()
    if not source_dir.is_dir():
        parser.error(f"No capability directory at {source_dir}")
    if audit_dir.is_relative_to(results_dir):
        parser.error("Choose an audit directory outside the results directory.")

    entries = []
    rejected = 0
    for path in sorted(source_dir.glob("*.json")):
        try:
            entry = repair_capture(path, audit_dir, args.apply)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            entry = {"file": path.name, "action": "rejected", "reason": str(exc)}
            rejected += 1
        if entry is not None:
            entries.append(entry)
    print(json.dumps({"format": "wattever-legacy-capability-repair-v1", "applied": args.apply,
                      "audit_directory": str(audit_dir), "entries": entries}, indent=1, allow_nan=False))
    return int(bool(rejected))


if __name__ == "__main__":
    raise SystemExit(main())
