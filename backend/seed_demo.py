"""Create the optional local demo account without changing an existing account."""
from .auth import database, hash_password

EMAIL = "demo@example.com"
PASSWORD = "JanVicharDemo2026!"

def main():
    with database() as db:
        if db.execute("SELECT id FROM users WHERE email = ?", (EMAIL,)).fetchone():
            print("Demo email already exists. No changes made.")
            return
        db.execute("INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                   ("Demo User", EMAIL, hash_password(PASSWORD)))
    print("Local demo account created:", EMAIL)

if __name__ == "__main__":
    main()
