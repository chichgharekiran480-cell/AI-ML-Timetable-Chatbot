import re
from difflib import SequenceMatcher
from math import isfinite


# Similarity settings
DEFAULT_THRESHOLD = 85.0
AMBIGUITY_MARGIN = 3.0

# Avoid fuzzy correction of very short inputs.
MIN_FUZZY_LENGTH = 5


# Use RapidFuzz if installed.
# Otherwise use Python's built-in local matching.
try:
    from rapidfuzz import fuzz

    def similarity_score(first, second):
        return float(fuzz.WRatio(first, second))

except ImportError:

    def similarity_score(first, second):
        normal_score = SequenceMatcher(
            None, first, second
        ).ratio() * 100

        first_words = " ".join(sorted(first.split()))
        second_words = " ".join(sorted(second.split()))

        sorted_score = SequenceMatcher(
            None, first_words, second_words
        ).ratio() * 100

        return max(normal_score, sorted_score)


def clean_text(text: str) -> str:
    """
    Normalize text for matching.
    Ignore case, punctuation and extra spaces.
    """

    text = text.casefold()

    text = re.sub(r"[^\w\s]", " ", text)

    text = re.sub(r"\s+", " ", text)

    return text.strip()


def _result(status, match=None, score=None, candidates=None):
    """Create a consistent result dictionary."""

    return {
        "status": status,
        "match": match,
        "score": score,
        "candidates": candidates if candidates is not None else []
    }


def match_entity(
    value: str,
    candidates: list[str],
    threshold: float = DEFAULT_THRESHOLD
) -> dict:
    """
    Match user input against known values.

    Returns:
        status: exact, fuzzy, no_match or ambiguous
        match: matched canonical value or None
        score: similarity score or None
        candidates: matching candidate list
    """

    # Validate threshold
    if (
        isinstance(threshold, bool)
        or not isinstance(threshold, (int, float))
        or not isfinite(threshold)
        or not 0 <= threshold <= 100
    ):
        raise ValueError("Threshold must be between 0 and 100.")

    # Validate user input
    if not isinstance(value, str) or not value.strip():
        return _result("no_match")

    cleaned_input = clean_text(value)

    if not cleaned_input:
        return _result("no_match")

    # Validate candidate list
    if not isinstance(candidates, (list, tuple)):
        return _result("no_match")

    # Remove empty and invalid candidates.
    # Keep original spelling and order.
    valid_candidates = []
    seen = set()

    for candidate in candidates:

        if not isinstance(candidate, str):
            continue

        candidate = candidate.strip()

        if not candidate:
            continue

        normalized = clean_text(candidate)

        if normalized and normalized not in seen:
            valid_candidates.append(candidate)
            seen.add(normalized)

    if not valid_candidates:
        return _result("no_match")

    # STEP 1: Exact normalized matching
    exact_matches = [
        candidate
        for candidate in valid_candidates
        if clean_text(candidate) == cleaned_input
    ]

    if len(exact_matches) == 1:
        return _result(
            "exact",
            match=exact_matches[0],
            score=100.0,
            candidates=exact_matches
        )

    if len(exact_matches) > 1:
        return _result(
            "ambiguous",
            candidates=exact_matches
        )

    # STEP 2: Protect short inputs
    if len(cleaned_input) < MIN_FUZZY_LENGTH:
        return _result("no_match")

    # STEP 3: Calculate similarity scores
    scored_candidates = []

    for candidate in valid_candidates:

        normalized_candidate = clean_text(candidate)

        score = similarity_score(
            cleaned_input,
            normalized_candidate
        )

        scored_candidates.append((score, candidate))

    # STEP 4: Sort scores deterministically
    scored_candidates.sort(
        key=lambda item: -item[0]
    )

    best_score, best_candidate = scored_candidates[0]

    # STEP 5: Check threshold
    if best_score < threshold:
        return _result(
            "no_match",
            score=round(best_score, 2)
        )

    # STEP 6: Check ambiguity
    close_candidates = [
        candidate
        for score, candidate in scored_candidates
        if best_score - score <= AMBIGUITY_MARGIN
    ]

    if len(close_candidates) > 1:
        return _result(
            "ambiguous",
            candidates=close_candidates
        )

    # STEP 7: Return fuzzy match
    return _result(
        "fuzzy",
        match=best_candidate,
        score=round(best_score, 2),
        candidates=[best_candidate]
    )


if __name__ == "__main__":

    subjects = [
        "Python Programming",
        "Java Programming",
        "Database Management Systems",
        "Machine Learning"
    ]

    test_input = "Pythn Programming"

    result = match_entity(test_input, subjects)

    print("User Input:", test_input)
    print("Result:", result)
