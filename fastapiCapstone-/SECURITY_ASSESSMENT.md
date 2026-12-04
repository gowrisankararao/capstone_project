# Security Assessment

## Scope and limits

This is a source-level review of the NetPulse FastAPI API and React dashboard,
including routes, persistence, request/response models, configuration, logging,
and current frontend rendering. It is not a penetration test or a deployment
configuration review. Verification for this pass: 52 backend tests passed and
`npm run build` succeeded. The supplied 69-test reference does not match this
checkout's collected suite.

## Findings

| Area | Classification | Evidence and notes |
| --- | --- | --- |
| Authentication | Already protected | `/auth/login` uses Argon2 verification and returns a 30-minute HS256 bearer token. Required `sub`, `iat`, and `exp` claims are validated with a fixed algorithm; inactive/deleted users and invalid tokens receive generic 401 responses. Tokens are not encrypted. If no secret is configured, a strong random per-process key is generated, invalidating tokens after restart. |
| Authorization | Already protected | Device, alert, and analytics routes require an active database user. Admins may register/update devices; viewers may read but receive 403 for those writes. Health, login, and local documentation remain public. The role and active flag are reloaded from the database for each request. |
| Input validation | Already protected | FastAPI/Pydantic validates request bodies and typed query parameters. Device IDs and names, login passwords and usernames, and device search queries have bounded lengths; device type/status and IPv4 address are constrained, and pagination has bounds. |
| SQL queries | Already protected | Repository database access uses SQLAlchemy ORM expressions and bound query parameters; no hand-built SQL was found in the reviewed application code. |
| XSS | Already protected | The React interface renders values through JSX, which escapes text by default. No `dangerouslySetInnerHTML` or direct `innerHTML` use was found. |
| Error handling | Already protected | Request validation uses FastAPI's validation responses, and known device errors have explicit 404/409 handlers. Unexpected exceptions are re-raised for a server error rather than returned as successful responses; current request logs record exception type and stack locations without exception text. |
| Secrets | Requires review | `.env` is ignored and `.env.example` contains placeholders. A strong random process-local signing secret is generated when `JWT_SECRET_KEY` is absent, with no hardcoded signing fallback. Production should configure a durable secret through a secrets manager/environment so tokens survive restarts, and plan rotation. |
| Logging | Already protected | Structured logging masks sensitive top-level field names, including `hashed_password`; access logs remove query strings, and user-controlled device IDs are restricted before logging. Login failures are logged without usernames, passwords, or tokens. Avoid logging request bodies or nested secret-bearing data. |
| CORS | Already protected | CORS is restricted to the configured origins (default local frontend origins), explicit GET/POST/PATCH methods, and Authorization/Content-Type/X-Request-ID headers; credentials are disabled. Reconfigure exact allowed origins for deployment. |

## User data model

`UserRow` stores a unique indexed username, a password-hash field, a database
constraint limiting roles to `admin` or `viewer`, an active flag, and a UTC
creation timestamp. `UserResponse` intentionally excludes password hashes.
The existing `Base.metadata.create_all()` startup path will create the new
table without dropping or replacing the existing SQLite database or tables.
No users are seeded by this change; the users table begins empty.

## Authentication notes

Argon2 password hashing stores a salted, intentionally expensive verifier; it
does not provide a key for signing. JWT signing uses a separate secret to
authenticate token claims and does not encrypt the token. The frontend keeps
tokens and profiles in React memory only, never local or session storage;
browser refresh therefore requires signing in again. It waits for successful
login and profile retrieval before making protected dashboard requests, clears
in-memory dashboard data on logout, and cancels outstanding requests on
unmount. A 401 returns to login, while 403 reports a permission error without
discarding the session. Frontend role-based control visibility is only a UX
measure; backend authorization is authoritative.

The users table starts empty until the explicit local seed command is run.
`scripts/seed_users.py` reads admin and viewer passwords from ignored `.env`
entries, enforces a 12-character minimum, hashes with Argon2, and skips existing
accounts without overwriting them. The seed command never prints passwords or
hashes. No user-creation API route is provided. Interactive login verification
requires locally configured passwords and a browser; those checks remain
pending if no local `.env` is configured. The probe route is a simulation that
only reads the device and does not change device or alert state.

The local database inspected during this pass contains 21 devices, 6 alerts,
and 0 users. Those device/alert counts were not modified. No local `.env` or
demo password environment values were present, so the real demo accounts were
not seeded and actual admin/viewer logins could not be verified. The isolated
seeder test inserted both roles and confirmed a second run skipped them
without changing their password hashes.

## Route access matrix

| Operation | Public / no valid token | Admin | Viewer |
| --- | --- | --- | --- |
| Health, login, local docs | Allowed | Allowed | Allowed |
| Read devices, alerts, analytics | 401 | Allowed | Allowed |
| Register device / update status | 401 | Allowed | 403 |

The live local API returned 200 for `/health` and 401 for unauthenticated
`GET /devices`. CORS preflight responses allowed both configured origins:
`http://localhost:5173` and `http://127.0.0.1:5173`. In the browser, the login
screen rendered and the show/hide password control worked; at a 390px viewport,
the login card fit horizontally. The screenshot captured during this check
contains no credentials. Admin/viewer interactive login, role controls, logout,
and authenticated refresh remain pending until local demo passwords are set.
Local HTTP is not encrypted in transit. This application does not provide MFA,
refresh tokens, password reset, or production login rate-limiting controls.
