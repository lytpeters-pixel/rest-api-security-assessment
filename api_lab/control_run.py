"""Generate repeatable status evidence without recording lab credentials."""

import json
from .harness import request
from .secure import SecureInvoiceLab


def exercise():
    now = [10]
    lab = SecureInvoiceLab(clock=lambda: now[0], request_budget=3, window_seconds=30)
    token = lab.issue("alice")
    other = lab.issue("blake")
    preview = "/v1/payment-preview"
    cases = []

    def check(name, expected, path, credential=None, query=""):
        result = request(path, query=query, app=lab,
                         authorization=f"Bearer {credential}" if credential else None)
        cases.append({"case": name, "expected": expected, "observed": result})

    check("credential_required", 401, "/v1/invoices/alice-1")
    check("owner_preview", 200, preview, token, "invoice=alice-1&amount_cents=1200")
    check("authoritative_balance", 409, preview, token, "invoice=alice-1&amount_cents=1199")
    check("invalid_amount", 400, preview, token, "invoice=alice-1&amount_cents=0")
    check("principal_budget", 429, preview, token, "invoice=alice-1&amount_cents=1200")
    check("separate_principal_and_ownership", 404, preview, other, "invoice=alice-1&amount_cents=1200")
    now[0] += 30
    check("window_boundary", 200, "/v1/invoices/alice-1", token)
    lab.revoke(token)
    check("revoked_credential", 401, "/v1/invoices/alice-1", token)
    return cases


if __name__ == "__main__":
    results = exercise()
    print(json.dumps(results, indent=2))
    raise SystemExit(int(any(row["observed"]["status"] != row["expected"] for row in results)))
