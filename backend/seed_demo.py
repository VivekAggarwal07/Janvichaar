"""Create the public demo account without changing an existing account."""
from .auth import database, hash_password

EMAIL = "demo@example.com"
PASSWORD = "JanVicharDemo2026!"

def ensure_demo():
    with database() as db:
        if db.execute("SELECT id FROM users WHERE email = ?", (EMAIL,)).fetchone():
            return
        db.execute("INSERT OR IGNORE INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                   ("Demo User", EMAIL, hash_password(PASSWORD)))

def main():
    ensure_demo()
    print("Demo account is available:", EMAIL)

if __name__ == "__main__":
    main()
