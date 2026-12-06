# Auth testing (custom JWT + bcrypt, cookie-based)
- Login: POST /api/auth/login {email,password,remember} -> cookie access_token. Pages: /login (gestionale) and /accesso (same component, portal variant for Utenti).
- First access: POST /api/auth/first-access {email} -> always {"ok":true}; if authorized and without password sets users.activation_token (24h) and emails {APP_URL}/attiva?token=...; POST /api/auth/activate {token,password}.
- Forgot: POST /api/auth/forgot-password {email}; POST /api/auth/reset-password {token,new_password} (token in db.password_reset_tokens).
- Personal link Utenti (role event_user): /accesso-evento/<token> + email code; page /miei-eventi; API /api/my-event-access.
- Emails to @example.com are never sent (reserved test domain): read tokens from MongoDB.
- Seed: cd /app/backend && python3 tests/access_seed.py seed | test (30 checks, mutates: re-seed) | clean. Credentials in /app/memory/test_credentials.md.
