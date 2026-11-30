# Household accounts

Sevili now requires accounts for all care APIs and WebSocket connections. Existing care records remain on the same persistent volume. There are no built-in passwords or public registrations.

## First start

1. Start the stack with `docker compose up --build -d`.
2. Run `docker compose exec backend cat /data/setup-code` in the repository directory. Keep this one-time local code private.
3. Open http://localhost:3000/caregiver/ and enter that code, your chosen username and a password of at least 12 characters. The first caregiver becomes the household owner.
4. Open **Account** in the caregiver app. Create a role-specific invitation for the elderly companion and another for the family contact.
5. In the appropriate app, select **I have an invitation** and create that person's account. Invitations expire after 24 hours and work once.

The three apps can stay signed in as different people in one browser. Passwords use scrypt with unique random salts. Sessions use random tokens stored hashed in SQLite, HttpOnly SameSite cookies, and a seven-day expiry. HTTPS connections receive Secure cookies. Care API responses are marked `no-store`. Session cookies are never stored in browser local storage.

The server enforces each account's role. The elderly account reports care and replies to check-ins; caregiver accounts manage settings, exports, practice journeys and primary responses; family accounts create family notes and check-ins and acknowledge escalated alerts. Read access is household-wide: this is one household per server, not a multi-tenant service or a private journal.

## Managing access

The owner can list accounts and revoke a member's access in **Account**. Revocation invalidates that account's sessions immediately; an existing WebSocket is checked again within 30 seconds. Each member can change their own password; doing so signs out all their sessions. Sign out when using a shared device. Opt-in offline text updates belong to that account's conversation and are not sent under another account.

If a password is forgotten, a person with access to the server terminal can run:

```sh
docker compose exec backend python -m app.accounts reset-password USERNAME
```

The command prompts privately for a new password; it does not print or accept passwords in command arguments. There is no email-reset service. Protect local terminal access, the database volume and backups.

## Scope and limitations

This is household authentication, not a completed production security review. Use a trusted HTTPS endpoint for phones. The database is not encrypted at rest by the app; use an encrypted host disk. There is no MFA, audited clinical integration, multi-household tenancy or closed-app push service. Rate limiting is local to this server (eight failed username attempts per 15 minutes). The app requires a custom request header for mutations and rejects cross-origin requests; no cross-origin API permissions are enabled.

Tests of the care engine bypass authorization only through a test fixture. Separate authentication integration tests exercise the real middleware, cookies, permissions, invitations, expiry, revocation and WebSocket protection.
