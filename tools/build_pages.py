"""Build the browser-only site with relative assets for GitHub Pages subpaths."""
import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import shutil
import hashlib
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from wattever import __version__
from wattever.validation import validate_run
from wattever.privacy import public_projection


def build_catalog(output, root=ROOT):
    """Publish committed contributions, never untracked local measurements."""
    root = Path(root)
    names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "HEAD", "--", "results/runs/"],
                                    cwd=root, encoding="utf-8").splitlines()
    records = {}
    for name in names:
        if not re.fullmatch(r"results/runs/[A-Za-z0-9][A-Za-z0-9_.-]{0,199}\.json", name):
            continue
        raw = subprocess.check_output(["git", "show", "HEAD:" + name], cwd=root)
        run = json.loads(raw.decode("utf-8"))
        errors = validate_run(run)
        if errors or run.get("id") != Path(name).stem:
            raise ValueError("Invalid shared benchmark %s: %s" % (name, errors))
        public = public_projection(run)
        public["public_export"] = {"diagnostics": "omitted", "source": "github"}
        errors = validate_run(public)
        if errors:
            raise ValueError("Invalid public benchmark %s: %s" % (name, errors))
        projected = (json.dumps(public, ensure_ascii=False, allow_nan=False, indent=1) + "\n").encode("utf-8")
        records[run["id"]] = (public, projected)
    folder = Path(output) / "benchmarks"
    folder.mkdir(parents=True, exist_ok=True)
    entries = []
    for run_id, (run, raw) in sorted(records.items(), key=lambda item: item[1][0].get("created_at", ""), reverse=True):
        filename = run_id + ".json"
        (folder / filename).write_bytes(raw)
        publication = run.get("publication")
        source = publication.get("source_run_id") if isinstance(publication, dict) else None
        if source and source in records:
            continue  # Keep its raw URL available without listing a superseded checkpoint twice.
        entries.append({"id": run_id, "file": filename, "sha256": hashlib.sha256(raw).hexdigest()})
    (folder / "index.json").write_text(json.dumps({"version": 1, "benchmarks": entries}, indent=2) + "\n", encoding="utf-8")
    return entries


def build(output_dir):
    output = Path(output_dir).resolve()
    assets = output / "static"
    assets.mkdir(parents=True, exist_ok=True)
    for source in (ROOT / "web").iterdir():
        if source.is_file() and source.suffix in (".js", ".css"):
            shutil.copyfile(source, assets / source.name)
    if not (assets / "browser.js").is_file():
        raise ValueError("The static browser backend is missing.")
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    html = html.replace('"/static/', '"./static/')
    for source in assets.iterdir():
        if source.suffix in (".js", ".css"):
            digest = hashlib.sha256(source.read_bytes()).hexdigest()[:16]
            html = html.replace('"./static/%s"' % source.name,
                                '"./static/%s?sha256=%s"' % (source.name, digest))
    boot = '<script>window.WATTEVER_STATIC=true;window.WATTEVER_VERSION=%s;</script>' % json.dumps(__version__)
    html = html.replace("</head>", boot + "\n</head>")
    (output / "index.html").write_text(html, encoding="utf-8")
    (output / ".nojekyll").write_text("", encoding="utf-8")
    shutil.copyfile(ROOT / "corpora" / "agentic-ai-oct2026.full.md", output / "corpus.md")
    table = ROOT / "results" / "llm-benchmark-table.md"
    if table.is_file():
        shutil.copyfile(table, output / "llm-benchmark-table.md")
    build_catalog(output)
    build_capability_catalog(output)
    return output


def _register_suites():
    from wattever import datasets
    datasets.register_bundled_suites()


def _export_capability(root, name):
    """Validate one committed capability result and return its public copy (run in a worker process)."""
    from wattever import capabilities
    original = json.loads(subprocess.check_output(["git", "show", "HEAD:" + name], cwd=root).decode("utf-8"))
    validated = capabilities.validate_import(original)
    if original["id"] != Path(name).stem: raise ValueError("Capability filename does not match run ID.")
    exported = validated  # validate_import re-scores the original and returns its public projection
    # The committed original was fully re-scored above. The public copy withholds answers that look like
    # private details (paths, addresses, e-mails): mostly maths slashes or URLs quoted from LongBench
    # documents. Those rows cannot be re-scored from the copy itself, so only copies without them are
    # validated again; the others keep their recorded scores and are marked audit_response_redacted.
    # BFCL tool-call arguments that quote such details are withheld the same way.
    altered = any(row.get("audit_response_redacted") or row.get("tool_calls") != source.get("tool_calls")
                  for row, source in zip(exported.get("results") or [], original.get("results") or []))
    if not altered:
        capabilities.validate_import(exported)
    raw = (json.dumps(exported, ensure_ascii=False, allow_nan=False, indent=1) + "\n").encode("utf-8")
    summary = {key: exported.get(key) for key in ("id", "label", "created_at", "status", "configuration_id", "model_configuration", "evaluation_key", "suite_id", "suite_version", "suite_digest", "summary")}
    return original["id"], raw, summary


def build_capability_catalog(output, root=ROOT):
    """Only publish committed, independently re-scored capability contributions."""
    from wattever import capabilities, datasets
    datasets.register_bundled_suites()
    root = Path(root)
    names = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", "HEAD", "--", "results/capabilities/"],
                                    cwd=root, encoding="utf-8").splitlines()
    folder = Path(output) / "capabilities"
    folder.mkdir(parents=True, exist_ok=True)
    names = [name for name in names
             if re.fullmatch(r"results/capabilities/[A-Za-z0-9][A-Za-z0-9_.-]{0,199}\.json", name)]
    # Every result is fully re-scored, which takes seconds for long suites: spread the files over the cores.
    workers = max(1, min(len(names), os.cpu_count() or 1, 8))  # each worker holds one result file (up to ~40 MB) in memory
    if workers > 1:
        with concurrent.futures.ProcessPoolExecutor(max_workers=workers, initializer=_register_suites) as pool:
            exported_runs = list(pool.map(_export_capability, [str(root)] * len(names), names, chunksize=1))
    else:
        _register_suites()
        exported_runs = [_export_capability(str(root), name) for name in names]
    entries = []
    for run_id, raw, summary in exported_runs:
        (folder / (run_id + ".json")).write_bytes(raw)
        entries.append({"id":run_id, "file":run_id + ".json",
                        "sha256":hashlib.sha256(raw).hexdigest(), "summary":summary})
    entries.sort(key=lambda entry: entry["summary"].get("created_at", ""), reverse=True)
    (folder / "index.json").write_text(json.dumps({"version":1, "runs":entries,
                                                    "suites":capabilities.list_suites()}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    from wattever import capability_overview
    # The overview of evaluation cards, limited to the results published here so every link opens.
    if root.resolve() == Path(ROOT).resolve():
        overview = capability_overview.restrict(capability_overview.overview(), [entry["id"] for entry in entries])
    else:  # The overview reads this checkout's evaluation cards; another root has none here.
        overview = {"version": 1, "suites": capability_overview.SUITES, "items": {}, "cards": []}
    (folder / "overview.json").write_text(json.dumps(overview, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    return entries


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default="_site")
    print(build(parser.parse_args().output_dir))


if __name__ == "__main__":
    main()
