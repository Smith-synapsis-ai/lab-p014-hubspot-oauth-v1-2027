"""A stand-in for api.hubapi.com, for runs of the HubSpot login in Auth.js and Better Auth.

--mode today     v1 and the 2026-03 endpoints both answer, as in December 2026
--mode gone      v1 answers 404 with a small JSON body; the 2026-03 endpoints answer
--mode gone401   v1 answers 401 with a JSON body that has the fields of HubSpot's own OAuth errors
--mode gonehtml  v1 answers 404 with an HTML page, as api.hubapi.com does today for a path it does not know
--mode inactive  like gone, but the introspect endpoint answers 200 {"active":false}, as api.hubapi.com does
                 today for a token it does not accept

HubSpot has NOT said which status or body v1 will return. Its migration guide says only that after 16 February 2027
"calls to the v1 endpoints will begin returning errors". The three `gone` modes are our guesses, to see how much
depends on the answer.

Shapes of the good answers: HubSpot's v1 guide and 2026-03 guide (links in ../README.md). All values are made up.
Every request goes to the log file. Python standard library only.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import argparse
import json
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

CLIENT_ID = "lab-client-id"
CLIENT_SECRET = "lab-client-secret"
CODE = "lab-code"
ACCESS_TOKEN = "lab-access-token"
USER = {"user": "Jdoe@example.com", "hub_domain": "example.com", "hub_id": 1234567, "app_id": 111111,
        "user_id": 293199, "scopes": ["oauth"], "expires_in": 1754}
TOKENS = {"token_type": "bearer", "refresh_token": "lab-refresh-token", "access_token": ACCESS_TOKEN,
          "expires_in": 1800}


def oauth_error(status, name, text, error="invalid_request"):
    return status, {"status": name, "message": text, "correlationId": "00000000-0000-0000-0000-000000000000",
                    "error": error, "error_description": text}


def exchange(form):
    if form.get("client_id") != CLIENT_ID or form.get("client_secret") != CLIENT_SECRET:
        return oauth_error(400, "BAD_CLIENT", "client id or secret missing or wrong", "invalid_client")
    if form.get("grant_type") != "authorization_code" or not form.get("redirect_uri"):
        return oauth_error(400, "BAD_REQUEST", "grant_type or redirect_uri missing or wrong")
    if form.get("code") != CODE:
        return oauth_error(400, "BAD_AUTH_CODE", "missing or unknown auth code")
    return 200, TOKENS


def v1_gone(mode):
    if mode == "gone401":
        return oauth_error(401, "UNAUTHORIZED", "stand-in: v1 is gone", "invalid_client")
    if mode == "gonehtml":
        return 404, "<html>\n<head>\n<title>Error 404 Not Found</title>\n</head>\n<body><h2>HTTP ERROR 404</h2></body>\n</html>\n"
    return 404, {"status": "error", "message": "stand-in: v1 is gone"}


def answer(mode, method, path, query, form):
    """(status, body): a dict is sent as JSON, a text as HTML."""
    if path.startswith("/oauth/v1/"):
        if mode != "today":
            return v1_gone(mode)
        if (method, path) == ("POST", "/oauth/v1/token"):
            return exchange(form)
        if (method, path) == ("GET", "/oauth/v1/access-tokens/" + ACCESS_TOKEN):
            return 200, {"token": ACCESS_TOKEN, **USER, "token_type": "access"}
        return 400, {"status": "error", "message": "The access token must have the correct format"}
    if path.startswith("/oauth/2026-03/token") and method == "POST":
        if query:  # the migration guide: sensitive data in the URL "will return an error"
            return oauth_error(400, "BAD_REQUEST", "parameters belong in the body")
        if path == "/oauth/2026-03/token":
            return exchange(form)
        if path == "/oauth/2026-03/token/introspect":
            if not all(form.get(k) for k in ("client_id", "client_secret", "token")):
                return 400, {"status": "error", "message": "Invalid request. The following x-www-form-urlencoded "
                                                           "parameters are required: client_id, client_secret, token"}
            good = {"client_id": CLIENT_ID, "client_secret": CLIENT_SECRET, "token_type_hint": "access_token",
                    "token": ACCESS_TOKEN}
            if mode == "inactive" or form != good:
                return 200, {"active": False}
            return 200, {"active": True, "token": ACCESS_TOKEN, "client_id": CLIENT_ID, **USER,
                         "is_private_distribution": False, "token_use": "access_token", "token_type": "Bearer"}
    return 404, "<html><body><h2>HTTP ERROR 404</h2></body></html>\n"


def handler(mode, log):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self):
            url = urlsplit(self.path)
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            is_form = (self.headers.get("Content-Type") or "").startswith("application/x-www-form-urlencoded")
            form = {k: v[0] for k, v in parse_qs(raw).items()} if is_form else {}
            status, body = answer(mode, self.command, url.path, url.query, form)
            kind = "text/html;charset=utf-8" if isinstance(body, str) else "application/json;charset=utf-8"
            data = (body if isinstance(body, str) else json.dumps(body)).encode()
            with open(log, "a") as f:
                f.write(json.dumps({"method": self.command, "path": self.path, "form_fields": sorted(form),
                                    "status": status}) + "\n")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = reply

        def log_message(self, *args):
            pass

    return Handler


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("today", "gone", "gone401", "gonehtml", "inactive"), required=True)
    p.add_argument("--cert", required=True)
    p.add_argument("--key", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("--port", type=int, default=443)
    a = p.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", a.port), handler(a.mode, a.log))
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(a.cert, a.key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
