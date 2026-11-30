"""'Continue with Google' using Google's OpenID Connect sign-in.

Only the Python standard library is used, so there is nothing extra to install.
The ID token is fetched straight from Google's token endpoint over https with
the client secret, so (as the OpenID Connect spec allows) its claims are
trusted without checking the token signature. The audience, issuer, expiry,
and nonce are still checked.
"""

import base64
import json
import time
import urllib.error
import urllib.parse
import urllib.request

import config

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
ISSUERS = {"https://accounts.google.com", "accounts.google.com"}


class GoogleLoginError(Exception):
    """Sign-in did not finish. The message is safe to show on the page."""


def is_configured():
    return bool(config.GOOGLE_CLIENT_ID and config.GOOGLE_CLIENT_SECRET)


def sign_in_url(redirect_uri, state, nonce):
    query = urllib.parse.urlencode({
        "client_id": config.GOOGLE_CLIENT_ID,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": "openid email",
        "state": state,
        "nonce": nonce,
        "prompt": "select_account",
    })
    return f"{AUTH_URL}?{query}"


def _claims(id_token):
    try:
        payload = id_token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload))
    except (IndexError, ValueError):
        raise GoogleLoginError("Google sent back something unexpected. Try again.")


def verified_email(code, redirect_uri, nonce):
    """Swap Google's one-time code for the person's email address.

    Returns the lower-case email only when Google says it is verified.
    """
    body = urllib.parse.urlencode({
        "code": code,
        "client_id": config.GOOGLE_CLIENT_ID,
        "client_secret": config.GOOGLE_CLIENT_SECRET,
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }).encode()
    request = urllib.request.Request(TOKEN_URL, data=body, method="POST",
                                     headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            tokens = json.loads(response.read())
    except (urllib.error.URLError, OSError, ValueError) as error:
        print(f"[FocusList] Google token request failed: {error!r}", flush=True)
        raise GoogleLoginError("Could not reach Google. Try again, or use your email and password.")

    claims = _claims(tokens.get("id_token") or "")
    if (claims.get("aud") != config.GOOGLE_CLIENT_ID or claims.get("iss") not in ISSUERS
            or claims.get("nonce") != nonce or float(claims.get("exp", 0)) < time.time()):
        raise GoogleLoginError("Google sign-in could not be confirmed. Try again.")
    if claims.get("email_verified") not in (True, "true"):
        raise GoogleLoginError("Google has not verified that email address yet.")
    return (claims.get("email") or "").strip().lower()
