"""In-process credential, budget and payment-preview controls for synthetic data."""

from hashlib import sha256
from http import HTTPStatus
import math
import re
import secrets
from threading import Lock
from time import monotonic
from urllib.parse import parse_qs

from .app import IDENTITIES, INVOICES, application, respond

BEARER = re.compile(r"Bearer ([A-Za-z0-9_-]{43})", re.IGNORECASE | re.ASCII)
CENTS = re.compile(r"[1-9][0-9]{0,7}")


class SecureInvoiceLab:
    """Create one isolated lab per scenario. Credentials come from the local harness."""

    def __init__(self, clock=monotonic, request_budget=8, window_seconds=60):
        if type(request_budget) is not int or request_budget < 1:
            raise ValueError("request budget must be a positive integer")
        if not math.isfinite(window_seconds) or window_seconds <= 0:
            raise ValueError("window must be positive and finite")
        self.clock = clock
        self.request_budget = request_budget
        self.window_seconds = window_seconds
        self.sessions = {}
        self.windows = {}
        self.lock = Lock()

    def issue(self, identity, ttl=300):
        if identity not in IDENTITIES or not math.isfinite(ttl) or ttl <= 0:
            raise ValueError("use a fixture identity and positive finite lifetime")
        token = secrets.token_urlsafe(32)
        with self.lock:
            now = self.clock()
            expired = [key for key, (_, end) in self.sessions.items() if end <= now]
            for key in expired:
                del self.sessions[key]
            self.sessions[sha256(token.encode("ascii")).digest()] = (identity, now + ttl)
        return token

    def revoke(self, token):
        digest = sha256(token.encode("ascii")).digest()
        with self.lock:
            self.sessions.pop(digest, None)

    def admit(self, authorization):
        match = BEARER.fullmatch(authorization)
        if not match:
            return None, 0
        digest = sha256(match[1].encode("ascii")).digest()
        with self.lock:
            now = self.clock()
            session = self.sessions.get(digest)
            if session is None or session[1] <= now:
                return None, 0
            identity = session[0]
            end, used = self.windows.get(identity, (now, 0))
            if now >= end:
                end, used = now + self.window_seconds, 0
            if used >= self.request_budget:
                return identity, math.ceil(end - now)
            self.windows[identity] = end, used + 1
            return identity, 0

    def __call__(self, environ, start_response):
        identity, retry = self.admit(environ.get("HTTP_AUTHORIZATION", ""))
        if identity is None:
            return respond(start_response, HTTPStatus.UNAUTHORIZED,
                           {"error": "identity_required"}, [("WWW-Authenticate", "Bearer")])
        if retry:
            return respond(start_response, HTTPStatus.TOO_MANY_REQUESTS,
                           {"error": "request_budget_exhausted"}, [("Retry-After", str(retry))])
        if environ["REQUEST_METHOD"] == "GET" and environ["PATH_INFO"] == "/v1/payment-preview":
            code, body = preview(identity, environ.get("QUERY_STRING", ""))
            return respond(start_response, code, body)
        return application(dict(environ, **{"lab.identity": identity}), start_response)


def preview(identity, query):
    try:
        if len(query) > 128:
            raise ValueError
        params = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=2)
        if set(params) != {"invoice", "amount_cents"}:
            raise ValueError
        invoice_id, amount = params["invoice"][0], params["amount_cents"][0]
        if not CENTS.fullmatch(amount):
            raise ValueError
    except ValueError:
        return HTTPStatus.BAD_REQUEST, {"error": "invalid_preview"}
    invoice = INVOICES.get(invoice_id)
    if invoice is None or invoice.owner != identity:
        return HTTPStatus.NOT_FOUND, {"error": "not_found"}
    if int(amount) != invoice.amount_cents:
        return HTTPStatus.CONFLICT, {"error": "amount_must_equal_balance"}
    return HTTPStatus.OK, {"id": invoice_id, "amount_cents": invoice.amount_cents, "mode": "preview"}
