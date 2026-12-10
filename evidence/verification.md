# Local verification

AI-assisted execution on December 9, 2026 with Python 3.9.6 on macOS. Peter Olaitan's independent reproduction is pending.

The initial WSGI run exposed a missing `SCRIPT_NAME` in the harness. After adding it, a list test exposed strict query parsing on an empty query string on the tested Python build. The harness now supplies the correct mount context, and omitted pagination uses the default before strict parsing is applied to nonempty input.

The final unit run passed 8 tests, including all 8 distinct evidence scenarios as subtests. The separate CLI run recorded the same 8 expected statuses, with no discrepancies in the modeled cases. The evidence contains synthetic identities and amounts only.
