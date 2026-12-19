"""Sign in to the SKY developer sandbox and return an access token."""

import base64
import hashlib
import json
import secrets
import ssl
import subprocess
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

import certifi

AUTH_URL = "https://app.blackbaud.com/oauth/authorize"
TOKEN_URL = "https://oauth2.sky.blackbaud.com/token"
WAIT_SECONDS = 180


def find_env_file() -> Path:
    for folder in Path(__file__).resolve().parents:
        candidate = folder / ".env"
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Could not find .env")


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def code_challenge_for(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).decode("ascii").rstrip("=")


def listen_for_code(expected_state: str) -> str:
    captured: dict[str, str | None] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path != "/callback":
                self.send_response(404)
                self.end_headers()
                return
            query = parse_qs(parsed.query)
            captured["code"] = query.get("code", [None])[0]
            captured["state"] = query.get("state", [None])[0]
            captured["error"] = query.get("error", [None])[0]
            body = b"<p>Authorization received. You can close this window.</p>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            return

    server = HTTPServer(("127.0.0.1", 8000), Handler)
    server.timeout = 1
    deadline = time.time() + WAIT_SECONDS
    while "code" not in captured and time.time() < deadline:
        server.handle_request()
    server.server_close()

    if captured.get("error"):
        raise RuntimeError(f"Authorization denied: {captured['error']}")
    code = captured.get("code")
    if not code:
        raise TimeoutError("Timed out waiting for the browser login")
    if captured.get("state") != expected_state:
        raise RuntimeError("OAuth state did not match")
    return code


def exchange_code(env: dict[str, str], code: str, verifier: str) -> dict:
    client_id = env["BLACKBAUD_CLIENT_ID"]
    client_secret = env["BLACKBAUD_CLIENT_SECRET"]
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("ascii")
    body = urlencode(
        {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": env["BLACKBAUD_REDIRECT_URI"],
            "code_verifier": verifier,
        }
    ).encode("utf-8")
    request = Request(
        TOKEN_URL,
        data=body,
        method="POST",
        headers={
            "Authorization": f"Basic {basic}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
    )
    context = ssl.create_default_context(cafile=certifi.where())
    try:
        with urlopen(request, timeout=30, context=context) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        raise RuntimeError(f"Token exchange failed with HTTP {exc.code}: {detail}") from exc


def login() -> dict[str, str]:
    env = load_env(find_env_file())
    if env.get("BLACKBAUD_ENVIRONMENT") != "sandbox":
        raise RuntimeError("BLACKBAUD_ENVIRONMENT must be sandbox")

    verifier = secrets.token_urlsafe(64)
    state = secrets.token_urlsafe(24)
    authorize_url = AUTH_URL + "?" + urlencode(
        {
            "client_id": env["BLACKBAUD_CLIENT_ID"],
            "response_type": "code",
            "redirect_uri": env["BLACKBAUD_REDIRECT_URI"],
            "state": state,
            "code_challenge": code_challenge_for(verifier),
            "code_challenge_method": "S256",
        }
    )
    subprocess.run(["open", "-a", "Google Chrome", authorize_url], check=False)
    token = exchange_code(env, listen_for_code(state), verifier)

    identity = f"{token.get('environment_name', '')} {token.get('legal_entity_name', '')}".casefold()
    if "sandbox" not in identity and "developer cohort" not in identity:
        raise RuntimeError("Refusing a non-sandbox environment")
    scope = str(token.get("scope", "")).casefold()
    if str(token.get("mode", "")).casefold() != "full" and "fnxt.r" not in scope:
        raise RuntimeError("Financial Edge read scope fnxt.r is missing")

    return {
        "access_token": token["access_token"],
        "environment_name": token.get("environment_name", ""),
        "legal_entity_name": token.get("legal_entity_name", ""),
    }


if __name__ == "__main__":
    session = login()
    print(session["legal_entity_name"])
    print(session["environment_name"])