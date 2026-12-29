import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from pathlib import Path
from threading import Lock

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

router = APIRouter(prefix="/auth")
COOKIE = "janvichar_session"
DEMO_EMAIL = "demo@example.com"
ITERATIONS = 600_000
attempts = defaultdict(deque)
attempt_lock = Lock()

@contextmanager
def database():
    path = Path(os.getenv("JANVICHAR_DB", str(Path(__file__).resolve().parent.parent / "data" / "accounts.sqlite3")))
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys = ON")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL, plan TEXT NOT NULL DEFAULT 'free',
                billing_period TEXT NOT NULL DEFAULT 'monthly'
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
                expires INTEGER NOT NULL
            );
        """)
        if "billing_period" not in {row["name"] for row in db.execute("PRAGMA table_info(users)")}:
            db.execute("ALTER TABLE users ADD COLUMN billing_period TEXT NOT NULL DEFAULT 'monthly'")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS).hex()
    return "$".join((str(ITERATIONS), salt, digest))

def verify_password(password, stored):
    try:
        iterations, salt, digest = stored.split("$")
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iterations)).hex()
        return hmac.compare_digest(actual, digest)
    except (ValueError, TypeError):
        return False

def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()

def public_user(row):
    return {key: row[key] for key in ("id", "name", "email", "plan", "billing_period")}

def check_origin(request):
    origin = request.headers.get("origin")
    if origin and origin.rstrip("/") != str(request.base_url).rstrip("/"):
        raise HTTPException(403, "Invalid request origin")

def limit_attempts(request):
    key = request.client.host if request.client else "unknown"
    now = time.monotonic()
    with attempt_lock:
        queue = attempts[key]
        while queue and now - queue[0] > 300:
            queue.popleft()
        if len(queue) >= 20:
            raise HTTPException(429, "Too many attempts. Try again in five minutes.")
        queue.append(now)

def validate_password(password):
    if not 12 <= len(password) <= 128:
        raise HTTPException(400, "Password must contain 12 to 128 characters")

def create_session(db, user_id, request, response, remember=False):
    token = secrets.token_urlsafe(32)
    duration = 30 * 86400 if remember else 12 * 3600
    db.execute("DELETE FROM sessions WHERE expires <= ?", (int(time.time()),))
    db.execute("INSERT INTO sessions VALUES (?, ?, ?)",
               (token_hash(token), user_id, int(time.time()) + duration))
    response.set_cookie(COOKIE, token, max_age=duration if remember else None,
                        httponly=True, secure=request.url.scheme == "https" or os.getenv("COOKIE_SECURE") == "1",
                        samesite="lax", path="/")

def current_user(request: Request):
    token = request.cookies.get(COOKIE)
    if not token:
        raise HTTPException(401, "Please log in")
    with database() as db:
        row = db.execute("""SELECT users.* FROM users JOIN sessions ON users.id = sessions.user_id
                            WHERE sessions.token_hash = ? AND sessions.expires > ?""",
                         (token_hash(token), int(time.time()))).fetchone()
    if not row:
        raise HTTPException(401, "Please log in")
    return public_user(row)

class Signup(BaseModel):
    name: str
    email: str
    password: str

class Login(BaseModel):
    email: str
    password: str
    remember: bool = False

class Plan(BaseModel):
    plan: str
    period: str = "monthly"

class ProfileUpdate(BaseModel):
    name: str

class PasswordUpdate(BaseModel):
    current_password: str
    new_password: str

@router.post("/signup")
def signup(data: Signup, request: Request, response: Response):
    check_origin(request)
    limit_attempts(request)
    name, email = data.name.strip(), data.email.strip().lower()
    if email == DEMO_EMAIL:
        raise HTTPException(409, "This email is reserved for the demo account")
    if not 1 <= len(name) <= 100 or len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise HTTPException(400, "Enter a valid name and email address")
    validate_password(data.password)
    hashed = hash_password(data.password)
    try:
        with database() as db:
            cursor = db.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                                (name, email, hashed))
            user_id = cursor.lastrowid
            create_session(db, user_id, request, response)
            row = db.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    except sqlite3.IntegrityError:
        raise HTTPException(409, "An account with this email already exists")
    return public_user(row)

@router.post("/login")
def login(data: Login, request: Request, response: Response):
    check_origin(request)
    limit_attempts(request)
    if len(data.password) > 128 or len(data.email) > 254:
        raise HTTPException(401, "Invalid email or password")
    with database() as db:
        row = db.execute("SELECT * FROM users WHERE email = ?", (data.email.strip().lower(),)).fetchone()
        stored = row["password_hash"] if row else "$".join((str(ITERATIONS), "0" * 32, "0" * 64))
        valid = verify_password(data.password, stored)
        if not row or not valid:
            raise HTTPException(401, "Invalid email or password")
        old = request.cookies.get(COOKIE)
        if old:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(old),))
        create_session(db, row["id"], request, response, data.remember)
    return public_user(row)

@router.get("/me")
def me(user=Depends(current_user)):
    return user

@router.post("/logout")
def logout(request: Request, response: Response):
    check_origin(request)
    token = request.cookies.get(COOKIE)
    if token:
        with database() as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash(token),))
    response.delete_cookie(COOKIE, path="/", httponly=True, samesite="lax")
    return {"ok": True}

@router.post("/plan")
def set_plan(data: Plan, request: Request, user=Depends(current_user)):
    check_origin(request)
    if user["email"] == DEMO_EMAIL:
        raise HTTPException(403, "Demo account settings cannot be changed")
    if data.plan not in ("free", "starter", "pro", "enterprise") or data.period not in ("monthly", "annual"):
        raise HTTPException(400, "Invalid plan")
    with database() as db:
        db.execute("UPDATE users SET plan = ?, billing_period = ? WHERE id = ?", (data.plan, data.period, user["id"]))
    return {"plan": data.plan, "period": data.period}

@router.post("/profile")
def update_profile(data: ProfileUpdate, request: Request, user=Depends(current_user)):
    check_origin(request)
    if user["email"] == DEMO_EMAIL:
        raise HTTPException(403, "Demo account settings cannot be changed")
    name = data.name.strip()
    if not 1 <= len(name) <= 100:
        raise HTTPException(400, "Name must contain 1 to 100 characters")
    with database() as db:
        db.execute("UPDATE users SET name = ? WHERE id = ?", (name, user["id"]))
    return {**user, "name": name}

@router.post("/password")
def update_password(data: PasswordUpdate, request: Request, user=Depends(current_user)):
    check_origin(request)
    if user["email"] == DEMO_EMAIL:
        raise HTTPException(403, "Demo account settings cannot be changed")
    validate_password(data.new_password)
    if len(data.current_password) > 128:
        raise HTTPException(400, "Invalid current password")
    with database() as db:
        row = db.execute("SELECT password_hash FROM users WHERE id = ?", (user["id"],)).fetchone()
        if not verify_password(data.current_password, row["password_hash"]):
            raise HTTPException(400, "Invalid current password")
        db.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(data.new_password), user["id"]))
        db.execute("DELETE FROM sessions WHERE user_id = ? AND token_hash != ?",
                   (user["id"], token_hash(request.cookies[COOKIE])))
    return {"ok": True}
