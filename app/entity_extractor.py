"""Rule-based entity extractor for the AMsa Offline Timetable Chatbot.

Public interface (kept unchanged for Student 6):
    extract_entities(text, known_values=None) -> dict

known_values is normally built from the timetable/database layer, for example:
    {
        "faculty": ["Neha Kapoor", ...],
        "subjects": ["Machine Learning", ...],
        "courses": ["BCA", ...],
        "semesters": ["1", "2", ...],
        "sections": ["A", "B", "C"],
        "days": ["Monday", ...],
        "rooms": ["Room 201", ...],
        "session_types": ["lecture", "tutorial", "lab"]
    }

The returned dictionary contains the ten timetable CSV fields plus "ambiguous".
Missing or uncertain values are None; ambiguous candidates are reported rather
than guessed.
"""

import re
from app.fuzzy_matcher import match_entity

ENTITY_KEYS = (
    "faculty",
    "subject",
    "course",
    "semester",
    "section",
    "day",
    "start_time",
    "end_time",
    "room",
    "session_type",
)

_VALUE_KEYS = {
    "faculty": ("faculty", "faculties"),
    "subject": ("subject", "subjects"),
    "course": ("course", "courses"),
    "semester": ("semester", "semesters"),
    "section": ("section", "sections"),
    "day": ("day", "days"),
    "room": ("room", "rooms"),
    "session_type": ("session_type", "session_types"),
    "start_time": ("start_time", "start_times"),
    "end_time": ("end_time", "end_times"),
}

_DAYS = (
    "Monday", "Tuesday", "Wednesday", "Thursday",
    "Friday", "Saturday", "Sunday",
)
_DAY_ALIASES = {
    "mon": "Monday", "tue": "Tuesday", "tues": "Tuesday",
    "wed": "Wednesday", "thu": "Thursday", "thur": "Thursday",
    "thurs": "Thursday", "fri": "Friday", "sat": "Saturday",
    "sun": "Sunday",
}
_SEMESTER_WORDS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4,
    "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8,
    "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12,
}
_ROMAN_SEMESTERS = {
    "i": 1, "ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6,
    "vii": 7, "viii": 8, "ix": 9, "x": 10, "xi": 11, "xii": 12,
}


def _clean_values(values):
    """Return unique, non-empty strings, preserving their original spelling."""
    if isinstance(values, str):
        values = [values]
    if not isinstance(values, (list, tuple, set)):
        return []

    cleaned = []
    seen = set()
    for value in values:
        if value is None:
            continue
        value = str(value).strip()
        key = value.casefold()
        if value and key not in seen:
            cleaned.append(value)
            seen.add(key)
    return cleaned


def _get_values(known_values, entity):
    """Read known vocabulary using either singular or plural column names."""
    if not isinstance(known_values, dict):
        return []
    for key in _VALUE_KEYS.get(entity, (entity,)):
        if key in known_values:
            return _clean_values(known_values[key])
    return []


def _phrase_pattern(value):
    """Match a whole phrase, ignoring case and allowing flexible whitespace."""
    parts = re.split(r"\s+", value.strip())
    phrase = r"\s+".join(re.escape(part) for part in parts)
    return re.compile(r"(?<!\w)" + phrase + r"(?!\w)", re.IGNORECASE)


def _match_known_value(text, values):
    """Return one unique value, or None plus candidates when ambiguous."""
    found = []
    for value in values:
        for match in _phrase_pattern(value).finditer(text):
            found.append((match.start(), match.end(), value))

    if not found:
        return None, []

    # Remove a shorter match only when it is contained in a longer match.
    best = []
    for start, end, value in found:
        is_contained = any(
            other_start <= start and other_end >= end
            and (other_end - other_start) > (end - start)
            for other_start, other_end, _ in found
        )
        if not is_contained:
            best.append((start, end, value))

    # Keep distinct values in the order they appear in the question.
    candidates = []
    seen = set()
    for _, _, value in sorted(best, key=lambda item: item[0]):
        key = value.casefold()
        if key not in seen:
            candidates.append(value)
            seen.add(key)

    if len(candidates) == 1:
        return candidates[0], candidates
    return None, candidates


def _semester_number(token):
    """Convert a numeric, ordinal, word, or Roman semester token to a number."""
    token = token.strip().casefold()
    ordinal_match = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)", token)
    if token.isdigit():
        number = int(token)
    elif ordinal_match:
        number = int(ordinal_match.group(1))
    elif token in _SEMESTER_WORDS:
        number = _SEMESTER_WORDS[token]
    elif token in _ROMAN_SEMESTERS:
        number = _ROMAN_SEMESTERS[token]
    else:
        return None

    return str(number) if 1 <= number <= 12 else None


def _extract_semester(text, known_values=None):
    """Extract an explicitly labelled semester and normalize it to '1'...'12'."""
    ordinal_number = r"\d{1,2}(?:st|nd|rd|th)?"
    word_number = "|".join(_SEMESTER_WORDS)
    roman_number = "|".join(_ROMAN_SEMESTERS)

    patterns = [
        re.compile(
            r"\b(?:semester|sem)\s*[-:]?\s*(" + ordinal_number + r")\b", re.I
        ),
        re.compile(
            r"\b(" + ordinal_number + r")\s*(?:semester|sem)\b", re.I
        ),
        re.compile(
            r"\b(?:semester|sem)\s+(" + word_number + r")\b", re.I
        ),
        re.compile(
            r"\b(" + word_number + r")\s+(?:semester|sem)\b", re.I
        ),
        re.compile(
            r"\b(?:semester|sem)\s+(" + roman_number + r")\b", re.I
        ),
        re.compile(
            r"\b(" + roman_number + r")\s+(?:semester|sem)\b", re.I
        ),
    ]

    found = []
    for pattern in patterns:
        for match in pattern.finditer(text):
            number = _semester_number(match.group(1))
            if number and number not in found:
                found.append(number)

    allowed = _get_values(known_values, "semester")
    if allowed:
        allowed_numbers = {
            _semester_number(value) for value in allowed
            if _semester_number(value) is not None
        }
        found = [value for value in found if value in allowed_numbers]

    if len(found) == 1:
        return found[0], found
    return None, found


def _extract_day(text, known_values=None):
    """Extract a full weekday or common short form; return the CSV day spelling."""
    values = _get_values(known_values, "day") or list(_DAYS)
    canonical = {value.casefold(): value for value in values}

    candidates = []
    for full_day in _DAYS:
        if full_day.casefold() in canonical:
            candidates.append((full_day, canonical[full_day.casefold()]))
    for short_day, full_day in _DAY_ALIASES.items():
        if full_day.casefold() in canonical:
            candidates.append((short_day, canonical[full_day.casefold()]))

    found = []
    seen = set()
    for token, output_value in candidates:
        if _phrase_pattern(token).search(text):
            key = output_value.casefold()
            if key not in seen:
                found.append(output_value)
                seen.add(key)

    if len(found) == 1:
        return found[0], found
    return None, found


def _parse_time(value):
    """Validate and normalize a 12-hour time to the CSV style, e.g. '9:00 AM'."""
    value = re.sub(r"\s+", " ", value.strip().upper())
    match = re.fullmatch(r"(0?[1-9]|1[0-2])(?::([0-5]\d))?\s*(AM|PM)", value)
    if not match:
        return None

    hour = int(match.group(1))
    minute = match.group(2) or "00"
    return f"{hour}:{minute} {match.group(3)}"


def _time_minutes(value):
    """Convert a normalized AM/PM time to minutes after midnight."""
    match = re.fullmatch(r"(\d{1,2}):(\d{2}) (AM|PM)", value)
    if not match:
        return None
    hour = int(match.group(1)) % 12
    if match.group(3) == "PM":
        hour += 12
    return hour * 60 + int(match.group(2))


def _extract_times(text, result, ambiguous, known_values=None):
    """Set start/end only for a valid, explicitly stated time range."""
    time_token = r"(?:0?[1-9]|1[0-2])(?::[0-5]\d)?\s*(?:AM|PM)"
    patterns = [
        re.compile(
            r"\bfrom\s+(" + time_token + r")\s+(?:to|until|till|-)\s+("
            + time_token + r")\b", re.I
        ),
        re.compile(
            r"\bbetween\s+(" + time_token + r")\s+and\s+("
            + time_token + r")\b", re.I
        ),
        re.compile(
            r"\b(" + time_token + r")\s*(?:-|to)\s*("
            + time_token + r")\b", re.I
        ),
    ]

    for pattern in patterns:
        match = pattern.search(text)
        if not match:
            continue

        start = _parse_time(match.group(1))
        end = _parse_time(match.group(2))
        if not start or not end:
            continue

        # A timetable class must finish after it starts.
        if _time_minutes(end) <= _time_minutes(start):
            ambiguous.append({"entity": "time", "matches": [start, end]})
            return

        # If the database supplied time vocabularies, reject values not in them.
        known_starts = _get_values(known_values, "start_time")
        known_ends = _get_values(known_values, "end_time")
        if known_starts and start.casefold() not in {
            item.casefold() for item in known_starts
        }:
            ambiguous.append({"entity": "start_time", "matches": [start]})
            return
        if known_ends and end.casefold() not in {
            item.casefold() for item in known_ends
        }:
            ambiguous.append({"entity": "end_time", "matches": [end]})
            return

        result["start_time"] = start
        result["end_time"] = end
        return

    # A lone time has no reliable start/end meaning.
    single_pattern = re.compile(r"\b" + time_token + r"\b", re.I)
    single_times = []
    for match in single_pattern.finditer(text):
        parsed = _parse_time(match.group(0))
        if parsed and parsed not in single_times:
            single_times.append(parsed)
    if single_times:
        ambiguous.append({"entity": "time", "matches": single_times})



def extract_entities(text, known_values=None):
    """Extract timetable entities from a question."""

    result = {key: None for key in ENTITY_KEYS}
    result["ambiguous"] = []

    if not isinstance(text, str) or not text.strip():
        return result

    question = text.strip()
    ambiguous = result["ambiguous"]

    # Match timetable entities using exact and fuzzy matching.
    for entity in (
        "faculty", "subject", "course", "section", "room", "session_type"
    ):
        values = _get_values(known_values, entity)

        # First, try exact matching.
        value, matches = _match_known_value(question, values)

        if value is not None:
            result[entity] = value

        elif len(matches) > 1:
            ambiguous.append({
                "entity": entity,
                "matches": matches
            })

        else:
            # If exact matching fails, try fuzzy matching.
            fuzzy_result = match_entity(question, values)

            if fuzzy_result["status"] == "fuzzy":
                result[entity] = fuzzy_result["match"]

            elif fuzzy_result["status"] == "ambiguous":
                ambiguous.append({
                    "entity": entity,
                    "matches": fuzzy_result["candidates"]
                })

    # Extract semester.
    semester, semester_matches = _extract_semester(
        question, known_values
    )
    result["semester"] = semester

    if len(semester_matches) > 1:
        ambiguous.append({
            "entity": "semester",
            "matches": semester_matches
        })

    # Extract day.
    day, day_matches = _extract_day(question, known_values)
    result["day"] = day

    if len(day_matches) > 1:
        ambiguous.append({
            "entity": "day",
            "matches": day_matches
        })

    # Extract start and end time.
    _extract_times(question, result, ambiguous, known_values)

    return result
