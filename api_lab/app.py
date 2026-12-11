"""An in-process, read-only invoice API with synthetic records and identities."""

from dataclasses import dataclass
from http import HTTPStatus
import json
import re
from urllib.parse import parse_qs

IDENTITIES = {"alice": "member", "blake": "member", "reviewer": "auditor"}
MAX_PAGE_SIZE = 5


@dataclass(frozen=True)
class Invoice:
    invoice_id: str
    owner: str
    amount_cents: int
    internal_memo: str

    def public_fields(self):
        return {"id": self.invoice_id, "amount_cents": self.amount_cents}


INVOICES = {
    invoice.invoice_id: invoice for invoice in [
        Invoice("alice-1", "alice", 1200, "synthetic routing data"),
        Invoice("alice-2", "alice", 3600, "synthetic review data"),
        Invoice("blake-1", "blake", 8150, "synthetic accounting data"),
    ]
}


def respond(start_response, code, result, extra_headers=()):
    body = json.dumps(result, separators=(",", ":")).encode("utf-8")
    headers = [("Content-Type", "application/json"), ("Content-Length", str(len(body))),
               ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff")]
    if code == HTTPStatus.METHOD_NOT_ALLOWED:
        headers.append(("Allow", "GET"))
    headers.extend(extra_headers)
    start_response(f"{code.value} {code.phrase}", headers)
    return [body]


def list_invoices(identity, query):
    try:
        if len(query) > 128:
            raise ValueError
        parameters = {}
        if query:
            parameters = parse_qs(query, keep_blank_values=True, strict_parsing=True, max_num_fields=1)
        if parameters and set(parameters) != {"limit"}:
            raise ValueError
        value = parameters.get("limit", [str(MAX_PAGE_SIZE)])[0]
        if not re.fullmatch(r"[1-9][0-9]?", value) or int(value) > MAX_PAGE_SIZE:
            raise ValueError
    except ValueError:
        return HTTPStatus.BAD_REQUEST, {"error": "invalid_limit"}
    visible = [invoice.public_fields() for invoice in INVOICES.values() if invoice.owner == identity]
    return HTTPStatus.OK, {"items": visible[:int(value)]}


def route(identity, role, path, query):
    if path == "/v1/reconciliation":
        if role != "auditor":
            return HTTPStatus.FORBIDDEN, {"error": "forbidden"}
        return HTTPStatus.OK, {"invoice_count": len(INVOICES)}
    if path == "/v1/invoices":
        return list_invoices(identity, query)
    prefix = "/v1/invoices/"
    if path.startswith(prefix):
        invoice = INVOICES.get(path[len(prefix):])
        if invoice is not None and invoice.owner == identity:
            return HTTPStatus.OK, invoice.public_fields()
    return HTTPStatus.NOT_FOUND, {"error": "not_found"}


def application(environ, start_response):
    if environ["REQUEST_METHOD"] != "GET":
        return respond(start_response, HTTPStatus.METHOD_NOT_ALLOWED, {"error": "method_not_allowed"})
    # The harness supplies this internal context after selecting a fixture identity.
    identity = environ.get("lab.identity")
    role = IDENTITIES.get(identity)
    if role is None:
        return respond(start_response, HTTPStatus.UNAUTHORIZED, {"error": "identity_required"})
    code, body = route(identity, role, environ["PATH_INFO"], environ.get("QUERY_STRING", ""))
    return respond(start_response, code, body)
