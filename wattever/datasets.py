"""Offline, checksum-pinned capability datasets; no runtime downloads."""
import hashlib
import json
import random
import re
from pathlib import Path

from . import capabilities
from .identity import canonical_digest

DATA = Path(__file__).resolve().parents[1] / "corpora" / "capabilities"
GSM_SHA256 = "3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14"
ARC_SHA256 = "9fa8ffb3e3a1f88cb302d53dd95aae81e39209ad9bcf974376b319d8fd35717c"
GSM_REVISION = "3101c7d5072418e28b9008a6636bde82a006892c"
MMLU_SHA256 = "df41a2413bb510d4d25834e760ac744866bf6e190c9e89d8df008f778bc67a3d"
MMLU_REVISION = "b189ec765aa7ed75c8acfea42df31fdae71f97be"
MMLU_PARQUET_SHA256 = "0e24a191921c2f453518a537a8b2117bd137e7714d4ef1565e9ba06c1ecb9ad8"
MMLU_BALANCED_SEED = 73129
IFEVAL_SHA256 = "67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49"
IFEVAL_COMMIT = "e6890f85757dd84e27ca6df2dd30651dafad28e0"
FILLER_SHA256 = "ce2a239612d5937d317532040bd62253d9949fb2869e82d49bcd13dcb18f6ee5"
LONGCTX_SEED = 20261123
AIME_SHA256 = "9b06ed644d9982e3dd5c4d69e8d87487f932194b1f9d24260b095907a2ec3fe1"
AIME_REVISIONS = {"2025": ("c94da77eb22bbd6439e62a323bec18493a421302", "9f9066ff48ad2e31f9bf1b1ac6d5e80693195f987985f2859f89dd25ffa51c2d"),
                  "2026": ("d61f486805306e6e6b5913504c07763a99e1b112", "ae72853349a46c5f08666feb42db2d09fb4ac4fd4768c726b29702df21c7768e")}
LONGBENCH_SHA256 = "14bde5002e52d7cc9d96628045dcffcbe5d5c820e962e1192e398ac37cb097fd"
BFCL_SHA256 = "8e3dd8ad3d53f2becf4286aeec23ec7f30c8c5036bf1bf995f7ebcfa99d57878"
BFCL_COMMIT = "6ea57973c7a6097fd7c5915698c54c17c5b1b6c8"
SUPERGPQA_SHA256 = "3f5a98f772dfad4934b1509f98a2b6a7b8e043757b8957a1ea4937a81eb1e218"
SUPERGPQA_REVISION = "4430d4458112c7d4497fdcf94d7cc223313d6acf"
SUPERGPQA_UPSTREAM_SHA256 = "28b998e70205ee95e540317b5adc06a06552a3961fb50b153df126b833f7a910"
LONGBENCH_REVISION = "2b48e494f2c7a2f0af81aae178e05c7e1dde0fe9"
LONGBENCH_UPSTREAM_SHA256 = "15d61c22d92c96900b3c4948b6aeea218d3214b676a65df48e7b8555604c7fe2"
# Character sizes, not tokens: ~4 characters per token keeps the largest bucket under
# 128k tokens for common tokenizers; actual prompt tokens are recorded per answer.
# The largest bucket stays below the filler size so no paragraph repeats within a prompt.
LONGCTX_BUCKETS = (("ctx-16k", 64000), ("ctx-32k", 128000), ("ctx-64k", 256000), ("ctx-96k", 380000))
LONGCTX_DEPTHS = (0.1, 0.3, 0.5, 0.7, 0.9)
LONGCTX_PER_TYPE = 5


def _rows(filename, digest, count):
    # Git checkouts and archive extractors may use CRLF on Windows. Pin and
    # parse the same LF bytes so platform line endings cannot change a suite.
    raw = (DATA / filename).read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Bundled %s failed its dataset checksum." % filename)
    # JSONL records use LF. Unicode separators inside valid JSON strings are
    # content, rather than extra records as str.splitlines() would treat them.
    rows = [json.loads(line) for line in raw.decode("utf-8").split("\n") if line.strip()]
    if len(rows) != count: raise ValueError("Dataset item count does not match pinned split.")
    return rows


def _balanced_subset(tasks, count=64, seed=MMLU_BALANCED_SEED):
    """Versioned category round-robin; independent of source row ordering."""
    if not 0 < count <= len(tasks):
        raise ValueError("Invalid balanced subset size.")
    groups = {}
    for task in tasks:
        groups.setdefault(task["category"], []).append(task)
    categories = sorted(groups, key=lambda category: (
        canonical_digest({"seed": seed, "category": category}), category))
    for category in categories:
        groups[category].sort(key=lambda task: (
            canonical_digest({"seed": seed, "item_id": task["id"]}), task["id"]))
    selected = []
    position = 0
    while len(selected) < count:
        for category in categories:
            if position < len(groups[category]):
                selected.append(groups[category][position])
                if len(selected) == count:
                    break
        position += 1
    return sorted(selected, key=lambda task: task["id"])


def _register_mmlu():
    tasks = []
    rows = _rows("mmlu-pro-test.jsonl", MMLU_SHA256, 12032)
    seen = set()
    for row in rows:
        question_id, options, index = row["question_id"], row["options"], row["answer_index"]
        if (type(question_id) is not int or question_id in seen or type(index) is not int
                or not isinstance(options, list) or not 2 <= len(options) <= 10
                or any(not isinstance(option, str) or not option for option in options)
                or not 0 <= index < len(options) or row["answer"] != chr(65 + index)):
            raise ValueError("Invalid pinned MMLU-Pro question or answer mapping.")
        seen.add(question_id)
        labels = [chr(65 + i) for i in range(len(options))]
        prompt = row["question"] + "\n\n" + "\n".join(
            "%s. %s" % pair for pair in zip(labels, options))
        prompt += "\n\nChoose the best answer. End your reply with exactly ANSWER: <letter>."
        tasks.append({"id": "mmlu-pro-test-%05d" % question_id,
                      "category": row["category"].replace(" ", "_"), "prompt": prompt,
                      "scorer": {"kind": "multiple_choice", "expected": row["answer"],
                                 "choices": labels}})
    source = {"kind": "bundled_dataset", "repository": "https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro",
              "revision": MMLU_REVISION, "dataset": "MMLU-Pro", "split": "test", "license": "MIT",
              "sha256": MMLU_SHA256, "upstream_parquet_sha256": MMLU_PARQUET_SHA256,
              "normalization": "Question/options/answer/category/src only; gold cot_content excluded; upstream question IDs retained."}
    full = capabilities.register_suite({"id": "mmlu-pro-test-chat-v1", "name": "MMLU-Pro · test",
        "version": "1.0.0", "description": "12,032 pinned MMLU-Pro test questions across 14 subjects, with up to ten choices. Zero-shot generated-letter chat adaptation; not the official five-shot CoT leaderboard protocol.",
        "source": source, "scoring_version": capabilities.SCORING_VERSION, "tasks": tasks})
    balanced = _balanced_subset(tasks)
    subset_source = dict(source, parent_suite_digest=full["digest"], source_items=12032,
        subset_algorithm="category-round-robin-sha256-v1", subset_seed=MMLU_BALANCED_SEED,
        selected_ids_sha256=canonical_digest([task["id"] for task in balanced]))
    capabilities.register_suite({"id": "mmlu-pro-balanced64-chat-v1", "name": "MMLU-Pro · balanced 64",
        "version": "1.0.0", "description": "64 fixed MMLU-Pro test questions, 4–5 per subject across all 14 subjects. Category-balanced subset, not the full population-weighted benchmark. Zero-shot chat, up to ten options, generated-letter scoring.",
        "source": subset_source, "scoring_version": capabilities.SCORING_VERSION, "tasks": balanced})


def _register_mmlu_direct(rows):
    """Direct-answer MMLU-Pro: a short letter, no chain of thought, for paired quant comparisons."""
    tasks = []
    for row in rows:
        labels = [chr(65 + i) for i in range(len(row["options"]))]
        prompt = row["question"] + "\n\n" + "\n".join("%s. %s" % pair for pair in zip(labels, row["options"]))
        prompt += "\n\nRespond with only the letter of the correct option, in exactly this format:\nANSWER: <letter>"
        tasks.append({"id": "mmlu-pro-direct-%05d" % row["question_id"], "category": row["category"].replace(" ", "_"),
                      "prompt": prompt, "scorer": {"kind": "multiple_choice", "expected": row["answer"], "choices": labels}})
    source = {"kind": "bundled_dataset", "repository": "https://huggingface.co/datasets/TIGER-Lab/MMLU-Pro",
              "revision": MMLU_REVISION, "dataset": "MMLU-Pro", "split": "test", "license": "MIT", "sha256": MMLU_SHA256,
              "protocol": "zero-shot, asks for the letter only; reasoning off; allow about 4096 output tokens, because many models still "
                          "work calculation questions out in the visible answer and a cut-off answer scores as incorrect"}
    full = capabilities.register_suite({"id": "mmlu-pro-direct-v2", "name": "MMLU-Pro · direct answer · test",
        "version": "2.0.0", "description": "All 12,032 MMLU-Pro test questions answered with a single letter and no chain of thought. "
        "Built to detect small paired differences between quantizations or engines of one model (same items, short outputs). "
        "Not the official five-shot CoT protocol; scores are lower than CoT scores.",
        "source": source, "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": tasks})
    balanced = _balanced_subset(tasks, 1400)
    capabilities.register_suite({"id": "mmlu-pro-direct-balanced1400-v2", "name": "MMLU-Pro · direct answer · balanced 1,400",
        "version": "2.0.0", "description": "1,400 MMLU-Pro test questions, 100 per subject across 14 subjects, single-letter answers without "
        "chain of thought. Category-balanced subset for slower machines; detects paired gaps of roughly 2-3 points.",
        "source": dict(source, parent_suite_digest=full["digest"], source_items=12032, subset_algorithm="category-round-robin-sha256-v1",
                       subset_seed=MMLU_BALANCED_SEED, selected_ids_sha256=canonical_digest([t["id"] for t in balanced])),
        "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": balanced})


def _register_ifeval():
    tasks = []
    for row in _rows("ifeval-input-data.jsonl", IFEVAL_SHA256, 541):
        instructions = [{"id": instruction, "kwargs": {k: v for k, v in kwargs.items() if v is not None}}
                        for instruction, kwargs in zip(row["instruction_id_list"], row["kwargs"])]
        tasks.append({"id": "ifeval-%04d" % row["key"], "category": row["instruction_id_list"][0].split(":")[0],
                      "prompt": row["prompt"], "scorer": {"kind": "ifeval", "expected": "all_instructions_followed",
                                                          "instructions": instructions}})
    capabilities.register_suite({"id": "ifeval-v2", "name": "IFEval", "version": "2.0.0",
        "description": "All 541 IFEval prompts with 25 kinds of verifiable instructions (word/sentence counts, formats, keywords, case, "
        "language, JSON...). Headline: prompt-level strict accuracy; instruction-level and loose scores are also reported. "
        "Official checkers ported without NLTK; see wattever/ifeval.py for the documented differences.",
        "source": {"kind": "bundled_dataset", "repository": "https://github.com/google-research/google-research/tree/" + IFEVAL_COMMIT
                   + "/instruction_following_eval", "revision": IFEVAL_COMMIT, "dataset": "IFEval", "split": "input_data",
                   "license": "Apache-2.0", "sha256": IFEVAL_SHA256, "checker": "wattever ifeval-port-v1"},
        "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": tasks})


def _longctx_tasks():
    """Deterministic multi-needle retrieval prompts over the bundled synthetic report."""
    raw = (DATA.parent / "agentic-ai-oct2026.full.md").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != FILLER_SHA256:
        raise ValueError("Long-context filler failed its checksum.")
    paragraphs = [p.strip() for p in raw.decode("utf-8").split("\n\n") if len(p.strip()) > 80]
    rng = random.Random(LONGCTX_SEED)
    words = sorted({w.lower() for w in re.findall(r"\b[A-Za-z]{5,9}\b", raw.decode("utf-8"))})
    used_keys, used_codes = set(), set()

    def key():
        while True:
            value = "%s-%s-%02d" % (rng.choice(words), rng.choice(words), rng.randint(10, 99))
            if value not in used_keys:
                used_keys.add(value)
                return value

    def code():
        while True:
            value = str(rng.randint(1000000, 9999999))
            if value not in used_codes:
                used_codes.add(value)
                return value

    tasks = []
    for bucket, chars in LONGCTX_BUCKETS:
        for kind in ("single", "multivalue", "multikey"):
            for index in range(LONGCTX_PER_TYPE):
                if kind == "single":
                    targets = [(key(), [code()])]
                    distractors = [(key(), [code()]) for _ in range(9)]
                elif kind == "multivalue":
                    targets = [(key(), [code() for _ in range(4)])]
                    distractors = [(key(), [code()]) for _ in range(8)]
                else:
                    targets = [(key(), [code()]) for _ in range(3)]
                    distractors = [(key(), [code()]) for _ in range(9)]
                def note(position, name, value):
                    word = "the access code" if position == 0 else "another access code"
                    return "Registry note: %s for vault %s is %s." % (word, name, value)
                wanted = [note(p, name, value) for name, codes in targets for p, value in enumerate(codes)]
                others = [note(p, name, value) for name, codes in distractors for p, value in enumerate(codes)]
                start = rng.randrange(len(paragraphs))
                body, size, offset = [], 0, 0
                while size < chars:
                    if offset >= len(paragraphs):
                        raise ValueError("Long-context bucket exceeds the filler without repeating it.")
                    paragraph = paragraphs[(start + offset) % len(paragraphs)]
                    body.append(paragraph)
                    size += len(paragraph) + 2
                    offset += 1
                # Targets sit at fixed depth fractions, rotated per item, identical in every bucket,
                # so a length trend is not confounded with needle depth. Distractors fill other slots.
                fixed = []
                for n in range(len(wanted)):
                    depth = LONGCTX_DEPTHS[(index + n * 2) % len(LONGCTX_DEPTHS)]
                    slot = max(1, min(len(body) - 1, round(depth * len(body))))
                    while slot in fixed:
                        slot += 1
                    fixed.append(slot)
                free = [slot for slot in range(1, len(body)) if slot not in fixed]
                placed = list(zip(fixed, wanted)) + list(zip(rng.sample(free, len(others)), others))
                for slot, needle in sorted(placed, key=lambda pair: pair[0], reverse=True):
                    body.insert(slot, needle)
                if kind == "single":
                    question = "What is the access code for vault %s? Reply with only the seven-digit code." % targets[0][0]
                elif kind == "multivalue":
                    question = ("The document lists several access codes for vault %s. List every access code for that vault, "
                                "separated by commas, and nothing else." % targets[0][0])
                else:
                    question = ("What are the access codes for vaults %s? Reply with only the three seven-digit codes, separated by "
                                "commas." % ", ".join(name for name, _ in targets))
                prompt = ("The following document contains registry notes that give access codes for vaults. Read it, then answer "
                          "the question that follows it.\n\n<document>\n" + "\n\n".join(body) + "\n</document>\n\n" + question)
                expected = [value for _, codes in targets for value in codes]
                tasks.append({"id": "longctx-%s-%s-%02d" % (bucket[4:], kind, index), "category": bucket, "prompt": prompt,
                              "scorer": {"kind": "key_set", "expected": expected, "token": "digits7"}})
    return tasks


def _register_longctx():
    capabilities.register_suite({"id": "longctx-retrieval-v2", "name": "Long-context retrieval (16k-96k)", "version": "2.0.0",
        "description": "60 deterministic multi-needle retrieval prompts (single code, four codes for one vault, three vaults) at four "
        "sizes of about 16k, 32k, 64k and 96k tokens (64k-380k characters) over the bundled synthetic report, with target needles at "
        "fixed depths (10-90%) in every size. An answer passes only if it lists every requested seven-digit code and no others. "
        "Read results per size with penalized accuracy: a prompt larger than a configuration's context is a request error. "
        "Recommended: reasoning none, max_tokens 256, context of at least 112k tokens.",
        "source": {"kind": "bundled_generated", "generator": "wattever longctx-retrieval-v2", "seed": LONGCTX_SEED,
                   "filler": "corpora/agentic-ai-oct2026.full.md", "filler_sha256": FILLER_SHA256,
                   "license": "project license; original synthetic text", "style": "RULER-style multi-key / multi-value needle retrieval"},
        "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": _longctx_tasks()})


def _register_aime():
    tasks = []
    for row in _rows("aime-2025-2026.jsonl", AIME_SHA256, 60):
        tasks.append({"id": "aime-%d-%02d" % (row["year"], row["problem_idx"]), "category": "aime_%d" % row["year"],
                      "prompt": row["problem"] + "\n\nPlease reason step by step, and put your final answer within \\boxed{}. "
                                "The answer is an integer between 0 and 999.",
                      "scorer": {"kind": "numeric_final", "expected": str(row["answer"])}})
    capabilities.register_suite({"id": "aime-2025-2026-v2", "name": "AIME 2025 + 2026", "version": "2.0.0",
        "description": "All 60 problems of AIME 2025 (I+II) and AIME 2026 (I+II): competition mathematics with integer answers 0-999, "
        "graded from the last \\boxed{} answer. Run it with reasoning off for a quick comparison (about 16k output tokens) "
        "and with reasoning on as a second pass (32k-64k tokens); truncation scores as incorrect. AIME 2026 postdates most models' training data. Single samples vary; use repeats for tight comparisons.",
        "source": {"kind": "bundled_dataset", "repository": "https://huggingface.co/datasets/MathArena", "dataset": "AIME 2025, AIME 2026",
                   "revision_2025": AIME_REVISIONS["2025"][0], "upstream_parquet_sha256_2025": AIME_REVISIONS["2025"][1],
                   "revision_2026": AIME_REVISIONS["2026"][0], "upstream_parquet_sha256_2026": AIME_REVISIONS["2026"][1],
                   "license": "CC-BY-NC-SA-4.0", "sha256": AIME_SHA256,
                   "attribution": "Problems: Mathematical Association of America (AIME); dataset: MathArena (ETH Zurich SRI Lab)",
                   "prompt": "MathArena-style: reason step by step, final answer in \\boxed{}"},
        "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": tasks})


def _register_longbench():
    from .reference_grading import LONGBENCH_SOURCE

    tasks = []
    for row in _rows("longbench-v2-le64k.jsonl", LONGBENCH_SHA256, 191):
        prompt = ("Please read the following text and answer the question below.\n\n<text>\n" + row["context"] + "\n</text>\n\n"
                  "What is the correct answer to this question: " + row["question"] + "\nChoices:\n"
                  + "".join("(%s) %s\n" % (letter, row["choice_" + letter]) for letter in "ABCD")
                  + "\nFormat your response as follows: \"The correct answer is (insert answer here)\".")
        tasks.append({"id": "longbench-v2-" + row["_id"], "category": "%s_%s" % (row["length"], row["difficulty"]),
                      "prompt": prompt, "scorer": {"kind": "multiple_choice", "expected": row["answer"], "choices": list("ABCD")}})
    original = capabilities.register_suite({"id": "longbench-v2-le64k-v2", "name": "LongBench v2 · up to ~64k tokens", "version": "2.0.0",
        "description": "The 191 LongBench v2 questions whose context is estimated at 64k tokens or less (172 short, 19 medium; 129 hard, "
        "62 easy): four-option questions requiring deep understanding of long real documents, code repositories, dialogues and "
        "structured data. Official zero-shot prompt. Humans score 53.7% overall under time limits; random is 25%. Load at least "
        "80k context; Chinese documents use more tokens per character.",
        "source": {"kind": "bundled_dataset", "repository": "https://huggingface.co/datasets/zai-org/LongBench-v2",
                   "revision": LONGBENCH_REVISION, "upstream_sha256": LONGBENCH_UPSTREAM_SHA256, "dataset": "LongBench v2",
                   "license": "Apache-2.0", "sha256": LONGBENCH_SHA256,
                   "selection": "length short or medium and estimated tokens <= 64,000 (CJK chars/1.3 + other chars/4.0)",
                   "prompt": "official 0-shot template without chain of thought"},
        "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": tasks})
    original.pop("digest")
    original.update(id="longbench-v2-le64k-v3", version="3.0.0",
                    name="LongBench v2 · up to ~64k tokens · reference extraction",
                    scoring_version=capabilities.SCORING_VERSION_LONGBENCH)
    original["source"]["reference_grader"] = LONGBENCH_SOURCE
    capabilities.register_suite(original)


def _register_bfcl():
    from . import bfcl_ast
    tasks = []
    for row in _rows("bfcl-v4-subset600.jsonl", BFCL_SHA256, 600):
        functions = bfcl_ast.with_python_hint(row["function"])
        messages = [{"role": m["role"], "content": m["content"]} for m in row["question"]]
        if "relevance" in row["category"]:
            expected = "no_function_call" if "irrelevance" in row["category"] else "function_call"
        else:
            expected = row["ground_truth"]
        tasks.append({"id": "bfcl-" + row["id"].replace("_", "-"), "category": row["category"],
                      "prompt": messages[-1]["content"], "messages": messages, "tools": bfcl_ast.to_openai_tools(functions),
                      "scorer": {"kind": "bfcl_ast", "expected": expected, "category": row["category"], "functions": functions}})
    capabilities.register_suite({"id": "bfcl-v4-ast600-v2", "name": "BFCL v4 · function calling (AST, 600)", "version": "2.0.0",
        "description": "600 single-turn Berkeley Function Calling Leaderboard v4 entries: simple, multiple, parallel and parallel-multiple "
        "(100 each), live simple and live multiple (50 each), irrelevance and live irrelevance (50 each). Sent as native OpenAI tools "
        "(BFCL FC mode); the returned tool calls are graded with BFCL's own AST checker; irrelevance passes only without a tool call. "
        "Tests both the model and the engine's tool-call parser. Report categories separately.",
        "source": {"kind": "bundled_dataset", "repository": "https://github.com/ShishirPatil/gorilla/tree/" + BFCL_COMMIT
                   + "/berkeley-function-call-leaderboard", "revision": BFCL_COMMIT, "dataset": "BFCL v4", "license": "Apache-2.0",
                   "sha256": BFCL_SHA256, "selection": "tools/build_bfcl_subset.py: per-category SHA-256 rank, seed 20261123",
                   "checker": "wattever/bfcl_ast.py (vendored BFCL ast_checker, Python categories)"},
        "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": tasks})


def _register_supergpqa():
    tasks = []
    instruction = ("Answer the following multiple choice question. There is only one correct answer. The last line of your response "
                   "should be in the format 'Answer: $LETTER' (without quotes), where LETTER is one of A, B, C, D, E, F, G, H, I, or J.\n\n")
    for row in _rows("supergpqa-hard600.jsonl", SUPERGPQA_SHA256, 600):
        labels = [chr(65 + i) for i in range(len(row["options"]))]
        if row["answer_letter"] not in labels:
            raise ValueError("Invalid pinned SuperGPQA answer.")
        prompt = instruction + row["question"] + "\n" + "\n".join("%s) %s" % pair for pair in zip(labels, row["options"])) + "\n"  # The official YAML block ends with a newline.
        tasks.append({"id": "supergpqa-" + row["uuid"], "category": row["discipline"].replace(" ", "_"), "prompt": prompt,
                      "scorer": {"kind": "multiple_choice", "expected": row["answer_letter"], "choices": labels}})
    capabilities.register_suite({"id": "supergpqa-hard600-v2", "name": "SuperGPQA · hard · 600", "version": "2.0.0",
        "description": "600 of the 7,050 SuperGPQA questions rated hard (graduate-level, 528 with 10 options; population-proportional "
        "sample: 379 science, 187 engineering, 22 medicine, 12 other). Official zero-shot prompt ending with 'Answer: $LETTER'. "
        "Published hard-subset accuracy: gpt-oss-20b 45.2%, Qwen3-235B-A22B 40.3%, QwQ-32B-preview 34.1%, Qwen2.5-32B-Instruct 22.1%; "
        "random guessing is about 10%.",
        "source": {"kind": "bundled_dataset", "repository": "https://huggingface.co/datasets/m-a-p/SuperGPQA", "revision": SUPERGPQA_REVISION,
                   "upstream_sha256": SUPERGPQA_UPSTREAM_SHA256, "dataset": "SuperGPQA", "license": "ODC-BY-1.0", "sha256": SUPERGPQA_SHA256,
                   "selection": "tools/build_supergpqa_hard.py: difficulty hard, lowest SHA-256 rank of (20261123, uuid)",
                   "prompt": "official config/prompt/zero-shot.yaml"},
        "scoring_version": capabilities.SCORING_VERSION_V2, "tasks": tasks})


def register_bundled_suites():
    """Register zero-shot chat adaptations, explicitly distinct from leaderboards."""
    gsm = []
    for index, row in enumerate(_rows("gsm8k-test.jsonl", GSM_SHA256, 1319)):
        expected = row["answer"].rsplit("####", 1)[1].strip()
        gsm.append({"id":"gsm8k-test-%04d" % index, "category":"math_word_problems",
                    "prompt":row["question"] + "\n\nSolve the problem. End your answer with a final line in exactly this format: #### <number>.",
                    "scorer":{"kind":"numeric_final", "expected":expected}})
    capabilities.register_suite({"id":"gsm8k-test-chat-v1", "name":"GSM8K · test", "version":"1.0.0",
        "description":"1,319 pinned GSM8K test questions; zero-shot chat with final numeric answer scoring. This adaptation is not the official few-shot leaderboard protocol.",
        "source":{"kind":"bundled_dataset", "repository":"https://github.com/openai/grade-school-math",
                  "revision":GSM_REVISION, "dataset":"GSM8K", "split":"test", "license":"MIT", "sha256":GSM_SHA256},
        "scoring_version":capabilities.SCORING_VERSION, "tasks":gsm})
    arc = []
    for index, row in enumerate(_rows("arc-challenge-test.jsonl", ARC_SHA256, 1172)):
        choices = row["question"]["choices"]
        labels = [item["label"] for item in choices]
        expected = chr(65 + labels.index(row["answerKey"]))
        options = "\n".join("%s. %s" % (chr(65+i), c["text"]) for i,c in enumerate(choices))
        arc.append({"id":"arc-test-%04d" % index, "category":"science_reasoning",
                    "prompt":row["question"]["stem"] + "\n\n" + options + "\n\nChoose the best answer. End your reply with exactly ANSWER: <letter>.",
                    "scorer":{"kind":"multiple_choice", "expected":expected,
                              "choices":[chr(65+i) for i in range(len(choices))]}})
    capabilities.register_suite({"id":"arc-challenge-test-chat-v1", "name":"ARC-Challenge · test", "version":"1.0.0",
        "description":"1,172 pinned ARC-Challenge test questions; zero-shot chat and generated answer-letter accuracy. This is not a likelihood-based leaderboard evaluation. Choice labels are deterministically normalized to letters.",
        "source":{"kind":"bundled_dataset", "repository":"https://huggingface.co/datasets/allenai/ai2_arc",
                  "revision":"ARC-V1-Feb2018", "dataset":"ARC-Challenge", "split":"test", "license":"CC-BY-SA-4.0", "sha256":ARC_SHA256,
                  "archive":"https://ai2-public-datasets.s3.amazonaws.com/arc/ARC-V1-Feb2018.zip"},
        "scoring_version":capabilities.SCORING_VERSION, "tasks":arc})
    _register_mmlu()
    _register_mmlu_direct(_rows("mmlu-pro-test.jsonl", MMLU_SHA256, 12032))
    _register_ifeval()
    _register_longctx()
    _register_aime()
    _register_longbench()
    _register_bfcl()
    _register_supergpqa()
