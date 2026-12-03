"""One-time local Gmail sender authorization; never prints codes or tokens."""
import argparse
import base64
import csv
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import time
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx

ROOT = Path(__file__).resolve().parents[1]
SCOPE = "https://www.googleapis.com/auth/gmail.send"
TOKEN_URL = "https://oauth2.googleapis.com/token"


def authorization_url(client_id, redirect_uri, state, verifier, sender):
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode().rstrip("=")
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": SCOPE, "state": state, "code_challenge": challenge,
        "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent",
        "login_hint": sender,
    })


def parse_callback(path, state):
    parsed = urlsplit(path)
    if parsed.path != "/oauth/callback":
        raise ValueError("Unexpected callback path")
    query = parse_qs(parsed.query)
    states = query.get("state", [])
    if len(states) != 1 or not secrets.compare_digest(states[0], state):
        raise ValueError("Invalid OAuth state")
    if "error" in query:
        raise PermissionError("Authorization was not granted")
    codes = query.get("code", [])
    if len(codes) != 1 or not codes[0]:
        raise ValueError("Missing authorization code")
    return codes[0]


def save_credentials(destination, data):
    """Publish a private complete file atomically, without overwriting any file."""
    destination.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".gmail-", dir=destination.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            # Restrict the empty file before writing secrets, including on Windows.
            if os.name == "nt":
                try:
                    identity = subprocess.check_output(["whoami", "/user", "/fo", "csv", "/nh"], text=True)
                    sid = next(csv.reader([identity.strip()]))[1]
                    if not sid.startswith("S-1-"):
                        raise ValueError()
                    subprocess.run(["icacls", temporary, "/inheritance:r", "/grant:r",
                                    f"*{sid}:F", "*S-1-5-18:F"], check=True, capture_output=True)
                except (subprocess.SubprocessError, ValueError, IndexError):
                    raise OSError("Cannot secure the credential file") from None
            else:
                os.chmod(temporary, 0o600)
            json.dump(data, stream)
            stream.flush()
            os.fsync(stream.fileno())
        # Both operations fail if another process published the destination first.
        # Windows rename preserves the secured file's ACL within the same directory.
        if os.name == "nt":
            os.rename(temporary, destination)
        else:
            os.link(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def authorize(client_file, destination, sender, *, timeout=900, port=8765):
    if destination.exists():
        raise ValueError("Credential output already exists; choose a new private output path")
    try:
        config = json.loads(client_file.read_text(encoding="utf-8"))["installed"]
        client_id, client_secret = config["client_id"], config["client_secret"]
        if not all(isinstance(v, str) and v.strip() for v in (client_id, client_secret)):
            raise ValueError()
    except (OSError, ValueError, KeyError, TypeError):
        raise ValueError("Expected a Google desktop OAuth client JSON file") from None

    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    result = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Callback URLs contain authorization codes.

        def do_GET(self):
            try:
                code = parse_callback(self.path, state)
            except PermissionError:
                result["denied"] = True
                self.respond(400, "Authorization declined. You can close this tab.")
            except ValueError:
                self.respond(400, "Invalid callback. Return to the Google authorization page.")
            else:
                result["code"] = code
                self.respond(200, "Authorization received. Check the local terminal for completion; you may close this tab.")

        def respond(self, status, body):
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            self.wfile.write(body.encode())

    deadline = time.monotonic() + timeout

    class CallbackServer(HTTPServer):
        def get_request(self):
            connection, address = super().get_request()
            connection.settimeout(max(0.1, min(2, deadline - time.monotonic())))
            return connection, address

    with CallbackServer(("127.0.0.1", port), Handler) as server:
        server.timeout = 1
        redirect_uri = f"http://127.0.0.1:{server.server_port}/oauth/callback"
        print("Open this URL in your browser and authorize only the system sender:", flush=True)
        print(authorization_url(client_id, redirect_uri, state, verifier, sender), flush=True)
        while not result and time.monotonic() < deadline:
            server.handle_request()
    if result.get("denied"):
        raise ValueError("Authorization was declined; no credentials saved")
    if "code" not in result:
        raise ValueError("Authorization timed out; no credentials saved")
    try:
        response = httpx.post(TOKEN_URL, timeout=15, follow_redirects=False, data={
            "client_id": client_id, "client_secret": client_secret, "code": result.pop("code"),
            "code_verifier": verifier, "grant_type": "authorization_code", "redirect_uri": redirect_uri,
        })
        response.raise_for_status()
        token = response.json()
        refresh = token["refresh_token"]
        if not isinstance(refresh, str) or not refresh:
            raise ValueError()
        scope = token.get("scope")
        if not isinstance(scope, str) or set(scope.split()) != {SCOPE}:
            raise ValueError()
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        raise ValueError("Google token exchange failed or did not grant send-only offline access; no credentials saved") from None
    save_credentials(destination, {"client_id": client_id, "client_secret": client_secret,
                                   "refresh_token": refresh})
    print("Gmail credentials saved locally. Mail transport is unchanged; inspect the outbox before enabling Gmail.", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", type=Path, default=ROOT / ".secrets/gmail-client.json")
    parser.add_argument("--output", type=Path, default=ROOT / ".secrets/gmail-token.json")
    parser.add_argument("--sender", default="joinpalsystem@gmail.com")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        authorize(args.client, args.output, args.sender, port=args.port)
    except (ValueError, OSError):
        # No provider response, callback, credential value or traceback is printed.
        print("Authorization did not complete. Check the client file, consent and local port, then try again.")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
