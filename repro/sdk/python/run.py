"""Calls the OAuth methods of HubSpot's Python SDK against the stand-in and writes what happened to seen.json.

Start ../standin/serve.mjs first, and run ../compare.mjs after it.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import json
import platform
import re
import traceback
from importlib.metadata import version
from pathlib import Path
from urllib.request import urlopen

from hubspot import HubSpot

URLS = {"today": "http://127.0.0.1:8401", "gone": "http://127.0.0.1:8402", "gonehtml": "http://127.0.0.1:8403"}
APP = {"client_id": "lab-client-id", "client_secret": "lab-client-secret"}
REDIRECT = "https://app.example.com/callback"


def lookup(token, hint, app=APP):
    return lambda c: c.oauth.v3.advanced_api.introspect_token(token=token, token_type_hint=hint, **app)


def exchange(code):
    return lambda c: c.oauth.v3.advanced_api.get_token(
        grant_type="authorization_code", code=code, redirect_uri=REDIRECT, **APP)


def refresh(token):
    return lambda c: c.oauth.v3.advanced_api.get_token(grant_type="refresh_token", refresh_token=token, **APP)


def raw_lookup(token):
    """The SDK's own api_request, which returns the answer as it came."""
    def call(c):
        r = c.api_request({
            "method": "POST", "path": "/oauth/2026-03/token/introspect", "default_json": False,
            "body": {"token": token, "token_type_hint": "access_token", **APP},
        })
        return {"status": r.status_code, "body": r.json()}
    return call


def old_lookup(c):
    return c.oauth.access_tokens_api.get("lab-access-token")


def old_exchange(c):
    return c.oauth.tokens_api.create(grant_type="authorization_code", code="lab-code", redirect_uri=REDIRECT, **APP)


def old_refresh(c):
    return c.oauth.tokens_api.create(grant_type="refresh_token", refresh_token="lab-refresh-token", **APP)


CASES = {
    # the new client, oauth.v3
    "introspect_token, active access token": ("today", lookup("lab-access-token", "access_token")),
    "introspect_token, active refresh token": ("today", lookup("lab-refresh-token", "refresh_token")),
    'introspect_token, {"active":false}': ("today", lookup("made-up-token", "access_token")),
    "introspect_token, no client secret": (
        "today", lookup("lab-access-token", "access_token", {"client_id": APP["client_id"]})),
    "get_token, good code": ("today", exchange("lab-code")),
    "get_token, unknown code": ("today", exchange("made-up-code")),
    "get_token, good refresh token": ("today", refresh("lab-refresh-token")),
    "get_token, unknown refresh token": ("today", refresh("made-up-token")),
    "get_token, answer without token_use": ("today", exchange("lab-code-guide-example")),
    "revoke_token": ("today", lambda c: c.oauth.v3.advanced_api.revoke_token(
        token="lab-refresh-token", token_type_hint="refresh_token", **APP)),
    # the answer as it came
    "api_request lookup, active access token": ("today", raw_lookup("lab-access-token")),
    'api_request lookup, {"active":false}': ("today", raw_lookup("made-up-token")),
    # the old client, on v1
    "access_tokens_api.get, v1 as today": ("today", old_lookup),
    "access_tokens_api.get, v1 gone (404, JSON)": ("gone", old_lookup),
    "access_tokens_api.get, v1 gone (404, HTML)": ("gonehtml", old_lookup),
    "tokens_api.create, v1 as today": ("today", old_exchange),
    "tokens_api.create, v1 gone (404, JSON)": ("gone", old_exchange),
    "tokens_api.create, refresh, v1 as today": ("today", old_refresh),
    "tokens_api.create, refresh, v1 gone (404, JSON)": ("gone", old_refresh),
}


def plain(value):
    """Without the fields that are None."""
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items() if v is not None}
    return value


def describe(value):
    if value is None:
        return {"returned": "None"}
    return {"returned": type(value).__name__, "value": plain(value.to_dict() if hasattr(value, "to_dict") else value)}


def describe_error(e):
    # The headers in the message are the stand-in's, so they are left out here.
    message = re.sub(r"HTTP response headers: .*\n", "HTTP response headers: …\n", str(e))
    if hasattr(e, "status"):
        return {"threw": type(e).__name__, "message": message, "status": e.status, "body": e.body}
    last = traceback.extract_tb(e.__traceback__)[-1]
    return {"threw": type(e).__name__, "message": message, "at": f"{last.filename.split('site-packages/')[-1]}:{last.lineno}"}


def take(mode):
    return json.load(urlopen(f"http://127.0.0.1:8400/take/{mode}"))


seen = {}
for title, (mode, call) in CASES.items():
    client = HubSpot(host=URLS[mode], base_url=URLS[mode])      # host is for the API clients, base_url for api_request
    take(mode)
    try:
        result = describe(call(client))
    except Exception as e:
        print(f"\n--- {title}")
        traceback.print_exc()
        result = describe_error(e)
    seen[title] = {"requests": take(mode), "result": result}

name = "hubspot-api-client"
Path(__file__).with_name("seen.json").write_text(json.dumps({
    "sdk": f"{name} {version(name)} (PyPI)",
    "runtime": f"Python {platform.python_version()}, urllib3 {version('urllib3')}, requests {version('requests')}",
    "cases": seen,
}, ensure_ascii=False, indent=1))
