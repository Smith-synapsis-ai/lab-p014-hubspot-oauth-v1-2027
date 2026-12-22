"""Goes green only if the sign-in ended as README.md says.

Usage: python check.py allauth|social released|patched today|gone|gone401|goneerr|new result.json requests.jsonl [inactive]
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import json
import sys

V1_TOKEN, V1_PROFILE = "POST /oauth/v1/token", "GET /oauth/v1/access-tokens/{token}"
NEW_TOKEN, NEW_PROFILE = "POST /oauth/2026-03/token", "POST /oauth/2026-03/token/introspect"
PAGE = {"allauth": "Third-Party Login Failure An error occurred while attempting to login via your third-party account.",
        "social": "Authentication failed The authentication provider rejected the request. Please contact the site administrator for help."}
INACTIVE_PAGE = {"allauth": PAGE["allauth"],
                 "social": "Authentication failed The authentication credentials were rejected. Return to the sign-in page and authenticate with your provider again."}
ERROR = {"allauth": "allauth.socialaccount.providers.oauth2.client.OAuth2Error: Error retrieving access token: ",
         "social": "social_core.exceptions.AuthProviderError: The authentication provider rejected the request."}
INACTIVE_ERROR = {"allauth": "allauth.socialaccount.providers.oauth2.client.OAuth2Error: HubSpot says the access token is not active"}
# social-auth-core reads the `error` field of HubSpot's answer, so this mode ends in another page, status and exception
ERROR_FIELD_PAGE = "Authentication failed Authentication configuration is invalid. Please contact the site administrator for help."
ERROR_FIELD_ERROR = "social_core.exceptions.AuthConfigurationError: Authentication configuration is invalid."
# what v1 answers in each mode where it is gone
GONE = {"gone": (404, "Not Found"), "new": (404, "Not Found"), "gone401": (401, "Unauthorized"), "goneerr": (400, "Bad Request")}
UID = {"allauth": "222222", "social": "1234567:222222"}


def main():
    library, build, mode, result_file, log_file, *rest = sys.argv[1:]
    inactive = rest == ["inactive"]
    with open(result_file) as f:
        got = json.load(f)
    with open(log_file) as f:
        seen = [json.loads(line) for line in f]
    calls = [(f"{r['method']} {r['path']}", r["status"]) for r in seen]
    print("Requests that reached the stand-in:")
    for call, r in zip(calls, seen):
        print(f"  {call[1]} {call[0]}  form fields: {', '.join(r['form']) or '-'}")

    token, profile = (NEW_TOKEN, NEW_PROFILE) if build == "patched" else (V1_TOKEN, V1_PROFILE)
    works = mode in ("today", "new") if build == "patched" else mode == "today"
    checks = {}
    if works:
        checks["asked for the token, then the profile, at the expected addresses"] = calls == [(token, 200), (profile, 200)]
    else:
        checks["stopped at the token request"] = calls == [(token, GONE[mode][0])]
    if works and not inactive:
        checks["signed in"] = got["signed_in"] and got["status"] == 302 and got["location"] == "/signed-in/"
        checks["user has the address from the profile"] = got["email"] == ["jdoe@example.com"]
        checks["account id"] = got["uid"] == [UID[library]]
        checks["page after sign-in"] = got["page"] == "Hello jdoe@example.com"
    else:
        page, error = (INACTIVE_PAGE, INACTIVE_ERROR) if inactive else (PAGE, ERROR)
        status = {"allauth": 401, "social": 403 if inactive else 502}[library]
        code, page_name = "http_error", "Bad Gateway"
        if library == "social" and mode == "goneerr":
            page, error, status = {library: ERROR_FIELD_PAGE}, {library: ERROR_FIELD_ERROR}, 500
            code, page_name = "invalid_setting", "Internal Server Error"
        checks["not signed in, no user made"] = not got["signed_in"] and got["email"] == got["uid"] == []
        checks["page text"] = page[library] in got["page"]
        if inactive and library == "social":
            # social-auth-app-django logs the exception itself only for its 5xx pages; for this one it logs the code
            checks["log line"] = any("code=credential_rejected" in x and "stage=user_info" in x for x in got["log"])
        else:
            checks["exception"] = bool(got["exception"]) and got["exception"][0].startswith(error[library])
        if library == "allauth":
            checks["the one log line"] = got["log"] == ["WARNING django.request: Unauthorized: /accounts/hubspot/login/callback/"]
        elif not inactive:
            checks["log lines"] = got["log"] == [
                f"ERROR social: Social authentication failure: code={code} source={'configuration' if status == 500 else 'provider_response'}"
                f" stage=token_exchange status={status}",
                f"ERROR django.request: {page_name}: /complete/hubspot/"]
            checks["raised from"] = got["exception"][1:] == [
                "requests.exceptions.HTTPError: %d Client Error: %s for url: <redacted-url>" % GONE[mode]]
        checks[f"page has status {status}"] = got["status"] == status
    print(f"\n{library}, {build}, HubSpot mode {mode}{', inactive token' if inactive else ''}:")
    for name, ok in checks.items():
        print(f"  {'ok ' if ok else 'BAD'} {name}")
    if not all(checks.values()):
        sys.exit("Not what README.md says.")
    print("As expected.")


if __name__ == "__main__":
    main()
