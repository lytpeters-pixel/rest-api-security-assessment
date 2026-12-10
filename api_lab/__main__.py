"""Record the observed results of a small set of API control cases."""

import json

from .harness import request

CASES = [
    ("missing_identity", 401, "/v1/invoices/alice-1", None, ""),
    ("owner_reads_record", 200, "/v1/invoices/alice-1", "alice", ""),
    ("other_member_denied", 404, "/v1/invoices/alice-1", "blake", ""),
    ("missing_record", 404, "/v1/invoices/absent", "alice", ""),
    ("member_denied_reconciliation", 403, "/v1/reconciliation", "alice", ""),
    ("auditor_reads_summary", 200, "/v1/reconciliation", "reviewer", ""),
    ("valid_page_limit", 200, "/v1/invoices", "alice", "limit=1"),
    ("out_of_range_page_limit", 400, "/v1/invoices", "alice", "limit=6"),
]


def main():
    observations = []
    for name, expected, path, identity, query in CASES:
        result = request(path, identity, query)
        observations.append({"case": name, "expected_status": expected, "observed": result,
                             "status_matches": result["status"] == expected})
    print(json.dumps(observations, indent=2))
    return int(not all(case["status_matches"] for case in observations))


if __name__ == "__main__":
    raise SystemExit(main())
