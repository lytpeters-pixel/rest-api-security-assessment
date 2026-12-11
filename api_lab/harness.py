"""Exercise the WSGI application directly with fixed, synthetic identities."""

from io import BytesIO
import json
from wsgiref.util import setup_testing_defaults
from wsgiref.validate import validator

from .app import application


def request(path, identity=None, query="", method="GET", *, app=application, authorization=None):
    environ = {
        "SCRIPT_NAME": "", "PATH_INFO": path, "QUERY_STRING": query,
        "REQUEST_METHOD": method,
        "wsgi.input": BytesIO(), "lab.identity": identity,
    }
    if authorization is not None:
        environ["HTTP_AUTHORIZATION"] = authorization
    setup_testing_defaults(environ)
    metadata = {}

    def start_response(status, headers, exc_info=None):
        metadata["status"] = int(status.split(" ", 1)[0])
        metadata["headers"] = {name.lower(): value for name, value in headers}

    response = validator(app)(environ, start_response)
    try:
        metadata["body"] = json.loads(b"".join(response))
    finally:
        response.close()
    return metadata
