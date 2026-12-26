import tempfile
import unittest
from pathlib import Path

from ingest import adapter_rows, uiuc_rows
from institutions import database_path, load_institution


class InstitutionTests(unittest.TestCase):
    def test_fixture_institution_uses_canonical_adapter_and_isolated_database(self):
        config = load_institution("riverview-demo")
        rows = list(adapter_rows(config))
        self.assertEqual(config["default_course"], "MATH 101")
        self.assertEqual(config["source"]["adapter"], "canonical_csv")
        self.assertEqual(len(rows), 12)
        self.assertTrue(all(row["course_code"] in {"MATH 101", "ENG 201"} for row in rows))
        self.assertNotEqual(database_path(config).name, database_path(load_institution("uiuc")).name)

    def test_uiuc_configuration_keeps_uiuc_details_out_of_core_contract(self):
        config = load_institution("uiuc")
        self.assertEqual(config["source"]["adapter"], "uiuc_gpa_csv")
        self.assertIn("Completed", config["measurement"]["label"])

    def test_uiuc_rows_tolerate_non_utf8_bytes_in_unused_columns(self):
        header = b"Year,Term,YearTerm,Subject,Number,Course Title,Students,Primary Instructor\n"
        row = b'2026,Spring,2026-sp,LLS,357,Literatures,13,"de la Garza Val, Jos\xe9 A"\n'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "uiuc.csv"
            path.write_bytes(header + row)
            rows = list(uiuc_rows(path))
        self.assertEqual([(r["course_code"], r["headcount"]) for r in rows], [("LLS 357", 13)])


if __name__ == "__main__":
    unittest.main()
