"""Local household accounts. Passwords and bearer tokens are never stored in plaintext."""

import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from pathlib import Path

from fastapi import HTTPException
from starlette.responses import JSONResponse

ROLES = {"elderly", "caregiver", "family"}
TTL = 7 * 86400


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def password_hash(password, salt=None):
    salt = salt or secrets.token_hex(16)
    value = hashlib.scrypt(
        password.encode(), salt=bytes.fromhex(salt), n=16384, r=8, p=1
    ).hex()
    return salt + ":" + value


def password_ok(password, encoded):
    return hmac.compare_digest(password_hash(password, encoded.split(":")[0]), encoded)


class Accounts:
    def __init__(self, store, demo_mode=False):
        self.store = store
        self.demo_mode = demo_mode
        with store.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS accounts (id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL, admin INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE IF NOT EXISTS login_sessions (token TEXT PRIMARY KEY, account_id TEXT NOT NULL, expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS invites (token TEXT PRIMARY KEY, role TEXT NOT NULL, expires REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS auth_attempts (key TEXT PRIMARY KEY, count INTEGER NOT NULL, started REAL NOT NULL);
                CREATE TABLE IF NOT EXISTS conversation_owners (id TEXT PRIMARY KEY, account_id TEXT NOT NULL);
            """)
        setup_directory = Path("/tmp/sevili") if store.database_url else Path(store.path).parent
        setup_directory.mkdir(parents=True, exist_ok=True)
        self.setup_path = setup_directory / "setup-code"
        if not self.demo_mode and not self.configured() and not self.setup_path.exists():
            code = os.getenv("SEVILI_SETUP_CODE")
            if store.database_url and not code:
                raise RuntimeError("Set SEVILI_SETUP_CODE before first hosted account setup.")
            fd = os.open(self.setup_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            with os.fdopen(fd, "w") as file:
                file.write(code or secrets.token_urlsafe(24))

    def configured(self):
        with self.store.connect() as db:
            return bool(db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone())

    def throttle(self, key):
        with self.store.connect() as db:
            now = time.time()
            db.execute("DELETE FROM auth_attempts WHERE started < ?", (now - 900,))
            row = db.execute(
                "SELECT count FROM auth_attempts WHERE key=?", (key,)
            ).fetchone()
            if row and row[0] >= 8:
                raise HTTPException(429, "Too many attempts. Please wait 15 minutes.")
            db.execute(
                "INSERT INTO auth_attempts VALUES (?,1,?) ON CONFLICT(key) DO UPDATE SET count=auth_attempts.count+1",
                (key, now),
            )

    def create(self, username, password, role, code, setup=False):
        username = username.strip().lower()
        if not 3 <= len(username) <= 60 or not all(
            c.isalnum() or c in "._-" for c in username
        ):
            raise HTTPException(
                422,
                "Use 3–60 letters, numbers, dots, underscores or hyphens for your username.",
            )
        if not 12 <= len(password) <= 128:
            raise HTTPException(422, "Use a password of 12–128 characters.")
        if role not in ROLES:
            raise HTTPException(422, "Choose a valid role.")
        encoded = password_hash(password)
        with self.store.connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if setup:
                if db.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
                    raise HTTPException(409, "Household setup is already complete.")
                if (
                    role != "caregiver"
                    or not self.setup_path.exists()
                    or not hmac.compare_digest(
                        code, self.setup_path.read_text().strip()
                    )
                ):
                    raise HTTPException(403, "The local setup code is incorrect.")
            else:
                invite = db.execute(
                    "SELECT * FROM invites WHERE token=? AND expires>?",
                    (digest(code), time.time()),
                ).fetchone()
                if not invite or invite["role"] != role:
                    raise HTTPException(
                        403,
                        "This invitation is invalid, expired or for a different role.",
                    )
            try:
                db.execute(
                    "INSERT INTO accounts VALUES (?,?,?,?,?)",
                    (secrets.token_hex(16), username, encoded, role, int(setup)),
                )
            except sqlite3.IntegrityError:
                raise HTTPException(409, "That username is already in use.")
            if not setup:
                db.execute("DELETE FROM invites WHERE token=?", (digest(code),))
        if setup:
            self.setup_path.unlink(missing_ok=True)
        return {"created": True}

    def login(self, username, password, role):
        with self.store.connect() as db:
            row = db.execute(
                "SELECT * FROM accounts WHERE username=? AND role=?",
                (username.strip().lower(), role),
            ).fetchone()
        # Dummy derivation keeps unknown-user requests on the same expensive path.
        encoded = (
            row["password"]
            if row
            else password_hash("unused-dummy-password", "00" * 16)
        )
        if not password_ok(password, encoded) or not row:
            raise HTTPException(
                401, "The username, password or selected app is incorrect."
            )
        token = secrets.token_urlsafe(32)
        with self.store.connect() as db:
            db.execute("DELETE FROM login_sessions WHERE expires<?", (time.time(),))
            db.execute(
                "INSERT INTO login_sessions VALUES (?,?,?)",
                (digest(token), row["id"], time.time() + TTL),
            )
        return token, {k: row[k] for k in ("id", "username", "role", "admin")}

    def resolve(self, token):
        if not token:
            return None
        with self.store.connect() as db:
            row = db.execute(
                "SELECT a.id,a.username,a.role,a.admin FROM accounts a JOIN login_sessions s ON a.id=s.account_id WHERE s.token=? AND s.expires>?",
                (digest(token), time.time()),
            ).fetchone()
        return dict(row) if row else None

    def own(self, session, account):
        if self.demo_mode:
            return
        # Demo sessions derive from the originating conversation.
        key = session[5:] if session.startswith("demo-") else session
        with self.store.connect() as db:
            db.execute(
                "INSERT OR IGNORE INTO conversation_owners VALUES (?,?)", (key, account)
            )
            owner = db.execute(
                "SELECT account_id FROM conversation_owners WHERE id=?", (key,)
            ).fetchone()
        if owner[0] != account:
            raise HTTPException(
                403, "This conversation belongs to a different account."
            )

    async def authorize(self, request):
        path, method = request.url.path, request.method
        if not path.startswith("/api/") or path == "/api/health":
            return
        role = request.headers.get("x-sevili-role", "caregiver")
        if role not in ROLES:
            raise HTTPException(400, "Invalid app role.")
        if method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            if request.headers.get("x-sevili-request") != "1" or (
                origin
                and origin
                not in {
                    f"http://{request.headers.get('host')}",
                    f"https://{request.headers.get('host')}",
                }
            ):
                raise HTTPException(403, "Request origin could not be verified.")
        if self.demo_mode:
            if path.startswith("/api/auth/"):
                raise HTTPException(404, "This demo has no authentication.")
            request.state.user = {"id": "demo-" + role, "username": "demo-" + role, "role": role, "admin": 0}
            return
        if path in {
            "/api/auth/status",
            "/api/auth/login",
            "/api/auth/setup",
            "/api/auth/join",
        }:
            return
        user = self.resolve(request.cookies.get("sevili_" + role))
        if not user or user["role"] != role:
            raise HTTPException(401, "Please sign in to this Sevili app.")
        request.state.user = user
        if path.startswith("/api/auth/"):
            return
        caregiver_only = path in {
            "/api/settings",
            "/api/export",
            "/api/demo",
            "/api/query",
        }
        if caregiver_only and role != "caregiver":
            raise HTTPException(403, "This action requires the caregiver account.")
        if path in {"/api/notes", "/api/checkins", "/api/receipts"} or path.endswith(
            "/acknowledge"
        ):
            if role == "elderly":
                raise HTTPException(
                    403, "This action requires a caregiver or family account."
                )
        if (
            path in {"/api/monitoring", "/api/audio/classify", "/api/checkins/respond"}
            and role != "elderly"
        ):
            raise HTTPException(403, "Use the elderly companion for care reports.")
        if path == "/api/report" and role == "family":
            raise HTTPException(403, "Use the elderly companion for care reports.")
        if path == "/api/audio/transcribe" and role == "family":
            raise HTTPException(
                403,
                "Voice transcription is available in the companion and caregiver apps.",
            )
        if request.headers.get("content-type", "").startswith("application/json"):
            try:
                body = await request.json()
            except (ValueError, json.JSONDecodeError):
                return
            if isinstance(body, dict):
                if body.get("role", role) != role:
                    raise HTTPException(
                        403, "An account cannot act as a different role."
                    )
                if isinstance(body.get("session_id"), str):
                    if not 1 <= len(body["session_id"]) <= 100:
                        raise HTTPException(422, "Invalid conversation identifier.")
                    self.own(body["session_id"], user["id"])
                if isinstance(body.get("request_id"), str):
                    if not 8 <= len(body["request_id"]) <= 100:
                        raise HTTPException(422, "Invalid request identifier.")
                    self.own("request:" + body["request_id"], user["id"])
        if path.startswith("/api/sessions/"):
            session_id = path.split("/")[3]
            if not 1 <= len(session_id) <= 100:
                raise HTTPException(422, "Invalid conversation identifier.")
            self.own(session_id, user["id"])


def register_auth(app, accounts):
    from fastapi import Request
    from pydantic import BaseModel, Field

    class Credentials(BaseModel):
        username: str = Field(min_length=1, max_length=60)
        password: str = Field(min_length=1, max_length=128)
        role: str = "caregiver"
        code: str = Field(default="", max_length=200)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        try:
            await accounts.authorize(request)
            response = await call_next(request)
        except HTTPException as exc:
            response = JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    def set_session(response, request, role, token):
        response.set_cookie(
            "sevili_" + role,
            token,
            max_age=TTL,
            httponly=True,
            secure=request.url.scheme == "https"
            or request.headers.get("origin", "").startswith("https://"),
            samesite="strict",
            path="/api",
        )

    @app.get("/api/auth/status")
    def status(request: Request):
        role = request.headers.get("x-sevili-role", "caregiver")
        return {
            "configured": accounts.configured(),
            "user": accounts.resolve(request.cookies.get("sevili_" + role)),
        }

    @app.post("/api/auth/setup")
    def setup(body: Credentials, request: Request):
        accounts.throttle(
            "setup:" + (request.client.host if request.client else "local")
        )
        return accounts.create(
            body.username, body.password, body.role, body.code, setup=True
        )

    @app.post("/api/auth/join")
    def join(body: Credentials, request: Request):
        accounts.throttle(
            "join:" + (request.client.host if request.client else "local")
        )
        return accounts.create(body.username, body.password, body.role, body.code)

    @app.post("/api/auth/login")
    def login(body: Credentials, request: Request):
        accounts.throttle("login:" + body.username.strip().lower())
        token, user = accounts.login(body.username, body.password, body.role)
        with accounts.store.connect() as db:
            db.execute(
                "DELETE FROM auth_attempts WHERE key=?",
                ("login:" + body.username.strip().lower(),),
            )
        response = JSONResponse({"user": user})
        set_session(response, request, body.role, token)
        return response

    @app.post("/api/auth/logout")
    def logout(request: Request):
        role = request.state.user["role"]
        with accounts.store.connect() as db:
            db.execute(
                "DELETE FROM login_sessions WHERE token=?",
                (digest(request.cookies.get("sevili_" + role, "")),),
            )
        response = JSONResponse({"signed_out": True})
        response.delete_cookie("sevili_" + role, path="/api")
        return response

    @app.post("/api/auth/invites")
    async def invite(request: Request):
        if not request.state.user["admin"]:
            raise HTTPException(403, "Only the household owner can invite accounts.")
        body = await request.json()
        role = body.get("role")
        if role not in ROLES:
            raise HTTPException(422, "Choose a valid role.")
        token = secrets.token_urlsafe(24)
        with accounts.store.connect() as db:
            db.execute("DELETE FROM invites WHERE expires<?", (time.time(),))
            db.execute(
                "INSERT INTO invites VALUES (?,?,?)",
                (digest(token), role, time.time() + 86400),
            )
        return {"code": token, "role": role, "expires_in_hours": 24}

    @app.get("/api/auth/accounts")
    def members(request: Request):
        if not request.state.user["admin"]:
            raise HTTPException(403, "Only the household owner can manage accounts.")
        with accounts.store.connect() as db:
            return {
                "accounts": [
                    dict(row)
                    for row in db.execute("SELECT id,username,role,admin FROM accounts")
                ]
            }

    @app.delete("/api/auth/accounts/{account_id}")
    def revoke(account_id: str, request: Request):
        if not request.state.user["admin"]:
            raise HTTPException(403, "Only the household owner can manage accounts.")
        if account_id == request.state.user["id"]:
            raise HTTPException(
                409, "The household owner cannot revoke their own account."
            )
        with accounts.store.connect() as db:
            db.execute("DELETE FROM login_sessions WHERE account_id=?", (account_id,))
            changed = db.execute(
                "DELETE FROM accounts WHERE id=? AND admin=0", (account_id,)
            ).rowcount
        if not changed:
            raise HTTPException(404, "Account not found.")
        return {"revoked": True}

    @app.post("/api/auth/password")
    async def change_password(request: Request):
        body = await request.json()
        current, new = body.get("current_password", ""), body.get("new_password", "")
        if (
            not isinstance(current, str)
            or not isinstance(new, str)
            or not 12 <= len(new) <= 128
            or len(current) > 128
        ):
            raise HTTPException(422, "Use a new password of 12–128 characters.")
        user = request.state.user
        accounts.throttle("password:" + user["id"])
        with accounts.store.connect() as db:
            row = db.execute(
                "SELECT password FROM accounts WHERE id=?", (user["id"],)
            ).fetchone()
            if not password_ok(current, row[0]):
                raise HTTPException(403, "The current password is incorrect.")
            db.execute(
                "UPDATE accounts SET password=? WHERE id=?",
                (password_hash(new), user["id"]),
            )
            db.execute("DELETE FROM login_sessions WHERE account_id=?", (user["id"],))
        response = JSONResponse({"changed": True})
        response.delete_cookie("sevili_" + user["role"], path="/api")
        return response
