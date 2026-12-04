# LegalShield Modules 1-3: implementation notes (code vs. documentation)

Use this to update the FYP documents so they describe the code as built.

## Deliberate differences from the written documents
| Topic | Documents say | Code does |
|---|---|---|
| Identity / OTP delivery | Pakistani phone number + SMS | **Email + SMTP** verification code. Phone is optional and not verified (deferred). |
| Dev OTP in response | Returned in dev mode | **Never returned** (stricter). |
| Admin accounts | Created by script only | `python -m app.cli create-admin`, **plus** an `admin` registration request that stays pending until an active admin approves. |
| Lawyer / NGO accounts | Pending, approval "not built" | Can log in with `verification_status=pending`; upload proof via `POST /users/me/proof-document`; an admin approves or rejects (`/admin/requests`). Approval needs the proof on file. |
| Proof document at registration | Part of registration | **Part of registration** for lawyers and NGOs: `POST /auth/register/professional` (multipart, JPG/PNG/PDF, 4 MB (Vercel request limit), stored in the database, checked by file signature). Plain `/auth/register` rejects those roles. A replacement can be uploaded later via `POST /users/me/proof-document`. |
| Mobile number / CNIC | Pakistani mobile + CNIC format | Optional at registration; validated (Pakistani mobile only, stored as `+923XXXXXXXXX`; CNIC 13 digits, stored as `XXXXX-XXXXXXX-X`, encrypted). The verification code goes to **email only**; phone is not verified (deferred). |
| CNIC in profile | Masked | Omitted from responses; stored Fernet-encrypted with a keyed lookup hash. |
| API prefix | `/api/v1` | `/api/v1` (configurable `API_PREFIX`); `/health` stays at root. |
| Emergency contacts | `/users/me/contacts` | `/users/me/emergency-contacts` (also PATCH). |
| Errors | "structured" | `{"detail": ..., "error": {"status": n, "message": "..."}}` |
| Section lookup of a missing record | not-covered result | `200 {"covered": false, "message": ...}`; search returns `covered:false` when empty. |
| Chat request | `messages[]`, language hint | Accepts `messages[]` (max 50, last from user) **or** a single `message`, plus `language` (English/Urdu/Roman Urdu). |
| Chat out-of-scope | refused | Evasion/rule-override are **refused** (`refused:true`); other off-topic questions get the **not-covered + lawyer** answer. |
| Chat provider | mock/configurable | `CHAT_PROVIDER=mock` (extractive). Unknown provider or failure gives 503. |

## Additions not in the documents
Admin router (list users, approve/reject, change status, view proof), account statuses, emergency-contact PATCH, device list/revoke, `all_sessions` logout, `/health`, Flutter client (registration form with phone, CNIC, Bar Council / organisation / districts and proof picker; chat and section screens S-19/S-20 call the API when signed in, and fall back to prototype data when signed out).

## Known limitations (state them in the report)
- Rate limits (login 10 per 10 min per email, chat 30 per hour per user) are counted in the database, so they hold across server instances.
- Schema changes are applied by versioned migrations in `app/db/migrations.py` (recorded in `schema_migrations`, safe to repeat). They run at start-up, or with `python -m app.cli init-db`.
- The statute data (`app/db/seed.py`: 31 PPC + 15 CrPC sections) is taken from the Sindh Judicial Academy consolidated Acts and CrPC Schedule II / s.345, and is **pending legal-advisor review** (`review_status=pending_legal_review`, `reviewed_by_advisor=False`). `review_notes` lists every source misprint corrected and every classification that must be confirmed. An administrator records advisor review per section in the app. Seeding is repeatable and never overwrites a section an administrator has edited.
- Unreviewed records are served only in development (`ALLOW_UNREVIEWED_SECTIONS` empty = on in development, off in production; production refuses to start with it on).
- Roman Urdu / Urdu retrieval uses a small keyword dictionary (`QUERY_EXPANSION` in `services/chat.py`), not a trained model. Quality must be evaluated.
- CORS defaults to `*`. Deployed environments (`staging`, `production`) require real secrets, a CNIC key and SMTP; `production` also requires explicit origins and serves only advisor-reviewed statutes.
- The backend is a separate project (`legalshield-backend`) deployed to Vercel with PostgreSQL. SOS, evidence vault, documents, guides, incident reports and analytics have no API yet and remain sample screens.
- Phone-number change (S-14) and phone verification remain prototype/deferred.
- Rotate the SMTP app password that was in the original `.env`.
