# LegalShield API

FastAPI + SQLAlchemy backend for the LegalShield app: authentication and roles,
profiles, emergency contacts and devices, legal chat (BM25 over stored statutes),
PPC/CrPC section lookup, lawyer/organisation directory and administration.

Runs locally on SQLite and on Vercel with PostgreSQL. The Flutter client lives in
its own project.

## Run locally

```powershell
.\run.ps1
```

The first run creates `.venv` and installs the dependencies. Open
`http://127.0.0.1:8000/docs` for the interactive API documentation.
If PowerShell blocks the script, use `.\run.cmd`. In VS Code you can also press **F5**.

Create local test accounts (citizen, lawyer and admin `@legalshield.test`; the
password is `DEMO_PASSWORD` in `.env`):

```powershell
.\.venv\Scripts\python.exe -m app.cli seed-demo
```

Or create your own administrator (administrators cannot self-register):

```powershell
.\.venv\Scripts\python.exe -m app.cli create-admin --email admin@example.com --name "System Administrator"
```

Run the tests:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Deploy to Vercel

Vercel has no persistent disk, so a hosted **PostgreSQL** database is required
(for example Neon, from the Vercel Marketplace).

1. Create the database and copy its **pooled** connection string.
2. Generate secrets:

   ```powershell
   .\.venv\Scripts\python.exe -m app.cli generate-secrets
   ```

3. Deploy from this folder:

   ```powershell
   npm install -g vercel
   vercel login
   vercel link
   ```

4. In the Vercel project, open **Settings > Environment Variables** and add:

   | Name | Value |
   |---|---|
   | `APP_ENV` | `staging` (demo) or `production` (see below) |
   | `DATABASE_URL` | the PostgreSQL URL |
   | `JWT_SECRET_KEY`, `OTP_PEPPER`, `CNIC_ENCRYPTION_KEY` | from step 2; keep a private copy |
   | `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` | your mail account |
   | `CORS_ORIGINS` | the web app's origin, e.g. `https://legalshield.vercel.app` (`*` allowed in staging) |

5. Publish:

   ```powershell
   vercel --prod
   ```

6. Check `https://<your-project>.vercel.app/api/v1/health` returns
   `{"status":"ok","database":"ok"}`. Tables and statute records are created on the
   first start.

7. Create the administrator **in the hosted database**. In a PowerShell window, set
   the same `DATABASE_URL` and secrets as on Vercel, then run the command:

   ```powershell
   $env:APP_ENV = "development"
   $env:DATABASE_URL = "<postgres url>"
   $env:JWT_SECRET_KEY = "<same as Vercel>"
   $env:OTP_PEPPER = "<same as Vercel>"
   $env:CNIC_ENCRYPTION_KEY = "<same as Vercel>"
   .\.venv\Scripts\python.exe -m app.cli create-admin --email admin@example.com --name "System Administrator"
   ```

   Close that window afterwards so later local runs do not use the hosted database.

After deploying a change to the statute data in `app/db/seed.py`, run
`python -m app.cli init-db` the same way to load it.

### `staging` or `production`?

The 46 seeded statute records are **pending legal-advisor review**. With
`APP_ENV=production` they are hidden from search and chat until an administrator
marks each one reviewed (Admin > Legal sections in the app). Use `staging` for
development demos.

## Layout

```
app/
  main.py        application factory (Vercel entry point)
  cli.py         init-db, create-admin, generate-secrets
  core/          settings, security, error format
  db/            engine, start-up, migrations, statute seed
  models/        database tables
  schemas/       request and response bodies
  api/           dependencies, router, one module per resource under routes/
  services/      business logic
tests/
```

The endpoints are listed in [API.md](API.md).

## Platform limits

- Proof documents are limited to 4 MB (Vercel rejects request bodies over 4.5 MB)
  and are stored in the database.
- Rate limits are counted in the database, so they hold across server instances.
- Database changes are versioned migrations in `app/db/migrations.py`.
