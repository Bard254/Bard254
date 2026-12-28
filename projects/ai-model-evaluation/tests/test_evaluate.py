import unittest
from evaluate import evaluate


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.references = [{"id": str(i), "label": "yes"} for i in range(4)]

    def test_missing_stays_in_denominator(self):
        result = evaluate(self.references, [
            {"id": "0", "prediction": "yes"},
            {"id": "1", "prediction": "yes"},
            {"id": "2", "prediction": "no"},
        ])
        self.assertEqual(result["accuracy"], 0.5)
        self.assertEqual(result["missing_ids"], ["3"])
        self.assertEqual(result["incorrect_ids"], ["2"])

    def test_all_missing(self):
        self.assertEqual(evaluate(self.references, [])["accuracy"], 0)

    def test_all_correct(self):
        predictions = [{"id": row["id"], "prediction": row["label"]}
                       for row in self.references]
        self.assertEqual(evaluate(self.references, predictions)["accuracy"], 1)

    def test_duplicate_predictions(self):
        row = {"id": "0", "prediction": "yes"}
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            evaluate(self.references, [row, row])

    def test_duplicate_references(self):
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            evaluate(self.references + [self.references[0]], [])

    def test_unexpected_id(self):
        with self.assertRaisesRegex(ValueError, "Unexpected"):
            evaluate(self.references, [{"id": "9", "prediction": "yes"}])

    def test_empty_references(self):
        with self.assertRaisesRegex(ValueError, "empty"):
            evaluate([], [])

    def test_invalid_label(self):
        with self.assertRaises(ValueError):
            evaluate([{"id": "a", "label": None}], [])

    def test_case_sensitive(self):
        result = evaluate([{"id": "a", "label": "Yes"}],
                          [{"id": "a", "prediction": "yes"}])
        self.assertEqual(result["accuracy"], 0)


if __name__ == "__main__":
    unittest.main()
