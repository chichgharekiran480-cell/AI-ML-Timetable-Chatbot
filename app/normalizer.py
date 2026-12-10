
import re
from rapidfuzz import fuzz


# Approved aliases and their standard forms
ALIASES = {
    "1 semester": ["1st sem", "1st semester", "first semester"],
    "2 semester": ["2nd sem", "2nd semester", "second semester"],
    "3 semester": ["3rd sem", "3rd semester", "third semester"],
    "4 semester": ["4th sem", "4th semester", "fourth semester"],
    "5 semester": ["5th sem", "5th semester", "fifth semester"],

    "java": ["java programming", "core java"],
    "python": ["python programming"],

    "machine learning": ["ml"],
    "artificial intelligence and machine learning": ["ai and ml"],

    "monday": ["mon"],
    "tuesday": ["tue"],
    "wednesday": ["wed"],
    "thursday": ["thu", "thur"],
    "friday": ["fri"],
    "saturday": ["sat"],
    "sunday": ["sun"],

    "computer lab": ["comp lab"],
    "room 101": ["r101"]
}


def get_alias_map():
    """Create a mapping of aliases to standard forms."""

    aliases = {}

    for canonical, variations in ALIASES.items():
        aliases[canonical] = canonical

        for alias in variations:
            aliases[alias] = canonical

    return aliases


def normalize_text(text: str) -> str:
    """
    Clean and standardize student questions.
    Public function used by other project modules.
    """

    if not isinstance(text, str):
        return ""

    text = text.lower().strip()
    text = text.replace("&", " and ")

    # Replace punctuation with spaces.
    text = re.sub(r"[^\w\s]", " ", text)

    # Remove extra spaces, tabs and newlines.
    text = re.sub(r"\s+", " ", text).strip()

    if not text:
        return ""

    text = apply_aliases(text)
    text = fuzzy_match(text)

    return text


def apply_aliases(text):
    """Apply exact aliases, matching longer phrases first."""

    aliases = get_alias_map()

    sorted_aliases = sorted(
        aliases.keys(),
        key=lambda item: (len(item.split()), len(item)),
        reverse=True
    )

    for alias in sorted_aliases:
        pattern = r"(?<!\w)" + re.escape(alias) + r"(?!\w)"
        text = re.sub(pattern, aliases[alias], text)

    return text


def fuzzy_match(text):
    """
    Correct spelling mistakes only when a close approved alias exists.
    Avoid changing unrelated words and numeric identifiers.
    """

    words = text.split()
    aliases = get_alias_map()

    alias_list = sorted(
        aliases.keys(),
        key=lambda item: len(item.split()),
        reverse=True
    )

    max_words = max(
        (len(alias.split()) for alias in alias_list),
        default=1
    )

    result = []
    index = 0

    while index < len(words):
        best_match = None
        matched_size = 0

        for size in range(min(max_words, len(words) - index), 0, -1):
            phrase = " ".join(words[index:index + size])

            # Preserve phrases containing numbers.
            if any(char.isdigit() for char in phrase):
                continue

            # Avoid fuzzy matching very short words.
            if len(phrase) < 5:
                continue

            best_score = 0
            current_match = None

            for alias in alias_list:

                if len(alias.split()) != size:
                    continue

                if any(char.isdigit() for char in alias):
                    continue

                # First character must match.
                if phrase[0] != alias[0]:
                    continue

                # Avoid large length differences.
                if abs(len(phrase) - len(alias)) > 1:
                    continue

                score = fuzz.ratio(phrase, alias)

                if score >= 90 and score > best_score:
                    best_score = score
                    current_match = aliases[alias]

            if current_match is not None:
                best_match = current_match
                matched_size = size
                break

        if best_match is not None:
            result.append(best_match)
            index += matched_size
        else:
            result.append(words[index])
            index += 1

    return " ".join(result)


def normalize_with_aliases(text: str) -> str:
    """Keep the existing helper function available."""

    return normalize_text(text)


if __name__ == "__main__":

    tests = [
        # Basic normalization
        ("WHO teaches Java??", "who teaches java"),
        ("HELLO WORLD", "hello world"),
        ("  show   my timetable  ", "show my timetable"),
        ("Where is Room 101?", "where is room 101"),
        ("show,\tBCA\n timetable", "show bca timetable"),
        ("C & Java", "c and java"),
        ("BCA 3rd sem", "bca 3 semester"),

        # Semester aliases
        ("3rd sem", "3 semester"),
        ("3rd semester", "3 semester"),
        ("third semester", "3 semester"),
        ("5th sem", "5 semester"),
        ("5th semester", "5 semester"),
        ("fifth semester", "5 semester"),
        ("1st sem", "1 semester"),
        ("first semester", "1 semester"),
        ("2nd sem", "2 semester"),
        ("second semester", "2 semester"),
        ("4th sem", "4 semester"),
        ("fourth semester", "4 semester"),
        ("BCA 5th sem", "bca 5 semester"),

        # Subject aliases and spelling mistakes
        ("Java Programming", "java"),
        ("Core Java", "java"),
        ("Python Programming", "python"),
        ("Pythn", "python"),
        ("fifth semster", "5 semester"),
        ("ML", "machine learning"),
        ("AI and ML", "artificial intelligence and machine learning"),

        # Multiple-word phrases
        ("Who teaches Java", "who teaches java"),
        ("show my computer lab", "show my computer lab"),

        # Day aliases
        ("Mon", "monday"),
        ("Tue", "tuesday"),
        ("Wed", "wednesday"),
        ("Thur", "thursday"),
        ("Fri", "friday"),

        # Room and lab identifiers
        ("Comp Lab", "computer lab"),
        ("R101", "room 101"),
        ("Room 102", "room 102"),
        ("Lab 2", "lab 2"),
        ("Room 201", "room 201"),

        # Unrelated words / false positives
        ("who teaches mathematics", "who teaches mathematics"),
        ("show my timetable", "show my timetable"),
        ("unrelated words", "unrelated words"),
        ("where is the library", "where is the library"),
        ("computer science", "computer science"),

        # Edge cases
        ("", ""),
        ("     ", ""),
        (None, ""),
        (123, ""),
        ([], "")
    ]

    passed = 0
    failed = 0

    print("NORMALIZER TEST REPORT")
    print("-" * 50)

    for original, expected in tests:
        actual = normalize_text(original)

        if actual == expected:
            passed += 1
            status = "PASS"
        else:
            failed += 1
            status = "FAIL"

        print("Input:   ", repr(original))
        print("Expected:", repr(expected))
        print("Actual:  ", repr(actual))
        print("Result:  ", status)
        print("-" * 50)

    print("\nFINAL RESULT")
    print("Total Tests:", len(tests))
    print("Passed:", passed)
    print("Failed:", failed)
