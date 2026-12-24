
import tempfile
import unittest
from pathlib import Path

from app import chatbot, database


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "tests" / "timetable.csv"


CASES = [
    ("Who teaches Python Programming?", 8, "Python Programming"),
    ("Which faculty handles Python Programming?", 8, "Python Programming"),
    ("When is Database Management Systems?", 7, "10:00 AM"),
    ("Show the timetable for Monday", 10, "Database Management Systems"),
    ("Show BCA semester 3 timetable", 2, "Calculus"),
    ("Show BCA semester 3 section A and section B timetable", 0, "section"),
    ("Which room?", 0, ""),
    ("What is the weather today?", 0, ""),
]


class AccuracyTest(unittest.TestCase):

    def test_accuracy(self):

        original_db = database.DEFAULT_DB

        try:
            with tempfile.TemporaryDirectory() as folder:

                database.DEFAULT_DB = Path(folder) / "test.db"

                if not CSV_PATH.exists():
                    self.fail(f"Timetable CSV not found: {CSV_PATH}")

                database.import_csv(str(CSV_PATH))

                bot = chatbot.TimetableChatbot()

                passed = 0
                failed = []

                for question, expected_count, expected_text in CASES:

                    result = bot.ask(question)

                    actual_rows = result.get("rows", [])
                    actual_answer = result.get("answer", "")

                    count_ok = len(actual_rows) == expected_count
                    text_ok = expected_text.lower() in actual_answer.lower()

                    if count_ok and text_ok:
                        passed += 1
                        print(f"PASS: {question}")
                    else:
                        failed.append(
                            f"\nQuestion: {question}"
                            f"\nExpected rows: {expected_count}"
                            f"\nActual rows: {len(actual_rows)}"
                            f"\nExpected text: {expected_text}"
                            f"\nActual answer: {actual_answer}"
                        )
                        print(f"FAIL: {question}")

                accuracy = passed / len(CASES) * 100

                print("\n" + "=" * 40)
                print(f"Accuracy: {passed}/{len(CASES)}")
                print(f"Accuracy percentage: {accuracy:.2f}%")
                print("=" * 40)

                self.assertFalse(failed, "\n".join(failed))

        finally:
            database.DEFAULT_DB = original_db


if __name__ == "__main__":
    unittest.main(verbosity=2)
