"""Pinned answer extractors used to replay archived benchmark responses."""

import re


LONGBENCH_REVISION = "2e00731f8d0bff23dc4325161044d0ed8af94c1e"
LONGBENCH_SOURCE = f"https://github.com/THUDM/LongBench/blob/{LONGBENCH_REVISION}/pred.py"
MMLU_PRO_REVISION = "f418b116db00b065c2aea046518d8fcf74d39872"
MMLU_PRO_SOURCE = f"https://github.com/TIGER-AI-Lab/MMLU-Pro/blob/{MMLU_PRO_REVISION}/evaluate_from_apiX.py"


def longbench_answer(response):
    """Match upstream's case sensitivity, first-match rule and syntax precedence."""
    sections = response.replace("*", "").split("The correct answer is ")[1:]
    for section in sections:
        if len(section) >= 3 and section[0] == "(" and section[1] in "ABCD" and section[2] == ")":
            return section[1]
    for section in sections:
        if section and section[0] in "ABCD":
            return section[0]
    return None


# evaluate_from_apiX.py takes the last match of the first successful pattern.
_MMLU_PATTERNS = tuple(map(re.compile, (r"answer is \(?([A-J])\)?", r"[aA]nswer:\s*([A-J])", r"\b[A-J]\b")))


def mmlu_pro_answer(response):
    for pattern in _MMLU_PATTERNS:
        matches = pattern.findall(response)
        if matches:
            return matches[-1]
    return None
