from concurrent.futures import ThreadPoolExecutor
import unittest

from api_lab.control_run import exercise
from api_lab.harness import request
from api_lab.secure import SecureInvoiceLab


class SecureInvoiceTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.api = SecureInvoiceLab(clock=lambda: self.now, request_budget=2, window_seconds=10)
        self.path = "/v1/invoices/alice-1"

    def test_missing_malformed_and_unrecognized_credentials(self):
        for credential in [None, "Basic demo", "Bearer " + "A" * 43, "Bearer é" * 30]:
            response = request(self.path, identity="alice", app=self.api, authorization=credential)
            self.assertEqual(response["status"], 401)
            self.assertEqual(response["headers"]["www-authenticate"], "Bearer")

    def test_expiry_at_boundary_and_roles(self):
        member = self.api.issue("alice", ttl=1)
        auditor = self.api.issue("reviewer")
        self.assertEqual(request("/v1/reconciliation", app=self.api, authorization=f"Bearer {member}")["status"], 403)
        self.assertEqual(request("/v1/reconciliation", app=self.api, authorization=f"Bearer {auditor}")["status"], 200)
        self.now = 1
        self.assertEqual(request(self.path, app=self.api, authorization=f"Bearer {member}")["status"], 401)

    def test_rotation_keeps_one_principal_budget_and_reset_is_exact(self):
        old = self.api.issue("alice")
        new = self.api.issue("alice")
        for token in [old, new]:
            self.assertEqual(request(self.path, app=self.api, authorization=f"Bearer {token}")["status"], 200)
        result = request(self.path, app=self.api, authorization=f"Bearer {new}")
        self.assertEqual((result["status"], result["headers"]["retry-after"]), (429, "10"))
        self.now = 10
        self.assertEqual(request(self.path, app=self.api, authorization=f"Bearer {new}")["status"], 200)

    def test_concurrent_budget_admission_is_atomic(self):
        token = self.api.issue("alice")
        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(self.api.admit, [f"Bearer {token}"] * 4))
        self.assertEqual(sum(retry == 0 for _, retry in results), 2)

    def test_evidence_covers_validations_and_hides_tokens(self):
        for row in exercise():
            self.assertEqual(row["observed"]["status"], row["expected"], row["case"])
            self.assertNotIn("authorization", row["observed"]["headers"])


    def test_payment_preview_enforces_invoice_ownership(self):
        owner = self.api.issue("alice")
        other_member = self.api.issue("blake")
        path = "/v1/payment-preview"
        query = "invoice=alice-1&amount_cents=1200"

        allowed = request(path, query=query, app=self.api, authorization=f"Bearer {owner}")
        denied = request(path, query=query, app=self.api, authorization=f"Bearer {other_member}")
        missing = request(path, query="invoice=absent&amount_cents=1200",
                          app=self.api, authorization=f"Bearer {other_member}")

        self.assertEqual((allowed["status"], allowed["body"]), (
            200, {"id": "alice-1", "amount_cents": 1200, "mode": "preview"},
        ))
        self.assertEqual((denied["status"], denied["body"]), (404, {"error": "not_found"}))
        self.assertEqual(denied, missing)
