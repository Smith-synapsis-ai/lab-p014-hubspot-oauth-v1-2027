"""A stand-in for HubSpot's OAuth endpoints on api.hubapi.com. Every token, id and address in it is made up.

--mode today    the v1 endpoints and the new ones both answer, as on 22 Dec 2026
--mode gone     no endpoint works: v1 paths and all others get a 404
--mode gone401  v1 paths get a 401, the rest a 404
--mode goneerr  v1 paths get a 400 with an `error` field, the rest a 404
--mode new      the new endpoints answer, v1 paths get a 404

HubSpot's migration guide says v1 calls will return errors after 16 February 2027. It has NOT said which status or
text. The 404, the 401 and the 400 of `goneerr` are our guesses, and so are their bodies. `goneerr` has the fields and
the `error` value that v1's token endpoint sent on 22 Dec 2026 for a made-up code (without `correlationId`).
The good answers have the fields shown in HubSpot's guides (links in ../README.md). The 400 answers and the answer
{"active": false} are copied from what api.hubapi.com sent on 22 Dec 2026 to made-up values.

Every request goes to the log file, without codes, tokens or secrets. Python standard library only.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import argparse
import json
import re
import ssl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

CLIENT = {"client_id": "lab-client-id", "client_secret": "lab-client-secret"}
# code -> the access token it gives. The second token is one that HubSpot no longer accepts.
CODES = {"lab-code": "lab-access-token", "lab-code-inactive": "lab-access-token-inactive"}
USER = {
    "user": "jdoe@example.com",
    "user_id": 222222,
    "hub_id": 1234567,
    "hub_domain": "example.com",
    "app_id": 1234444,
    "scopes": ["oauth"],
    "expires_in": 1789,
}
NEW = "/oauth/2026-03/token"


def bad_code():
    text = "missing or unknown auth code"
    return 400, {"status": "BAD_AUTH_CODE", "message": text, "error": "invalid_request", "error_description": text}


def token(form, new):
    ok = form.get("grant_type") == "authorization_code" and form.get("redirect_uri")
    ok = ok and all(form.get(k) == v for k, v in CLIENT.items())
    access = CODES.get(form.get("code"))
    if not ok or not access:
        return bad_code()
    body = {"token_type": "bearer", "refresh_token": "lab-refresh-token", "access_token": access, "expires_in": 1800}
    if new:
        body.update(hub_id=USER["hub_id"], scopes=USER["scopes"])
    return 200, body


def answer(mode, method, path, query, form):
    """(status, JSON body)"""
    v1 = path.startswith("/oauth/v1/")
    if v1 and mode == "gone401":
        return 401, {"status": "error", "message": "stand-in: v1 is gone"}
    if v1 and mode == "goneerr":
        text = "stand-in: v1 is gone"
        return 400, {"status": "error", "message": text, "error": "invalid_request", "error_description": text}
    if mode in ("today", "new") and not query:
        if method == "POST" and path == NEW:
            return token(form, new=True)
        if method == "POST" and path == NEW + "/introspect":
            ok = all(form.get(k) == v for k, v in CLIENT.items()) and form.get("token_type_hint") == "access_token"
            if not ok or form.get("token") != CODES["lab-code"]:
                return 200, {"active": False}
            return 200, {"active": True, "token": form["token"], "client_id": form["client_id"], **USER,
                         "is_private_distribution": True, "token_use": "access_token", "token_type": "Bearer"}
    if mode == "today" and v1 and not query:
        if method == "POST" and path == "/oauth/v1/token":
            return token(form, new=False)
        m = re.fullmatch(r"/oauth/v1/access-tokens/([^/]+)", path)
        if method == "GET" and m:
            if m[1] != CODES["lab-code"]:
                return 400, {"status": "error", "message": "The access token must have the correct format"}
            return 200, {"token": m[1], **USER, "token_type": "access"}
    return 404, {"status": "error", "message": "stand-in: no such endpoint"}


def handler(mode, log):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def reply(self):
            url = urlsplit(self.path)
            raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
            is_form = self.headers.get("Content-Type", "").startswith("application/x-www-form-urlencoded")
            form = {k: v[0] for k, v in parse_qs(raw).items()} if is_form else {}
            status, body = answer(mode, self.command, url.path, url.query, form)
            data = json.dumps(body).encode()
            shown = re.sub(r"(/access-tokens/).+", r"\1{token}", url.path)
            with open(log, "a") as f:
                f.write(json.dumps({"method": self.command, "path": shown, "status": status, "form": sorted(form)}) + "\n")
            self.send_response(status)
            self.send_header("Content-Type", "application/json;charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        do_GET = do_POST = reply

        def log_message(self, *args):
            pass

    return Handler


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=("today", "gone", "gone401", "goneerr", "new"), required=True)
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
