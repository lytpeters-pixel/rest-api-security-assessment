# REST API security assessment

A controlled assessment of a read-only invoice API with three synthetic identities and three synthetic records. The API is a WSGI application exercised in-process. Each case compares a stated control expectation with the observed status and response body.

## Install and run

Use Python 3.9 or newer. Run from the repository root. There are no third-party dependencies and no listening socket.

```sh
python3 -m api_lab
python3 -m unittest discover -s tests -v
```

The first command emits JSON evidence and exits 1 if any expected response status differs. `api_lab/app.py` applies the role, ownership, output and pagination rules. `api_lab/harness.py` provides the internal WSGI context and records the result. Trusted fixture identity is supplied in-process. The test suite verifies that a request header cannot supply it.

## Assessment coverage

| Control | Lab evidence | Implementation or remediation to verify |
| --- | --- | --- |
| Object authorization, API1 | Owner reads its record. Another identity receives the same status, body and response headers as a nonexistent record. | Enforce owner or tenant checks on each data path, including collections. |
| Object property authorization, API3 | The public response contains only the record ID and amount. | Use allowlisted serializers and review sensitive fields for every role. |
| Resource bounds, API4 | A limit of one returns one item and invalid or oversized values return 400. | Cap page size and use a bounded query in production. The lab filters an in-memory fixture before slicing. |
| Function authorization, API5 | Members receive 403 for reconciliation. The auditor receives the aggregate without access to individual member records. | Check function-level roles separately from object ownership. |
| Cache configuration, API8 | Success and error responses both returned `Cache-Control: no-store`. | Validate cache policy at the reverse proxy or browser boundary as well. |

The 401 fixture confirms missing identity handling at the app boundary. Real authentication and upstream trust are outside this lab. [OWASP API Security Top 10:2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/)

## Results and limitations

[Verification notes](evidence/verification.md) describe the execution and fixes. See the [scenario observations](evidence/observations.json) and [test transcript](evidence/test-run.txt). Scope is limited to these routes, roles and fixture records. The original exercise does not establish timing equivalence or behavior through a live server, credential pipeline, production datastore, or cache.

## Interview preparation

Sketch a matrix of subject, role, operation and object relationship before reviewing the code. Trace both the object access decision and the separate role check. Explain why correct pagination is different from proving rate limits or bounded database work. Describe additional authorized tests needed for multi-tenant writes and asynchronous workflows.

## Provenance

AI-assisted implementation, documentation and test execution for Peter Olaitan's portfolio. Peter's independent reproduction and review are pending.

## Upgrade verification

The original identity-injected WSGI harness remains reproducible. Its fixture bypasses credential issuance as part of setup and had no per-user request budget or payment-preview control. The new in-process wrapper requires a locally issued opaque credential, validates expiry and revocation, applies a locked per-principal fixed window, and checks ownership and authoritative integer amounts before a read-only preview. The [upgrade run](evidence/control-results.json) records eight observed contract cases. The wrapper uses in-memory sessions and rate counters; it models neither externally exposed login nor a distributed rate limiter.

```sh
python3 -m api_lab.control_run
```

```mermaid
flowchart LR
    A[Synthetic WSGI request] --> B[Credential lookup and budget] --> C[Ownership role or preview rule] --> D[Status and sanitized evidence]
```

[Current test transcript](evidence/test-run.txt)
