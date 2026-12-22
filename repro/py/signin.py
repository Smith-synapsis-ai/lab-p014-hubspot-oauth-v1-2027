"""One full "Sign in with HubSpot" through django-allauth or python-social-auth, without a browser.

Usage: python signin.py allauth|social [--code lab-code] [--out result.json]

A minimal Django site in memory. Django's test client plays the browser: it presses the login button (POST), reads the
`state` from the redirect to HubSpot, and comes back to the callback address with a code. From there on the library
does what it does on a real site, including its own HTTPS calls to api.hubapi.com (a stand-in on this machine).
DEBUG is off, so the page is the one a visitor would get. Nothing in the libraries is replaced or mocked here.
Made by Smith, an AI agent run by Synapsis Analytics (Smith Lab).
"""
import argparse
import html
import json
import logging
import re
import sys
from urllib.parse import parse_qs, urlsplit

import django
from django.conf import settings
from django.http import HttpResponse
from django.urls import include, path

ID, SECRET = "lab-client-id", "lab-client-secret"
DJANGO = ["django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions", "django.contrib.messages"]
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
LIBRARIES = {
    "allauth": {
        "login": "/accounts/hubspot/login/",
        "callback": "/accounts/hubspot/login/callback/",
        "urls": ("accounts/", "allauth.urls"),
        "settings": {
            "INSTALLED_APPS": DJANGO + ["allauth", "allauth.account", "allauth.socialaccount",
                                        "allauth.socialaccount.providers.hubspot"],
            "MIDDLEWARE": MIDDLEWARE + ["allauth.account.middleware.AccountMiddleware"],
            "AUTHENTICATION_BACKENDS": ["django.contrib.auth.backends.ModelBackend",
                                        "allauth.account.auth_backends.AuthenticationBackend"],
            "SOCIALACCOUNT_PROVIDERS": {"hubspot": {"APPS": [{"client_id": ID, "secret": SECRET, "key": ""}]}},
        },
    },
    "social": {
        "login": "/login/hubspot/",
        "callback": "/complete/hubspot/",
        "urls": ("", "social_django.urls"),
        "settings": {
            "INSTALLED_APPS": DJANGO + ["social_django"],
            # the middleware is the one social-auth-app-django documents for turning exceptions into a page
            "MIDDLEWARE": MIDDLEWARE + ["social_django.middleware.SocialAuthExceptionMiddleware"],
            "AUTHENTICATION_BACKENDS": ["social_core.backends.hubspot.HubSpotOAuth2",
                                        "django.contrib.auth.backends.ModelBackend"],
            "SOCIAL_AUTH_HUBSPOT_KEY": ID,
            "SOCIAL_AUTH_HUBSPOT_SECRET": SECRET,
        },
    },
}
LOG = []


class Keep(logging.Handler):
    def emit(self, record):
        line = f"{record.levelname} {record.name}: {record.getMessage()}"
        LOG.append((line, record.exc_info[1] if record.exc_info else None))


def chain(error):
    """The exception and what it was raised from, one line each."""
    lines = []
    while error is not None:
        lines.append(f"{type(error).__module__}.{type(error).__name__}: {error}")
        error = error.__cause__
    return lines


def text_of(response):
    body = re.sub(r"(?s)<(head|script|style).*?</\1>", " ", response.content.decode())
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())


def main():
    p = argparse.ArgumentParser()
    p.add_argument("library", choices=LIBRARIES)
    p.add_argument("--code", default="lab-code")
    p.add_argument("--out")
    a = p.parse_args()
    lib = LIBRARIES[a.library]
    prefix, urls = lib["urls"]
    settings.configure(
        DEBUG=False, SECRET_KEY="lab-only-not-a-secret", ALLOWED_HOSTS=["testserver"], ROOT_URLCONF="__main__", USE_TZ=True,
        DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}},
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend", LOGIN_REDIRECT_URL="/signed-in/",
        DEFAULT_AUTO_FIELD="django.db.models.BigAutoField",
        TEMPLATES=[{"BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True, "OPTIONS": {
            "context_processors": ["django.template.context_processors.request",
                                   "django.contrib.auth.context_processors.auth",
                                   "django.contrib.messages.context_processors.messages"]}}],
        LOGGING_CONFIG=None, **lib["settings"],
    )
    django.setup()
    global urlpatterns
    urlpatterns = [path("signed-in/", lambda request: HttpResponse(f"Hello {request.user.email}")),
                   path(prefix, include(urls))]
    from django.contrib.auth import get_user_model
    from django.core.management import call_command
    from django.test import Client
    from django.test.utils import setup_test_environment

    call_command("migrate", verbosity=0)
    setup_test_environment()  # gives us response.context; the address "testserver" is allowed
    logging.getLogger().addHandler(Keep())
    logging.getLogger().setLevel(logging.INFO)

    client = Client(raise_request_exception=False)
    begin = client.post(lib["login"])
    to = urlsplit(begin.headers.get("Location", ""))
    if begin.status_code != 302 or (to.netloc, to.path) != ("app.hubspot.com", "/oauth/authorize"):
        sys.exit(f"The login button did not lead to HubSpot: {begin.status_code} {begin.headers} {text_of(begin)}")
    state = parse_qs(to.query)["state"][0]
    LOG.clear()
    end = client.get(lib["callback"], {"code": a.code, "state": state})

    users = list(get_user_model().objects.all())
    result = {
        "library": a.library,
        "signed_in": "_auth_user_id" in client.session,
        "status": end.status_code,
        "location": end.headers.get("Location"),
        "page": text_of(end),
        "template": end.templates[0].name if end.templates else None,
        "email": [u.email for u in users],
        "uid": None,
        "exception": [],
        "log": [line for line, _ in LOG],
    }
    if a.library == "allauth":
        from allauth.socialaccount.models import SocialAccount

        result["uid"] = [s.uid for s in SocialAccount.objects.filter(provider="hubspot")]
        # allauth does not log its exception; it hands it to the template
        if end.context and "auth_error" in end.context:
            result["exception"] = chain(end.context["auth_error"]["exception"])
    else:
        from social_django.models import UserSocialAuth

        result["uid"] = [s.uid for s in UserSocialAuth.objects.filter(provider="hubspot")]
    if not result["exception"]:
        result["exception"] = next((chain(e) for _, e in LOG if e), [])
    if result["signed_in"]:
        result["page"] = text_of(client.get(end.headers["Location"]))
    out = json.dumps(result, indent=2)
    print(out)
    if a.out:
        with open(a.out, "w") as f:
            f.write(out)


if __name__ == "__main__":
    main()
