import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

import server


@unittest.skipUnless(server.DB_PATH.exists(), "run `python ingest.py --institution riverview-demo` first")
class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def get(self, path):
        try:
            with urllib.request.urlopen(self.base + path) as response:
                return response.status, json.loads(response.read())
        except urllib.error.HTTPError as error:
            return error.code, json.loads(error.read())

    def test_health_reports_the_institution_and_last_ingestion(self):
        status, body = self.get("/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(body["ok"])
        self.assertEqual(body["institution"], server.INSTITUTION["id"])

    def test_course_list_is_sorted_with_term_counts(self):
        status, body = self.get("/api/courses")
        self.assertEqual(status, 200)
        codes = [course["code"] for course in body]
        self.assertEqual(codes, sorted(codes))
        self.assertTrue(all(course["term_count"] > 0 for course in body))

    def test_course_code_lookup_is_case_insensitive_and_url_decoded(self):
        code = self.get("/api/courses")[1][0]["code"]
        encoded = code.replace(" ", "%20")
        status, rows = self.get(f"/api/courses/{encoded.lower()}/history?term=Fall")
        status_spring, rows_spring = self.get(f"/api/courses/{encoded.lower()}/history?term=Spring")
        self.assertEqual(status, 200)
        self.assertTrue(all(row["course_code"] == code for row in rows + rows_spring))

    def test_unknown_endpoint_is_404_json(self):
        status, body = self.get("/api/nope")
        self.assertEqual(status, 404)
        self.assertEqual(body, {"error": "Unknown endpoint"})
        status, body = self.get("/api/courses/CS%20225/unknown-action")
        self.assertEqual(status, 404)

    def test_missing_database_is_503_not_500(self):
        with patch.object(server, "connection", side_effect=FileNotFoundError("Database missing.")):
            status, body = self.get("/api/courses")
        self.assertEqual(status, 503)
        self.assertEqual(body, {"error": "Database missing."})

    def test_forecast_for_unknown_course_is_ineligible(self):
        status, body = self.get("/api/courses/NOPE%20999/forecast")
        self.assertEqual(status, 200)
        self.assertFalse(body["eligible"])
        self.assertEqual(body["history_count"], 0)


if __name__ == "__main__":
    unittest.main()
