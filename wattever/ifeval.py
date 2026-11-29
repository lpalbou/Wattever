"""IFEval verifiable-instruction checkers, ported for deterministic offline scoring.

Port of google-research `instruction_following_eval` (Apache-2.0), pinned at commit
e6890f85757dd84e27ca6df2dd30651dafad28e0 (instructions.py, instructions_util.py,
evaluation_lib.py). Check logic and constants follow that commit. Differences, all
because Wattever bundles no NLTK:

* `count_words` uses the same `\\w+` regular expression as NLTK's RegexpTokenizer there.
* `count_sentences` uses the official module's own `split_into_sentences` rule splitter
  instead of NLTK's Punkt model (affects `length_constraints:number_sentences`).
* `capital_word_frequency` tokenises words with a regular expression instead of NLTK's
  Treebank `word_tokenize` (hyphenated words still count as one word).
* Language detection uses vendored langdetect 1.0.9 with a fixed seed (0), so results
  are reproducible; upstream leaves langdetect unseeded.

No randomness is used: every instruction in the dataset supplies its arguments, and a
missing required argument is a manifest error rather than a random draw.
"""
import collections
import json
import re

from ._vendor.langdetect import DetectorFactory, LangDetectException, detect as _detect

DetectorFactory.seed = 0
_detect("warm up the profile factory once at import")  # Avoid lazy, unlocked initialisation in threads.
UPSTREAM_COMMIT = "e6890f85757dd84e27ca6df2dd30651dafad28e0"
PORT_VERSION = "ifeval-port-v1"
_COMPARISON = ("less than", "at least")
_CONSTRAINED = ("My answer is yes.", "My answer is no.", "My answer is maybe.")

_ALPHABETS = "([A-Za-z])"
_PREFIXES = "(Mr|St|Mrs|Ms|Dr)[.]"
_SUFFIXES = "(Inc|Ltd|Jr|Sr|Co)"
_STARTERS = r"(Mr|Mrs|Ms|Dr|Prof|Capt|Cpt|Lt|He\s|She\s|It\s|They\s|Their\s|Our\s|We\s|But\s|However\s|That\s|This\s|Wherever)"
_ACRONYMS = "([A-Z][.][A-Z][.](?:[A-Z][.])?)"
_WEBSITES = "[.](com|net|org|io|gov|edu|me)"
_DIGITS = "([0-9])"
_MULTIPLE_DOTS = r"\.{2,}"


def split_into_sentences(text):
    text = " " + text + "  "
    text = text.replace("\n", " ")
    text = re.sub(_PREFIXES, "\\1<prd>", text)
    text = re.sub(_WEBSITES, "<prd>\\1", text)
    text = re.sub(_DIGITS + "[.]" + _DIGITS, "\\1<prd>\\2", text)
    text = re.sub(_MULTIPLE_DOTS, lambda match: "<prd>" * len(match.group(0)) + "<stop>", text)
    if "Ph.D" in text:
        text = text.replace("Ph.D.", "Ph<prd>D<prd>")
    text = re.sub(r"\s" + _ALPHABETS + "[.] ", " \\1<prd> ", text)
    text = re.sub(_ACRONYMS + " " + _STARTERS, "\\1<stop> \\2", text)
    text = re.sub(_ALPHABETS + "[.]" + _ALPHABETS + "[.]" + _ALPHABETS + "[.]", "\\1<prd>\\2<prd>\\3<prd>", text)
    text = re.sub(_ALPHABETS + "[.]" + _ALPHABETS + "[.]", "\\1<prd>\\2<prd>", text)
    text = re.sub(" " + _SUFFIXES + "[.] " + _STARTERS, " \\1<stop> \\2", text)
    text = re.sub(" " + _SUFFIXES + "[.]", " \\1<prd>", text)
    text = re.sub(" " + _ALPHABETS + "[.]", " \\1<prd>", text)
    if "”" in text:
        text = text.replace(".”", "”.")
    if '"' in text:
        text = text.replace('."', '".')
    if "!" in text:
        text = text.replace('!"', '"!')
    if "?" in text:
        text = text.replace('?"', '"?')
    text = text.replace(".", ".<stop>").replace("?", "?<stop>").replace("!", "!<stop>")
    text = text.replace("<prd>", ".")
    sentences = [s.strip() for s in text.split("<stop>")]
    if sentences and not sentences[-1]:
        sentences = sentences[:-1]
    return sentences


def count_words(text):
    return len(re.findall(r"\w+", text))


def count_sentences(text):
    return len([s for s in split_into_sentences(text) if s])


def _language(text):
    try:
        return _detect(text)
    except LangDetectException:
        return None  # Upstream counts an undetectable language as followed.


def _compare(count, relation, threshold):
    if relation == _COMPARISON[0]:
        return count < threshold
    if relation == _COMPARISON[1]:
        return count >= threshold
    raise ValueError("Unsupported comparison relation.")


def _strip_or(value):
    return value.strip() if isinstance(value, str) else value


def _need(kwargs, *names):
    for name in names:
        if kwargs.get(name) is None:
            raise ValueError("IFEval argument %s is required." % name)


def _check(instruction_id, kwargs, value, prompt):
    k = kwargs
    if instruction_id == "keywords:existence":
        _need(k, "keywords")
        return all(re.search(keyword, value, flags=re.IGNORECASE) for keyword in sorted(k["keywords"]))
    if instruction_id == "keywords:frequency":
        _need(k, "keyword", "frequency", "relation")
        return _compare(len(re.findall(k["keyword"].strip(), value, flags=re.IGNORECASE)), k["relation"], k["frequency"])
    if instruction_id == "keywords:forbidden_words":
        _need(k, "forbidden_words")
        return not any(re.search(r"\b" + word + r"\b", value, flags=re.IGNORECASE) for word in sorted(set(k["forbidden_words"])))
    if instruction_id == "keywords:letter_frequency":
        _need(k, "letter", "let_frequency", "let_relation")
        letter = k["letter"].strip().lower()
        return _compare(collections.Counter(value.lower())[letter], k["let_relation"], k["let_frequency"])
    if instruction_id == "language:response_language":
        _need(k, "language")
        detected = _language(value)
        return True if detected is None else detected == k["language"]
    if instruction_id == "length_constraints:number_sentences":
        _need(k, "num_sentences", "relation")
        return _compare(count_sentences(value), k["relation"], k["num_sentences"])
    if instruction_id == "length_constraints:number_paragraphs":
        _need(k, "num_paragraphs")
        paragraphs = re.split(r"\s?\*\*\*\s?", value)
        count = len(paragraphs)
        for index, paragraph in enumerate(paragraphs):
            if not paragraph.strip():
                if index == 0 or index == len(paragraphs) - 1:
                    count -= 1
                else:
                    return False
        return count == k["num_paragraphs"]
    if instruction_id == "length_constraints:number_words":
        _need(k, "num_words", "relation")
        return _compare(count_words(value), k["relation"], k["num_words"])
    if instruction_id == "length_constraints:nth_paragraph_first_word":
        _need(k, "num_paragraphs", "nth_paragraph", "first_word")
        paragraphs = re.split(r"\n\n", value)
        count = sum(1 for paragraph in paragraphs if paragraph.strip())
        nth = k["nth_paragraph"]
        if nth > count:
            return False
        paragraph = paragraphs[nth - 1].strip()
        if not paragraph:
            return False
        word = paragraph.split()[0].strip().lstrip("'").lstrip('"')
        first = ""
        for letter in word:
            if letter in {".", ",", "?", "!", "'", '"'}:
                break
            first += letter.lower()
        return count == k["num_paragraphs"] and first == k["first_word"].lower()
    if instruction_id == "detectable_content:number_placeholders":
        _need(k, "num_placeholders")
        return len(re.findall(r"\[.*?\]", value)) >= k["num_placeholders"]
    if instruction_id == "detectable_content:postscript":
        _need(k, "postscript_marker")
        marker = k["postscript_marker"].strip()
        lowered = value.lower()
        if marker == "P.P.S":
            pattern = r"\s*p\.\s?p\.\s?s.*$"
        elif marker == "P.S.":
            pattern = r"\s*p\.\s?s\..*$"
        else:
            pattern = r"\s*" + marker.lower() + r".*$"
        return bool(re.findall(pattern, lowered, flags=re.MULTILINE))
    if instruction_id == "detectable_format:number_bullet_lists":
        _need(k, "num_bullets")
        stars = re.findall(r"^\s*\*[^\*].*$", value, flags=re.MULTILINE)
        dashes = re.findall(r"^\s*-.*$", value, flags=re.MULTILINE)
        return len(stars) + len(dashes) == k["num_bullets"]
    if instruction_id == "detectable_format:constrained_response":
        stripped = value.strip()
        return any(option in stripped for option in _CONSTRAINED)
    if instruction_id == "detectable_format:number_highlighted_sections":
        _need(k, "num_highlights")
        count = sum(1 for h in re.findall(r"\*[^\n\*]*\*", value) if h.strip("*").strip())
        for h in re.findall(r"\*\*[^\n\*]*\*\*", value):
            inner = h[2:] if h.startswith("**") else h
            inner = inner[:-2] if inner.endswith("**") else inner
            if inner.strip():
                count += 1
        return count >= k["num_highlights"]
    if instruction_id == "detectable_format:multiple_sections":
        _need(k, "section_spliter", "num_sections")
        splitter = k["section_spliter"].strip()
        return len(re.split(r"\s?" + splitter + r"\s?\d+\s?", value)) - 1 >= k["num_sections"]
    if instruction_id == "detectable_format:json_format":
        stripped = value.strip()
        for prefix in ("```json", "```Json", "```JSON", "```"):
            if stripped.startswith(prefix):
                stripped = stripped[len(prefix):]
                break
        if stripped.endswith("```"):
            stripped = stripped[:-3]
        try:
            json.loads(stripped.strip())
        except ValueError:
            return False
        return True
    if instruction_id == "detectable_format:title":
        return any(title.lstrip("<").rstrip(">").strip() for title in re.findall(r"<<[^\n]+>>", value))
    if instruction_id == "combination:two_responses":
        responses = value.split("******")
        valid = []
        for index, response in enumerate(responses):
            if not response.strip():
                if index != 0 and index != len(responses) - 1:
                    return False
            else:
                valid.append(response)
        return len(valid) == 2 and valid[0].strip() != valid[1].strip()
    if instruction_id == "combination:repeat_prompt":
        _need(k, "prompt_to_repeat")
        return value.strip().lower().startswith(k["prompt_to_repeat"].strip().lower())
    if instruction_id == "startend:end_checker":
        _need(k, "end_phrase")
        return value.strip().strip('"').lower().endswith(k["end_phrase"].strip().lower())
    if instruction_id == "startend:quotation":
        stripped = value.strip()
        return len(stripped) > 1 and stripped[0] == '"' and stripped[-1] == '"'
    if instruction_id == "change_case:capital_word_frequency":
        _need(k, "capital_frequency", "capital_relation")
        words = re.findall(r"\w+(?:[-'’]\w+)*", value)
        return _compare(sum(1 for word in words if word.isupper()), k["capital_relation"], k["capital_frequency"])
    if instruction_id == "change_case:english_capital":
        detected = _language(value)
        return True if detected is None else value.isupper() and detected == "en"
    if instruction_id == "change_case:english_lowercase":
        detected = _language(value)
        return True if detected is None else value.islower() and detected == "en"
    if instruction_id == "punctuation:no_comma":
        return not re.search(r"\,", value)
    raise ValueError("Unsupported IFEval instruction %s." % instruction_id)


SUPPORTED = (
    "keywords:existence", "keywords:frequency", "keywords:forbidden_words", "keywords:letter_frequency",
    "language:response_language", "length_constraints:number_sentences", "length_constraints:number_paragraphs",
    "length_constraints:number_words", "length_constraints:nth_paragraph_first_word",
    "detectable_content:number_placeholders", "detectable_content:postscript", "detectable_format:number_bullet_lists",
    "detectable_format:constrained_response", "detectable_format:number_highlighted_sections",
    "detectable_format:multiple_sections", "detectable_format:json_format", "detectable_format:title",
    "combination:two_responses", "combination:repeat_prompt", "startend:end_checker", "startend:quotation",
    "change_case:capital_word_frequency", "change_case:english_capital", "change_case:english_lowercase",
    "punctuation:no_comma")


def _loose_variants(response):
    lines = response.split("\n")
    first, last, both = "\n".join(lines[1:]).strip(), "\n".join(lines[:-1]).strip(), "\n".join(lines[1:-1]).strip()
    return [response, response.replace("*", ""), first, last, both,
            first.replace("*", ""), last.replace("*", ""), both.replace("*", "")]


def evaluate(instructions, response, prompt=None):
    """Return official strict and loose results for one prompt's instruction list."""
    strict, loose = [], []
    variants = _loose_variants(response)
    for item in instructions:
        instruction_id, kwargs = item["id"], item.get("kwargs") or {}
        strict.append(bool(response.strip()) and bool(_check(instruction_id, kwargs, response, prompt)))
        loose.append(any(candidate.strip() and _check(instruction_id, kwargs, candidate, prompt) for candidate in variants))
    return {"strict": strict, "loose": loose, "prompt_strict": all(strict), "prompt_loose": all(loose)}


def validate_instructions(instructions):
    if not isinstance(instructions, list) or not 1 <= len(instructions) <= 10:
        raise ValueError("IFEval tasks need 1..10 instructions.")
    for item in instructions:
        if not isinstance(item, dict) or set(item) - {"id", "kwargs"} or item.get("id") not in SUPPORTED:
            raise ValueError("Unsupported IFEval instruction.")
        kwargs = item.get("kwargs") or {}
        if not isinstance(kwargs, dict) or len(kwargs) > 10:
            raise ValueError("IFEval arguments must be an object.")
        for key, value in kwargs.items():
            if not isinstance(key, str) or not re.fullmatch(r"[a-z_]{1,40}", key):
                raise ValueError("Invalid IFEval argument name.")
            if isinstance(value, list):
                if len(value) > 20 or any(not isinstance(v, str) or len(v) > 200 for v in value):
                    raise ValueError("Invalid IFEval list argument.")
            elif not (value is None or type(value) is int or isinstance(value, str) and len(value) <= 3000):
                raise ValueError("Invalid IFEval argument value.")
        for name in ("keywords", "keyword", "forbidden_words", "postscript_marker", "section_spliter"):
            values = kwargs.get(name)
            for text in values if isinstance(values, list) else [values] if values is not None else []:
                # These arguments become regular expressions upstream; allow plain words only.
                if not isinstance(text, str) or not re.fullmatch(r"[\w '’.-]{1,100}", text):
                    raise ValueError("IFEval keyword arguments must be plain words.")
        _check(item["id"], kwargs, "probe", None)  # Missing required arguments fail at registration.
