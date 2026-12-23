"""Calls the OAuth methods of HubSpot's new Python SDK (hubspot-sdk, alpha) against the stand-in, writes seen.json.

Start ../standin/serve.mjs first, and run ../compare.mjs after it.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import json
import platform
import traceback
from importlib.metadata import version
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

from hubspot_sdk import HubSpot
from hubspot_sdk.types.auth import TokenInfoResponseBaseIf, TokenResponseIf

URL = "http://127.0.0.1:8404"       # the stand-in that refuses JSON on /oauth/2026-03/, as HubSpot did
APP = {"client_id": "lab-client-id", "client_secret": "lab-client-secret"}
REDIRECT = "https://app.example.com/callback"


# the SDK's own methods
def lookup(token, hint, app=APP):
    return lambda c: c.auth.oauth.introspect_token(token=token, token_type_hint=hint, **app)


def exchange(code):
    return lambda c: c.auth.oauth.create_token(
        grant_type="authorization_code", code=code, redirect_uri=REDIRECT, **APP)


def refresh(token):
    return lambda c: c.auth.oauth.create_token(grant_type="refresh_token", refresh_token=token, **APP)


# the same calls with a form that we make ourselves, sent with the SDK's client.post and read into the SDK's own types
def form(path, cast_to, **fields):
    return lambda c: c.post(
        f"/oauth/2026-03/{path}",
        content=urlencode(fields),
        options={"headers": {"Content-Type": "application/x-www-form-urlencoded"}},
        cast_to=cast_to,
    )


def form_lookup(token, hint, app=APP):
    return form("token/introspect", TokenInfoResponseBaseIf, token=token, token_type_hint=hint, **app)


def form_exchange(code):
    return form("token", TokenResponseIf, grant_type="authorization_code", code=code, redirect_uri=REDIRECT, **APP)


def form_refresh(token):
    return form("token", TokenResponseIf, grant_type="refresh_token", refresh_token=token, **APP)


NO_SECRET = {"client_id": APP["client_id"]}
# This SDK has no v1 calls.
CASES = {
    "introspect_token, active access token": lookup("lab-access-token", "access_token"),
    "introspect_token, active refresh token": lookup("lab-refresh-token", "refresh_token"),
    'introspect_token, {"active":false}': lookup("made-up-token", "access_token"),
    "introspect_token, no client secret": lookup("lab-access-token", "access_token", NO_SECRET),
    "create_token, good code": exchange("lab-code"),
    "create_token, unknown code": exchange("made-up-code"),
    "create_token, good refresh token": refresh("lab-refresh-token"),
    "create_token, unknown refresh token": refresh("made-up-token"),
    "create_token, answer without token_use": exchange("lab-code-guide-example"),
    "revoke_token": lambda c: c.auth.oauth.revoke_token(
        token="lab-refresh-token", token_type_hint="refresh_token", **APP),
    "our form, lookup, active access token": form_lookup("lab-access-token", "access_token"),
    "our form, lookup, active access token, all fields": form_lookup("lab-access-token-all-fields", "access_token"),
    "our form, lookup, active refresh token": form_lookup("lab-refresh-token", "refresh_token"),
    'our form, lookup, {"active":false}': form_lookup("made-up-token", "access_token"),
    "our form, lookup, no client secret": form_lookup("lab-access-token", "access_token", NO_SECRET),
    "our form, token, good code": form_exchange("lab-code"),
    "our form, token, unknown code": form_exchange("made-up-code"),
    "our form, token, good refresh token": form_refresh("lab-refresh-token"),
    "our form, token, unknown refresh token": form_refresh("made-up-token"),
    "our form, token, answer without token_use": form_exchange("lab-code-guide-example"),
    "our form, revoke": form("token/revoke", str, token="lab-refresh-token", token_type_hint="refresh_token", **APP),
}


def describe(value):
    if hasattr(value, "to_dict"):
        value, name = value.to_dict(), type(value).__name__
        return {"returned": name, "value": value}
    if hasattr(value, "status_code"):
        return {"returned": type(value).__name__, "value": {"status": value.status_code}}
    return {"returned": type(value).__name__, "value": value}


def describe_error(e):
    out = {"threw": type(e).__name__, "message": str(e)}
    if hasattr(e, "status_code"):
        return {**out, "status": e.status_code, "body": e.body}
    last = traceback.extract_tb(e.__traceback__)[-1]
    return {**out, "at": f"{last.filename.split('site-packages/')[-1]}:{last.lineno}"}


def take():
    requests = json.load(urlopen("http://127.0.0.1:8400/take/strict"))
    # A body that is not a form comes as text. The SDK sends JSON; read it, so that the order of the fields does not count.
    return [{**r, "body": json.loads(r["body"])} if "body" in r else r for r in requests]


seen = {}
for title, call in CASES.items():
    take()
    try:
        result = describe(call(HubSpot(base_url=URL)))
    except Exception as e:
        print(f"\n--- {title}")
        traceback.print_exc()
        result = describe_error(e)
    seen[title] = {"requests": take(), "result": result}

name = "hubspot-sdk"
Path(__file__).with_name("seen.json").write_text(json.dumps({
    "sdk": f"{name} {version(name)} (PyPI)",
    "runtime": f"Python {platform.python_version()}, httpx {version('httpx')}, pydantic {version('pydantic')}",
    "cases": seen,
}, ensure_ascii=False, indent=1))
