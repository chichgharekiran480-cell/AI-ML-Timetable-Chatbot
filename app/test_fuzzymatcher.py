import unittest

from app.fuzzy_matcher import match_entity, clean_text


class TestFuzzyMatcher(unittest.TestCase):

    def setUp(self):
        self.subjects = [
            "Python Programming",
            "Java Programming",
            "Database Management Systems",
            "Machine Learning",
            "Data Structures"
        ]

    # 1. Exact matching
    def test_exact_match(self):
        result = match_entity(
            "Python Programming", self.subjects
        )
        self.assertEqual(result["status"], "exact")
        self.assertEqual(result["match"], "Python Programming")

    # 2. Case insensitive
    def test_uppercase_match(self):
        result = match_entity(
            "PYTHON PROGRAMMING", self.subjects
        )
        self.assertEqual(result["status"], "exact")

    # 3. Extra spaces
    def test_extra_spaces(self):
        result = match_entity(
            "  Python Programming  ", self.subjects
        )
        self.assertEqual(result["status"], "exact")

    # 4. Punctuation
    def test_punctuation(self):
        result = match_entity(
            "Python-Programming!", self.subjects
        )
        self.assertEqual(result["status"], "exact")

    # 5. Small spelling mistake
    def test_fuzzy_typo(self):
        result = match_entity(
            "Pythn Programming", self.subjects
        )
        self.assertEqual(result["status"], "fuzzy")
        self.assertEqual(result["match"], "Python Programming")

    # 6. Database spelling mistake
    def test_database_typo(self):
        result = match_entity(
            "Databse Management Systems", self.subjects
        )
        self.assertEqual(result["status"], "fuzzy")
        self.assertEqual(
            result["match"],
            "Database Management Systems"
        )

    # 7. Java spelling mistake
    def test_java_typo(self):
        result = match_entity(
            "Jvaa Programming", self.subjects
        )
        self.assertEqual(result["status"], "fuzzy")
        self.assertEqual(result["match"], "Java Programming")

    # 8. Unknown input
    def test_unknown_input(self):
        result = match_entity(
            "Football", self.subjects
        )
        self.assertEqual(result["status"], "no_match")
        self.assertIsNone(result["match"])

    # 9. Empty input
    def test_empty_input(self):
        result = match_entity("", self.subjects)
        self.assertEqual(result["status"], "no_match")

    # 10. Spaces only
    def test_spaces_only(self):
        result = match_entity("   ", self.subjects)
        self.assertEqual(result["status"], "no_match")

    # 11. Empty candidates
    def test_empty_candidates(self):
        result = match_entity("Python", [])
        self.assertEqual(result["status"], "no_match")

    # 12. Invalid input type
    def test_invalid_input(self):
        result = match_entity(None, self.subjects)
        self.assertEqual(result["status"], "no_match")

    # 13. Short abbreviation protection
    def test_short_input(self):
        result = match_entity("Py", self.subjects)
        self.assertEqual(result["status"], "no_match")

    # 14. Exact short value is still accepted
    def test_exact_short_value(self):
        result = match_entity("AI", ["AI", "ML"])
        self.assertEqual(result["status"], "exact")
        self.assertEqual(result["match"], "AI")

    # 15. Ambiguous candidates
    def test_ambiguous_match(self):
        candidates = [
            "Python Programming",
            "Pythn Programing"
        ]

        result = match_entity(
            "Pythn Programming", candidates
        )

        self.assertEqual(result["status"], "ambiguous")
        self.assertIsNone(result["match"])
        self.assertEqual(len(result["candidates"]), 2)

    # 16. Candidate duplicates
    def test_duplicate_candidates(self):
        result = match_entity(
            "Python Programming",
            ["Python Programming", "python programming"]
        )
        self.assertEqual(result["status"], "exact")

    # 17. Threshold rejection
    def test_custom_threshold(self):
        result = match_entity(
            "Pythn Programming",
            self.subjects,
            threshold=99.9
        )
        self.assertEqual(result["status"], "no_match")

    # 18. Score range
    def test_score_range(self):
        result = match_entity(
            "Pythn Programming", self.subjects
        )
        self.assertGreaterEqual(result["score"], 0)
        self.assertLessEqual(result["score"], 100)

    # 19. Repeatability
    def test_deterministic_result(self):
        first = match_entity(
            "Pythn Programming", self.subjects
        )
        second = match_entity(
            "Pythn Programming", self.subjects
        )
        self.assertEqual(first, second)

    # 20. Invalid threshold
    def test_invalid_threshold(self):
        with self.assertRaises(ValueError):
            match_entity(
                "Python", self.subjects, threshold=150
            )

    # 21. Normalization
    def test_clean_text(self):
        result = clean_text("  PYTHON   Programming!! ")
        self.assertEqual(result, "python programming")

    # 22. Non-string candidates are ignored
    def test_invalid_candidates(self):
        result = match_entity(
            "Python Programming",
            [None, 123, "Python Programming"]
        )
        self.assertEqual(result["status"], "exact")


if __name__ == "__main__":
    unittest.main()
