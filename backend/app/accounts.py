"""Local-only account recovery. Requires access to the server/container terminal."""
import argparse
import getpass
import os
from .auth import Accounts, password_hash
from .store import Store

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("command", choices=["reset-password"])
parser.add_argument("username")
args = parser.parse_args()
store = Store(os.getenv("DATABASE_PATH", "data/sevili.db"))
password = getpass.getpass("New password (12–128 characters): ")
if not 12 <= len(password) <= 128:
    raise SystemExit("Use 12–128 characters.")
if password != getpass.getpass("Repeat new password: "):
    raise SystemExit("Passwords did not match.")
with store.connect() as db:
    row = db.execute("SELECT id FROM accounts WHERE username=?",(args.username.strip().lower(),)).fetchone()
    if not row:
        raise SystemExit("Account not found.")
    db.execute("UPDATE accounts SET password=? WHERE id=?",(password_hash(password),row[0]))
    db.execute("DELETE FROM login_sessions WHERE account_id=?",(row[0],))
print("Password changed; all sessions for this account were revoked.")
