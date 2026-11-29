"""Offline comparison of validated capability captures with pinned graders."""

import copy
from collections import Counter
from functools import lru_cache

from . import capabilities as cap, datasets, identity, reference_grading


LONGBENCH = "longbench-v2-le64k-v2"
LONGBENCH_REFERENCE = "longbench-v2-le64k-v3"
AIME = cap.AIME_REVIEW_SUITE
MMLU = {"mmlu-pro-direct-v2", "mmlu-pro-direct-balanced1400-v2"}
SUPPORTED = MMLU | {LONGBENCH, AIME}
REVIEW_FORMAT = cap.AIME_REVIEW_POLICY


@lru_cache(maxsize=1)
def _register_suites():
    datasets.register_bundled_suites()


def _finish(row):
    return cap._effective_finish_reason(row.get("finish_reason"), row.get("observed_output"))


def _visible(row):
    return cap.visible_final_answer(row["response"])[0]


class Regrade:
    """Validate the original observations before comparing any verdicts."""

    def __init__(self, source):
        self.suite_id = source.get("suite_id") if isinstance(source, dict) else None
        if not isinstance(self.suite_id, str) or self.suite_id not in SUPPORTED:
            raise ValueError("Use a saved legacy LongBench v2, direct MMLU-Pro v2, or AIME 2025–2026 v2 result.")
        if source.get("status") not in ("completed", "cancelled", "error", "interrupted"):
            raise ValueError("Use a finished capture. A running checkpoint may still change.")
        _register_suites()
        # The return value is the public projection. Keep the validated local text
        # as input because projection can redact parts of a generated response.
        cap.validate_import(source)
        self.source = source
        self.source_digest = identity.canonical_digest(source)
        self.tasks = {task["id"]: task for task in source["suite"]["tasks"]}

    def blind_packet(self):
        """Expose visible completions and opaque response IDs for answer extraction."""
        if self.suite_id != AIME:
            raise ValueError("Blind numeric review is available for AIME captures.")
        rows = []
        for row in self.source["results"]:
            if row["status"] != "ok" or _finish(row) != "stop":
                continue
            response = _visible(row)
            rows.append({"response_id": self._response_id(row), "response": response})
        return {"format": REVIEW_FORMAT, "source_digest": self.source_digest, "rows": rows}

    def _response_id(self, row):
        return identity.canonical_digest([self.source_digest, row["item_id"], row["repeat"], row["response"]])

    def _review_answers(self, review):
        if review is None:
            return {}
        if not isinstance(review, dict) or set(review) != {"format", "source_digest", "answers"} \
                or review["format"] != REVIEW_FORMAT or review["source_digest"] != self.source_digest \
                or not isinstance(review["answers"], list):
            raise ValueError("AIME review must name the exact source digest and review format.")
        eligible = {row["response_id"] for row in self.blind_packet()["rows"]}
        answers = {}
        for row in review["answers"]:
            if not isinstance(row, dict) or set(row) != {"response_id", "answer"}:
                raise ValueError("Each decision must contain a response ID and an answer.")
            response_id, answer = row["response_id"], row["answer"]
            if not isinstance(response_id, str) or response_id not in eligible or response_id in answers:
                raise ValueError("Unknown, incomplete, or duplicate response in AIME review.")
            if answer is not None and (type(answer) is not int or not 0 <= answer <= 999):
                raise ValueError("A reviewed AIME answer must be an integer from 0 to 999 or null.")
            answers[response_id] = answer
        return answers

    def _longbench_scores(self, target):
        tasks = {task["id"]: task for task in target["tasks"]}
        policy = self.source["protocol"].get("completion_policy")
        return {(row["item_id"], row["repeat"]): cap._score_completion(
            tasks[row["item_id"]], row["response"], _finish(row), policy, target["scoring_version"])
            for row in self.source["results"] if row["status"] == "ok"}

    def compare(self, review=None):
        """Report paired outcomes without disclosing free-form benchmark responses."""
        if review is not None and self.suite_id != AIME:
            raise ValueError("Review decisions apply only to AIME captures.")
        if self.suite_id == LONGBENCH:
            target = cap.suite_manifest(LONGBENCH_REFERENCE)
            longbench = self._longbench_scores(target)
            method, link = target["scoring_version"], reference_grading.LONGBENCH_SOURCE
        elif self.suite_id in MMLU:
            method, link = "mmlu-pro-apix-reference-extractor", reference_grading.MMLU_PRO_SOURCE
        else:
            reviewed = self._review_answers(review)
            method, link = REVIEW_FORMAT, None

        rows = []
        for row in self.source["results"]:
            key = row["item_id"], row["repeat"]
            finish = _finish(row)
            old = (row.get("scoring") or {}).get("correct") if row["status"] == "ok" else None
            answer, candidate = None, None
            if row["status"] != "ok":
                outcome = "unscored_request"
            elif finish == "length":
                outcome, candidate = "truncated", False
            elif self.suite_id == LONGBENCH:
                score = longbench[key]
                answer, candidate = score["normalized_answer"], score["correct"]
                outcome = "parsed" if answer is not None else "unparsed"
            elif self.suite_id in MMLU:
                answer = reference_grading.mmlu_pro_answer(_visible(row))
                candidate = answer is not None and answer == self.tasks[key[0]]["scorer"]["expected"]
                outcome = "parsed" if answer is not None else "unparsed"
            elif finish != "stop":
                outcome = "incomplete"
            elif (response_id := self._response_id(row)) not in reviewed:
                outcome = "awaiting_review"
            else:
                answer = reviewed[response_id]
                candidate = answer is not None and answer == int(self.tasks[key[0]]["scorer"]["expected"])
                outcome = "reviewed" if answer is not None else "reviewed_no_answer"
            rows.append({"item_id": key[0], "repeat": key[1], "recorded_correct": old,
                         "candidate_correct": candidate, "candidate_answer": answer, "outcome": outcome,
                         "effective_finish_reason": finish if finish in cap.TERMINAL_FINISH_REASONS else None})

        paired = [row for row in rows if row["candidate_correct"] is not None and row["recorded_correct"] is not None]
        counts = dict(sorted(Counter(row["outcome"] for row in rows).items()))
        planned = len(self.source["protocol"]["selected_item_ids"]) * self.source["protocol"]["repeats"]
        report = {"format": "wattever-grading-comparison-v1", "source_id": self.source["id"],
                "source_digest": self.source_digest, "source_evaluation_key": self.source["evaluation_key"],
                "suite_id": self.suite_id, "method": method,
                "reference_source": link, "input": "saved visible answer with inline reasoning removed",
                "planned": planned, "observed": len(rows), "missing": planned - len(rows), "paired": len(paired),
                "recorded_correct_on_pairs": sum(row["recorded_correct"] for row in paired),
                "candidate_correct_on_pairs": sum(row["candidate_correct"] for row in paired),
                "wrong_to_right": sum(not row["recorded_correct"] and row["candidate_correct"] for row in paired),
                "right_to_wrong": sum(row["recorded_correct"] and not row["candidate_correct"] for row in paired),
                "outcomes": counts, "rows": rows}
        if self.suite_id == LONGBENCH:
            report["target_suite_digest"] = target["digest"]
        if review is not None:
            report["review_digest"] = identity.canonical_digest(review)
        return report

    def longbench_run(self):
        """Derive a standalone LongBench result with its own grading identity."""
        if self.suite_id != LONGBENCH:
            raise ValueError("Only the adopted LongBench reference grader can export a capability result.")
        target = cap.suite_manifest(LONGBENCH_REFERENCE)
        scores = self._longbench_scores(target)
        run = copy.deepcopy(self.source)
        run.pop("evaluation_set", None)
        run["suite"] = target
        run.update(suite_id=target["id"], suite_version=target["version"], suite_digest=target["digest"])
        run["protocol"].update(suite_digest=target["digest"], scoring_version=target["scoring_version"])
        run["evaluation_key"] = identity.canonical_digest({
            key: value for key, value in run["protocol"].items() if key != "repeats"})
        run["regrade"] = {"source_run_id": self.source["id"], "source_digest": self.source_digest,
                          "source_evaluation_key": self.source["evaluation_key"],
                          "source_scoring_version": self.source["protocol"]["scoring_version"],
                          "reference_source": reference_grading.LONGBENCH_SOURCE}
        run["id"] = "regrade-" + identity.canonical_digest([self.source_digest, target["digest"]])[:32]
        run["config"] = cap.endpoints.public_config(run.get("config") or {})
        run["config"]["suite_id"] = target["id"]
        for row in run["results"]:
            if row["status"] == "ok":
                row["scoring"] = scores[row["item_id"], row["repeat"]]
        run["summary"] = cap.aggregate(run["results"], run["protocol"]["selected_item_ids"], run["protocol"]["repeats"])
        cap.validate_import(run)
        return run

    def aime_run(self, review):
        """Derive a standalone AIME result from a complete blind extraction ledger."""
        if self.suite_id != AIME or self.source["status"] != "completed":
            raise ValueError("AIME review export requires a completed AIME capture.")
        answers = self._review_answers(review)
        run = copy.deepcopy(self.source)
        run.pop("evaluation_set", None)
        run["protocol"]["answer_review"] = REVIEW_FORMAT
        run["evaluation_key"] = identity.canonical_digest({
            key: value for key, value in run["protocol"].items() if key != "repeats"})
        review_digest = identity.canonical_digest(review)
        run["id"] = "regrade-" + identity.canonical_digest([self.source_digest, review_digest])[:32]
        run["regrade"] = {"source_run_id": self.source["id"], "source_digest": self.source_digest,
                          "source_evaluation_key": self.source["evaluation_key"], "review_digest": review_digest,
                          "method": REVIEW_FORMAT}
        run["config"] = cap.endpoints.public_config(run.get("config") or {})
        for row in run["results"]:
            if row["status"] != "ok":
                continue
            if _finish(row) == "stop":
                response_id = self._response_id(row)
                if response_id not in answers:
                    raise ValueError("AIME review export requires a decision for every normally finished answer.")
                row["reviewed_answer"] = answers[response_id]
                row["reviewed_response_digest"] = identity.canonical_digest(row["response"])
            row["scoring"] = cap.score_aime_review(self.tasks[row["item_id"]], row,
                                                  run["protocol"].get("completion_policy"))
        run["summary"] = cap.aggregate(run["results"], run["protocol"]["selected_item_ids"], run["protocol"]["repeats"])
        cap.validate_import(run)
        return run
