import logging
import re
import sqlite3
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database import get_distinct_values, search_timetable
from app.normalizer import normalize_text
from app.entity_extractor import extract_entities
from app.intent_classifier import IntentClassifier, get_training_data

MODEL_DIR = PROJECT_ROOT / "models"
LOG_DIR = PROJECT_ROOT / "logs"
CONFIDENCE_THRESHOLD = 0.50
MAX_RESULTS = 10

FILTER_FIELDS = ["faculty", "subject", "course", "semester", "section", "day", "room", "session_type"]

REQUIRED_ENTITIES = {
    "FACULTY_BY_SUBJECT": ["subject"],
    "SUBJECT_TIMING": ["subject"],
    "SUBJECTS_BY_FACULTY": ["faculty"],
    "FACULTY_SCHEDULE": ["faculty"],
    "FACULTY_BY_CLASS": ["course", "semester"],
    "ROOM_BY_CLASS": ["course", "semester"],
    "CLASS_BY_ROOM": ["room"],
    "ROOM_SCHEDULE": ["room"],
    "DAY_SCHEDULE": ["day"],
    "CLASS_SCHEDULE": ["course", "semester"],
}

ML_INTENTS = {
    "faculty_by_subject": "FACULTY_BY_SUBJECT",
    "timetable_by_day": "DAY_SCHEDULE",
    "subject_timing": "SUBJECT_TIMING",
    "room_by_class": "ROOM_BY_CLASS",
    "class_by_room": "CLASS_BY_ROOM",
    "faculty_schedule": "FACULTY_SCHEDULE",
}

LOW_CONFIDENCE_MSG = ("I'm not confident enough to answer that. Please provide a faculty, "
                      "subject, class/semester, room/lab, day, or time.")
NOT_FOUND_MSG = ("I could not find a matching timetable record. Please check the class, "
                 "subject, faculty, room/lab, day or time.")

LOG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=str(LOG_DIR / "chatbot.log"),
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


def to_minutes(time_text):
    if not isinstance(time_text, str):
        return None

    match = re.fullmatch(r"\s*(\d{1,2})(?::(\d{2}))?\s*(AM|PM)\s*", time_text, re.I)
    if not match:
        return None

    hour, minute, period = match.groups()
    hour = int(hour)
    minute = int(minute) if minute else 0

    if not 1 <= hour <= 12 or not 0 <= minute <= 59:
        return None

    hour = hour % 12 + (12 if period.upper() == "PM" else 0)
    return hour * 60 + minute


class TimetableChatbot:
    def __init__(self):
        self.known_values = {col: get_distinct_values(col) for col in FILTER_FIELDS}
        if not self.known_values["day"]:
            raise RuntimeError("Timetable database is empty. Please import the CSV first.")

        self.classifier = IntentClassifier(MODEL_DIR)
        try:
            self.classifier.load()
        except FileNotFoundError:
            questions, labels = get_training_data()
            self.classifier.train(questions, labels)

    def _extract(self, question, normalized):
        entities = extract_entities(question, self.known_values)
        extra = extract_entities(normalized, self.known_values)

        if not isinstance(entities, dict):
            entities = {}
        if not isinstance(extra, dict):
            extra = {}

        for key, value in extra.items():
            if key != "ambiguous" and not entities.get(key) and value:
                entities[key] = value

        # Fallback: identify a subject directly from database values
        if not entities.get("subject"):
            for subject in self.known_values["subject"]:
                if re.search(rf"\b{re.escape(subject)}\b", question, re.I):
                    entities["subject"] = subject
                    break

        # Accept a section only when written as "section A"
        sections = {s.upper(): s for s in self.known_values["section"]}
        labelled = re.findall(r"\b(?:section|sec)\s*([a-z])\b", question, re.I)
        labelled = list(dict.fromkeys(sections[x.upper()] for x in labelled if x.upper() in sections))

        ambiguous = entities.get("ambiguous", [])
        if not isinstance(ambiguous, list):
            ambiguous = []

        if len(labelled) > 1:
            entities["section"] = None
            ambiguous.append({"entity": "section", "matches": labelled})
        elif entities.get("section") not in labelled:
            entities["section"] = labelled[0] if len(labelled) == 1 else None

        # Ignore "lab" when it is only part of a room name
        if entities.get("session_type") and entities.get("room"):
            text = question.lower().replace(entities["room"].lower(), "")
            if entities["session_type"].lower() not in text:
                entities["session_type"] = None

        entities["ambiguous"] = [
            item for item in ambiguous
            if isinstance(item, dict)
            and (
                item.get("entity") not in ("section", "session_type")
                or (item.get("entity") == "section" and len(labelled) > 1)
            )
        ]

        return entities

    def _filters(self, entities):
        return {k: v for k, v in entities.items() if k in FILTER_FIELDS and v}

    def _rule_intent(self, text, entities):
        t = text.lower()
        has = lambda *ws: any(
            re.search(rf"\b{re.escape(w)}\b", t)
            or (w == "occup" and re.search(r"\boccup\w*\b", t))
            for w in ws
        )
        has_class = entities.get("course") or entities.get("semester")

        if entities.get("subject") and has("teach", "teaches", "teaching", "handles", "takes", "faculty", "who"):
            if entities.get("faculty") and not has("what subject", "which subject", "subjects"):
                return "GENERAL_TIMETABLE_SEARCH"
            return "FACULTY_BY_SUBJECT"

        if entities.get("faculty") and has("subject", "subjects", "what does", "which papers"):
            return "SUBJECTS_BY_FACULTY"

        if has_class and has("who teaches", "which faculty", "faculty for", "teachers"):
            return "FACULTY_BY_CLASS"

        if entities.get("room") and has("occup", "using", "in use", "assigned", "booked", "used", "who",
                                        "free", "available", "subject", "taught"):
            return "ROOM_SCHEDULE"

        if entities.get("room") and has("which class", "what class", "which batch"):
            return "CLASS_BY_ROOM"

        if entities.get("room") and has("show", "schedule", "timetable"):
            return "ROOM_SCHEDULE"

        if has_class and has("which room", "what room", "where"):
            return "ROOM_BY_CLASS"

        if has_class and has("timetable", "schedule", "routine", "show", "weekly"):
            return "CLASS_SCHEDULE"

        if entities.get("faculty") and has("timetable", "schedule", "routine", "show", "weekly", "where",
                                           "when", "teach", "teaches", "teaching"):
            return "FACULTY_SCHEDULE"

        if entities.get("subject") and has("when", "time", "timing"):
            return "SUBJECT_TIMING"

        if entities.get("day") and has("timetable", "schedule", "routine", "classes", "show"):
            return "DAY_SCHEDULE"

        return None

    def _search(self, filters, entities):
        rows = search_timetable(filters)

        start, end = entities.get("start_time"), entities.get("end_time")
        if start and end:
            start_min = to_minutes(start)
            end_min = to_minutes(end)

            if start_min is None or end_min is None or start_min >= end_min:
                return []

            rows = [
                r for r in rows
                if to_minutes(r.get("start_time")) is not None
                and to_minutes(r.get("end_time")) is not None
                and to_minutes(r.get("start_time")) >= start_min
                and to_minutes(r.get("end_time")) <= end_min
            ]

        for item in entities["ambiguous"]:
            matches = item.get("matches", [])
            if item.get("entity") == "time" and isinstance(matches, list) and len(matches) == 1:
                moment = to_minutes(matches[0])
                if moment is None:
                    continue

                rows = [
                    r for r in rows
                    if to_minutes(r.get("start_time")) is not None
                    and to_minutes(r.get("end_time")) is not None
                    and to_minutes(r.get("start_time")) <= moment
                    < to_minutes(r.get("end_time"))
                ]

        return rows

    def _answer(self, intent, filters, entities):
        rows = self._search(filters, entities)
        if not rows:
            return None, []

        def unique(values):
            return ", ".join(dict.fromkeys(values))

        if intent == "FACULTY_BY_SUBJECT":
            summary = "Faculty: " + unique(r["faculty"] for r in rows)
            return summary, rows

        elif intent == "SUBJECTS_BY_FACULTY":
            summary = "Subjects: " + unique(r["subject"] for r in rows)
        elif intent == "FACULTY_BY_CLASS":
            summary = "Faculty: " + unique(f"{r['faculty']} ({r['subject']})" for r in rows)
        elif intent == "ROOM_BY_CLASS":
            summary = "Rooms: " + unique(r["room"] for r in rows)
        elif intent == "CLASS_BY_ROOM":
            summary = "Classes: " + unique(
                f"{r['course']} Sem {r['semester']} Section {r['section']}" for r in rows)
        else:
            summary = f"Found {len(rows)} matching record(s):"

        lines = [summary]
        for r in rows[:MAX_RESULTS]:
            lines.append(f"- {r['day']} {r['start_time']}-{r['end_time']} | {r['subject']} "
                         f"({r['session_type']}) | {r['faculty']} | {r['course']} Sem "
                         f"{r['semester']} Sec {r['section']} | {r['room']}")
        if len(rows) > MAX_RESULTS:
            lines.append(f"...and {len(rows) - MAX_RESULTS} more. Add a day or semester to narrow it down.")
        return "\n".join(lines), rows

        return "\n".join(lines), rows

    def ask(self, question):
        result = {"answer": "Please type a question.", "intent": "unknown",
                  "confidence": 0.0, "entities": {}, "rows": []}
        if not isinstance(question, str) or not question.strip():
            return result

        # 1. Normalize
        normalized = normalize_text(question)

        # 2. Extract entities
        entities = self._extract(question, normalized)

        # 3. Rule-based intent first
        rule_intent = self._rule_intent(normalized, entities)

        # 4. ML classifier as fallback
        if rule_intent:
            intent = rule_intent
            confidence = 0.99
        else:
            prediction = self.classifier.predict(normalized)
            intent = ML_INTENTS.get(prediction["intent"], "unknown")
            confidence = prediction["confidence"]

        # 5. Filters
        filters = self._filters(entities)
        result.update(intent=intent, confidence=confidence, entities=entities)

        # 6. Validate
        if intent == "unknown" or (not rule_intent and confidence < CONFIDENCE_THRESHOLD):
            result["answer"] = LOW_CONFIDENCE_MSG
            return self._log(question, result)

        for item in entities["ambiguous"]:
            if item.get("entity") in FILTER_FIELDS:
                matches = item.get("matches", [])
                if isinstance(matches, list):
                    result["answer"] = (f"Your question matches more than one {item['entity']}: "
                                        f"{', '.join(matches)}. Please ask about one.")
                else:
                    result["answer"] = f"Your question has an ambiguous {item['entity']}. Please clarify."
                return self._log(question, result)

            if item.get("entity") == "time":
                matches = item.get("matches", [])
                if isinstance(matches, list) and len(matches) > 1:
                    result["answer"] = ("Please give one time (e.g. 10 AM) or a valid range "
                                        "(e.g. from 10 AM to 12 PM).")
                    return self._log(question, result)

        start, end = entities.get("start_time"), entities.get("end_time")
        if start or end:
            start_min = to_minutes(start)
            end_min = to_minutes(end)
            if start_min is None or end_min is None or start_min >= end_min:
                result["answer"] = "Please provide a valid time range, such as from 10:00 AM to 12:00 PM."
                return self._log(question, result)

        if intent in REQUIRED_ENTITIES:
            required = REQUIRED_ENTITIES[intent]
            missing = [field for field in required if not filters.get(field)]

            if missing:
                names = " and ".join(missing)
                result["answer"] = f"Please mention the {names} from the timetable."
                return self._log(question, result)
        elif not filters:
            result["answer"] = "Please mention a faculty, subject, class, room or day."
            return self._log(question, result)

        # 7. Search database and generate answer
        answer, rows = self._answer(intent, filters, entities)
        result["answer"] = answer or NOT_FOUND_MSG
        result["rows"] = rows[:MAX_RESULTS]
        return self._log(question, result)

    def _log(self, question, result):
        logging.info("Q=%r | intent=%s | confidence=%.2f | entities=%s",
                     question, result["intent"], result["confidence"], result["entities"])
        return result


_bot = None


def process_question(question: str) -> str:
    global _bot
    try:
        if _bot is None:
            _bot = TimetableChatbot()
        return _bot.ask(question)["answer"]
    except (sqlite3.Error, RuntimeError) as error:
        logging.error("Setup error: %s", error)
        return f"Chatbot is not ready: {error}"
    except Exception:
        logging.exception("Error while answering %r", question)
        return "Sorry, something went wrong. Please try again."


if __name__ == "__main__":
    print("Offline Timetable Chatbot (type 'exit' to quit)")
    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if question.lower() in ("exit", "quit"):
            break
        print("Bot:", process_question(question))
