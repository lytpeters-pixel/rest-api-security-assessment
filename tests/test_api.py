import unittest
from wsgiref.util import setup_testing_defaults

from api_lab.__main__ import CASES
from api_lab.app import application
from api_lab.harness import request


class ApiTests(unittest.TestCase):
    def test_evidence_cases_match_expected_status(self):
        for name, expected, path, identity, query in CASES:
            with self.subTest(name=name):
                self.assertEqual(request(path, identity, query)["status"], expected)

    def test_projection_uses_allowlisted_fields(self):
        self.assertEqual(request("/v1/invoices/alice-1", "alice")["body"],
                         {"id": "alice-1", "amount_cents": 1200})
        self.assertEqual(request("/v1/invoices", "blake")["body"],
                         {"items": [{"id": "blake-1", "amount_cents": 8150}]})

    def test_denial_and_missing_bodies_match(self):
        existing = request("/v1/invoices/alice-1", "blake")
        missing = request("/v1/invoices/absent", "blake")
        self.assertEqual(existing, missing)

    def test_auditor_does_not_inherit_record_access(self):
        summary = request("/v1/reconciliation", "reviewer")
        self.assertEqual(summary["body"], {"invoice_count": 3})
        self.assertEqual(request("/v1/invoices/alice-1", "reviewer")["status"], 404)

    def test_page_size_and_query_validation(self):
        page = request("/v1/invoices", "alice", "limit=1")
        self.assertEqual(len(page["body"]["items"]), 1)
        for query in ["limit=0", "limit=6", "limit=", "limit=1&limit=2", "limit=1&other=3",
                      "page=2", "limit", "limit=" + "1" * 129]:
            with self.subTest(query=query):
                self.assertEqual(request("/v1/invoices", "alice", query)["status"], 400)

    def test_security_headers_on_success_and_error(self):
        for identity in ("alice", None):
            response = request("/v1/invoices/alice-1", identity)
            self.assertEqual(response["headers"]["cache-control"], "no-store")
            self.assertEqual(response["headers"]["content-type"], "application/json")
            self.assertEqual(response["headers"]["x-content-type-options"], "nosniff")

    def test_http_identity_header_cannot_set_internal_identity(self):
        environ = {"PATH_INFO": "/v1/invoices/alice-1", "HTTP_LAB_IDENTITY": "alice"}
        setup_testing_defaults(environ)
        statuses = []
        application(environ, lambda status, headers: statuses.append(status))
        self.assertEqual(statuses, ["401 Unauthorized"])

    def test_unsupported_method_has_allow_header(self):
        result = request("/v1/invoices/alice-1", "alice", method="POST")
        self.assertEqual(result["status"], 405)
        self.assertEqual(result["headers"]["allow"], "GET")
