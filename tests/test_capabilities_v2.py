import copy
import json
import unittest

from wattever import capabilities as cap
from wattever import datasets, ifeval

V2 = cap.SCORING_VERSION_V2


def score(kind, expected, response, finish="stop", **extra):
    task = {"scorer": dict(kind=kind, expected=expected, **extra)}
    return cap.score_response(task, response, finish, V2)


class ScorerV2(unittest.TestCase):
    MC = dict(choices=list("ABCD"))

    def test_multiple_choice_accepts_common_final_formats(self):
        for text in ("ANSWER: B", "**ANSWER: B**", "Answer: **b**.", "answer: (B)", "Final answer: B",
                     "reasoning...\nANSWER: B\n", "\\boxed{B}", "ANSWER：B"):
            self.assertTrue(score("multiple_choice", "B", text, **self.MC)["correct"], text)

    def test_multiple_choice_rejects_ambiguous_or_missing_letters(self):
        for text in ("ANSWER: A or B", "ANSWER: B/C", "ANSWER: E", "Maybe B or C?", ""):
            result = score("multiple_choice", "B", text, **self.MC)
            self.assertFalse(result["correct"], text)
            self.assertEqual(result["reason"], "invalid_answer_format", text)
        self.assertEqual(score("multiple_choice", "B", "ANSWER: C", **self.MC)["reason"], "choice_mismatch")

    def test_direct_answer_shapes_are_accepted(self):
        for text in ("B", "(B)", "**B**", "**Answer**: B", "ANSWER: B. 0.268", "Answer: (B) 0.268", "The answer is B."):
            self.assertTrue(score("multiple_choice", "B", text, **self.MC)["correct"], text)

    def test_review_cases_for_letters(self):
        for text in ("ANSWER: <B>", "B. Paris", "(B) Paris", "Option B", 'The correct answer is "B"', "choice (B)",
                     "Answer: I believe the answer is B", "ANSWER: C\nWait, the answer is B",
                     "analysis ANSWER: A assistantfinalThe correct answer is (B)"):
            self.assertTrue(score("multiple_choice", "B", text, choices=list("ABCDEFGHIJ"))["correct"], text)
        for text in ("Answer: I believe it is hard", "The correct answer is a reduction", "The answer is B or C"):
            self.assertFalse(score("multiple_choice", "I", text, choices=list("ABCDEFGHIJ"))["correct"] and text.endswith("hard"), text)
            self.assertNotEqual(score("multiple_choice", "B", text, choices=list("ABCDEFGHIJ"))["normalized_answer"], "A", text)

    def test_review_cases_for_numbers(self):
        for text in ("\\boxed{\\textbf{204}}", "\\boxed{m+n=204}", "**Final Answer**\n$$204$$", "The answer is 204.", "so the answer is $204$."):
            self.assertTrue(score("numeric_final", "204", text)["correct"], text)

    def test_hedged_answers_are_not_credited(self):
        for text in ("ANSWER: B, C", "The correct answer is (B) or (C)", "The correct answer is B, C",
                     "I think the answer is B, but it could be C.", "ANSWER: B; C"):
            self.assertFalse(score("multiple_choice", "B", text, choices=list("ABCDEFGHIJ"))["correct"], text)
        for text in ("Answer: A good argument supports B", "The answer is a subtle one"):
            self.assertNotEqual(score("multiple_choice", "A", text, choices=list("ABCDEFGHIJ"))["normalized_answer"], "A", text)

    def test_harmony_analysis_without_final_is_not_graded(self):
        result = score("multiple_choice", "B", "<|channel|>analysis<|message|>ANSWER: B", **self.MC)
        self.assertEqual((result["correct"], result["reason"]), (False, "missing_visible_answer"))

    def test_truncated_ifeval_answers_follow_no_instruction(self):
        task = {"scorer": {"kind": "ifeval", "expected": "all_instructions_followed",
                           "instructions": [{"id": "punctuation:no_comma", "kwargs": {}}]}}
        result = cap.score_response(task, "no commas", "length", V2)
        self.assertEqual(result["ifeval"]["strict"], [False])
        self.assertFalse(result["ifeval"]["prompt_loose"])

    def test_last_answer_wins_and_leaked_reasoning_is_removed(self):
        result = score("multiple_choice", "B", "<think>ANSWER: A</think>\nANSWER: B", **self.MC)
        self.assertTrue(result["correct"])
        self.assertEqual(result["reasoning_leak"], "think_tag")
        unterminated = score("multiple_choice", "B", "<think>ANSWER: B and still thinking", **self.MC)
        self.assertFalse(unterminated["correct"])
        self.assertEqual(unterminated["reasoning_leak"], "unterminated_think")
        harmony = score("multiple_choice", "B", "<|channel|>analysis<|message|>ANSWER: A<|end|><|channel|>final<|message|>ANSWER: B", **self.MC)
        self.assertTrue(harmony["correct"])
        self.assertEqual(harmony["reasoning_leak"], "harmony_channel")

    def test_truncation_is_incorrect_even_with_matching_answer(self):
        result = score("multiple_choice", "B", "ANSWER: B", finish="length", **self.MC)
        self.assertFalse(result["correct"])
        self.assertEqual(result["reason"], "output_token_limit_reached")

    def test_numeric_final_formats(self):
        for text in ("#### 42.", "#### $42", "\\boxed{42}", "Final answer: **42**", "\\boxed{\\text{42}}."):
            self.assertTrue(score("numeric_final", "42", text)["correct"], text)
        self.assertTrue(score("numeric_final", "0.5", "#### .5")["correct"])
        self.assertFalse(score("numeric_final", "33", "\\boxed{3\\cdot11}")["correct"])
        self.assertFalse(score("numeric_final", "33", "\\boxed{33")["correct"])  # Unbalanced box is not guessed.
        self.assertEqual(score("numeric_final", "34", "\\boxed{33} wait \\boxed{34}")["normalized_answer"], "34")
        for text in ("\\boxed{\\$18}", "\\boxed{18 \\text{ dollars}}", "**Final Answer**: 18", "#### 18\nAnswer verified."):
            self.assertTrue(score("numeric_final", "18", text)["correct"], text)
        self.assertEqual(score("numeric_final", "20", "\\boxed{20}")["normalized_answer"], "20")

    def test_key_set_requires_all_and_only_expected_codes(self):
        expected = ["1234567", "7654321"]
        self.assertTrue(score("key_set", expected, "7654321, 1234567", token="digits7")["correct"])
        missing = score("key_set", expected, "1234567", token="digits7")
        self.assertEqual((missing["correct"], missing["reason"], missing["recall"]), (False, "missing_keys", 0.5))
        dumped = score("key_set", expected, "1234567 7654321 1111111", token="digits7")
        self.assertEqual((dumped["correct"], dumped["reason"]), (False, "extra_candidates"))
        self.assertFalse(score("key_set", ["1234567"], "12345678", token="digits7")["correct"])

    def test_v1_scoring_is_unchanged(self):
        task = {"scorer": {"kind": "multiple_choice", "expected": "B", "choices": list("ABCD")}}
        self.assertFalse(cap.score_response(task, "**ANSWER: B**", "stop")["correct"])
        self.assertEqual(cap.score_response(task, "ANSWER: B", "stop")["scoring_version"], cap.SCORING_VERSION)
        with self.assertRaises(ValueError):
            cap.score_response(task, "ANSWER: B", "stop", "unknown-version")


class IFEvalPort(unittest.TestCase):
    def check(self, instruction, kwargs, response):
        return ifeval.evaluate([{"id": instruction, "kwargs": kwargs}], response)

    def test_representative_checks(self):
        self.assertTrue(self.check("punctuation:no_comma", {}, "No commas here.")["prompt_strict"])
        self.assertFalse(self.check("punctuation:no_comma", {}, "One, two.")["prompt_strict"])
        self.assertTrue(self.check("length_constraints:number_words", {"num_words": 3, "relation": "at least"}, "one two three")["prompt_strict"])
        self.assertTrue(self.check("detectable_format:title", {}, "<<A Title>>\nbody")["prompt_strict"])
        self.assertTrue(self.check("startend:quotation", {}, '"quoted"')["prompt_strict"])
        self.assertTrue(self.check("change_case:english_lowercase", {}, "this is an english sentence in lowercase letters only.")["prompt_strict"])
        self.assertFalse(self.check("change_case:english_lowercase", {}, "This is not lowercase.")["prompt_strict"])
        self.assertTrue(self.check("language:response_language", {"language": "fr"}, "Ceci est une réponse entièrement en français.")["prompt_strict"])

    def test_loose_variants_strip_markdown_and_edge_lines(self):
        result = self.check("startend:quotation", {}, 'Sure:\n"quoted answer"')
        self.assertFalse(result["prompt_strict"])
        self.assertTrue(result["prompt_loose"])

    def test_empty_response_never_follows(self):
        self.assertFalse(self.check("punctuation:no_comma", {}, "   ")["prompt_strict"])

    def test_missing_arguments_are_rejected(self):
        with self.assertRaises(ValueError):
            ifeval.validate_instructions([{"id": "length_constraints:number_words", "kwargs": {"num_words": 5}}])
        with self.assertRaises(ValueError):
            ifeval.validate_instructions([{"id": "not:an_instruction", "kwargs": {}}])

    def test_scorer_reports_instruction_level_results(self):
        task = {"scorer": {"kind": "ifeval", "expected": "all_instructions_followed", "instructions": [
            {"id": "punctuation:no_comma", "kwargs": {}}, {"id": "startend:quotation", "kwargs": {}}]}}
        result = cap.score_response(task, '<think>a, b</think>"no commas"', "stop", V2)
        self.assertTrue(result["correct"])
        self.assertEqual(result["ifeval"]["strict"], [True, True])
        self.assertEqual(result["reasoning_leak"], "think_tag")


class BundledV2Suites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        datasets.register_bundled_suites()

    def test_suites_register_with_expected_sizes(self):
        sizes = {s["id"]: s["task_count"] for s in cap.list_suites()}
        self.assertEqual(sizes["ifeval-v2"], 541)
        self.assertEqual(sizes["mmlu-pro-direct-v2"], 12032)
        self.assertEqual(sizes["mmlu-pro-direct-balanced1400-v2"], 1400)
        self.assertEqual(sizes["longctx-retrieval-v2"], 60)
        self.assertEqual(sizes["aime-2025-2026-v2"], 60)
        self.assertEqual(sizes["longbench-v2-le64k-v2"], 191)
        lb = cap.suite_manifest("longbench-v2-le64k-v2")["tasks"][0]
        self.assertTrue(cap.score_response(lb, "The correct answer is (%s)" % lb["scorer"]["expected"], "stop", V2)["correct"])
        aime = cap.suite_manifest("aime-2025-2026-v2")["tasks"][0]
        self.assertTrue(cap.score_response(aime, "... so \\boxed{%03d}" % int(aime["scorer"]["expected"]), "stop", V2)["correct"])
        balanced = cap.suite_manifest("mmlu-pro-direct-balanced1400-v2")
        counts = {}
        for task in balanced["tasks"]:
            counts[task["category"]] = counts.get(task["category"], 0) + 1
        self.assertEqual(set(counts.values()), {100})

    def test_v2_suite_digests_are_pinned(self):
        golden = {
            "mmlu-pro-direct-v2": "892217b28aba22afd758fc61971ab22d448133b69b2ff37c5b7a5dfb1c7223a8",
            "mmlu-pro-direct-balanced1400-v2": "0a18497d4d421cc5669b9c6fde5745f2be85c1d33534e551116790889026394d",
            "ifeval-v2": "c8c7d6491ac5b2cb58b5364560072d305f5c0236b98aeccd595770cccb96bb5e",
            "longctx-retrieval-v2": "21f63b4df6fd610587e6dbe4e801a47912223de06e09b8877de2a56f8c987578",
            "aime-2025-2026-v2": "0b8127a56bd0374593ba5d6b27e366f4e1597a4cb51a8c8d7aed03b6bdaa4d99",
            "longbench-v2-le64k-v2": "e0397c5c12ae149da19b666681ed173c85b43a4bee50fac9eb4f3e8e718347ec",
            "bfcl-v4-ast600-v2": "a560a63ddbdd0737b9fea76b14ac42f34fab7ebe0f6ba1ede41dd9a5b303e611",
            "supergpqa-hard600-v2": "938b13a9477c1945f1ddca01abd929efac10b8dbfa65e3e3aafa2d2b2985ebd6"}
        for suite_id, digest in golden.items():
            self.assertEqual(cap.suite_manifest(suite_id)["digest"], digest, suite_id)

    def test_long_context_suite_is_deterministic(self):
        first = cap.suite_manifest("longctx-retrieval-v2")["digest"]
        again = cap.register_suite({k: v for k, v in dict(cap.suite_manifest("longctx-retrieval-v2"),
                                    tasks=datasets._longctx_tasks()).items() if k != "digest"}, register=False)
        self.assertEqual(first, again["digest"])
        for task in cap.suite_manifest("longctx-retrieval-v2")["tasks"]:
            for code in task["scorer"]["expected"]:
                self.assertEqual(task["prompt"].count(code), 1, task["id"])

    def test_import_rescoring_uses_the_suite_scoring_version(self):
        manifest = cap.suite_manifest("ifeval-v2")
        self.assertEqual(manifest["scoring_version"], V2)
        broken = copy.deepcopy(manifest)
        broken["scoring_version"] = "wattever-rule-scorers-v9"
        with self.assertRaises(ValueError):
            cap.register_suite({k: v for k, v in broken.items() if k != "digest"}, register=False)


if __name__ == "__main__":
    unittest.main()


class BfclAndSuperGpqa(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        datasets.register_bundled_suites()
        cls.bfcl = {t["id"]: t for t in cap.suite_manifest("bfcl-v4-ast600-v2")["tasks"]}

    def first(self, category):
        return next(t for t in self.bfcl.values() if t["category"] == category)

    def test_bfcl_suite_shape(self):
        counts = {}
        for task in self.bfcl.values():
            counts[task["category"]] = counts.get(task["category"], 0) + 1
            self.assertTrue(all(tool["type"] == "function" and "." not in tool["function"]["name"] for tool in task["tools"]))
        self.assertEqual(counts, {"simple_python": 100, "multiple": 100, "parallel": 100, "parallel_multiple": 100,
                                  "live_simple": 50, "live_multiple": 50, "irrelevance": 50, "live_irrelevance": 50})

    def test_bfcl_grading(self):
        task = self.bfcl["bfcl-simple-python-0"] if "bfcl-simple-python-0" in self.bfcl else self.first("simple_python")
        truth = task["scorer"]["expected"][0]
        name = list(truth)[0]
        args = {k: next(v for v in values if v != "") for k, values in truth[name].items() if any(v != "" for v in values)}
        good = [{"name": name.replace(".", "_"), "arguments": json.dumps(args)}]
        self.assertTrue(cap.score_response(task, "", "tool_calls", V2, good)["correct"])
        self.assertFalse(cap.score_response(task, "", "tool_calls", V2, good * 2)["correct"])
        self.assertFalse(cap.score_response(task, "I would call the function.", "stop", V2, [])["correct"])
        self.assertFalse(cap.score_response(task, "", "tool_calls", V2, [{"name": good[0]["name"], "arguments": "{not json"}])["correct"])
        irrelevant = self.first("irrelevance")
        self.assertTrue(cap.score_response(irrelevant, "None of these functions apply.", "stop", V2, [])["correct"])
        self.assertFalse(cap.score_response(irrelevant, "", "tool_calls", V2,
                                            [{"name": irrelevant["tools"][0]["function"]["name"], "arguments": "{}"}])["correct"])
        with self.assertRaises(ValueError):
            cap.score_response(task, "", "tool_calls", V2, [{"name": 1, "arguments": "{}"}])

    def test_bfcl_empty_visible_answer_is_not_a_format_failure(self):
        task = self.first("irrelevance")
        result = cap._score_completion(task, "", "stop", cap.COMPLETION_POLICY, V2, [])
        self.assertTrue(result["correct"])

    def test_supergpqa_prompt_and_grading(self):
        manifest = cap.suite_manifest("supergpqa-hard600-v2")
        self.assertEqual(len(manifest["tasks"]), 600)
        task = manifest["tasks"][0]
        self.assertTrue(task["prompt"].startswith("Answer the following multiple choice question."))
        self.assertIn("\nA) ", task["prompt"])
        letter = task["scorer"]["expected"]
        self.assertTrue(cap.score_response(task, "Some reasoning.\nAnswer: %s" % letter, "stop", V2)["correct"])
