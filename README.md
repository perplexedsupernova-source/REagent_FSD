# ReAgent — deployment-ready Django starter project

ReAgent is a multi-institution chemical inventory management application built with Django. It includes account approval workflows, role-aware inventory visibility, stock transaction history, chemical catalogue, storage locations and an optional AI assistant.

## Important deployment architecture

- Django is the backend framework.
- PostgreSQL is the recommended production database.
- SQLite is automatically used only when `DATABASE_URL` is absent (local development convenience). **Do not use SQLite on Vercel production**: Vercel function filesystems are ephemeral/read-only for durable writes.
- Vercel hosts the Django Python application. PostgreSQL must be provided by a persistent managed database service (for example Neon, Supabase, or another PostgreSQL host).

## Before deployment

1. Create a persistent PostgreSQL database with your chosen provider.
2. Copy its connection URL (`postgresql://...`) and keep it private.
3. Create a GitHub repository and upload the extracted project files to its root.
4. Import that repository into Vercel.
5. Set these Vercel Project Environment Variables for Production (and Preview if needed):
   - `DJANGO_SECRET_KEY`: a long random secret (never commit it)
   - `DJANGO_DEBUG`: `False`
   - `DJANGO_ALLOWED_HOSTS`: `.vercel.app,your-custom-domain.example`
   - `DATABASE_URL`: PostgreSQL connection URL
   - `CSRF_TRUSTED_ORIGINS`: `https://your-project.vercel.app`
   - `GEMINI_API_KEY`: optional; required for live AI answers
   - `GEMINI_MODEL`: optional; defaults to `gemini-3.5-flash-lite`
7. Deploy. If the Vercel build does not run migrations automatically, use the provider's supported one-off command environment or a secure CI workflow to run `python manage.py migrate --run-syncdb --noinput` against the production database. Do not expose a public migration endpoint.
8. Create the initial Website Admin securely. Recommended: run `python manage.py createsuperuser` from a trusted one-off environment with the same production environment variables. The account is assigned the Website Admin role automatically when it is a Django superuser.

## Local development (optional; not required for the user to deploy via GitHub/Vercel)

```bash
python -m venv .venv
# activate the environment, then:
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Without `DATABASE_URL`, Django uses `db.sqlite3` locally. With `DATABASE_URL`, it uses PostgreSQL.

## Validation status

Run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and the project's tests in the same environment and dependency versions used for deployment. Verify the Vercel deployment and a database backup before applying schema migrations. A successful source update alone does not prove that the production deployment or database has been validated.

## Current functional scope

- Institution application and Website Admin approval
- Individual registration under an approved institution, pending Admin approval
- Role-based inventory scoping for Website Admin, Admin, Institution Head, Inventory Staff and Student
- Chemical catalogue with CAS number and basic properties
- Department inventory records and storage location association
- Add, remove and set-stock transactions with actor and before/after quantities
- Transaction history
- AI chat endpoint with permission-scoped inventory context; requires an API key
- Django admin for platform operations

## Known setup notes / limitations to complete before production

- Department creation and full user/role administration screens are not yet exposed as dedicated user-facing workflows; use Django admin or extend the institution admin dashboard.
- The initial Website Admin must be provisioned securely as described above.
- The AI assistant is optional and requires a valid Gemini API key (`GEMINI_API_KEY`); its model can be selected with `GEMINI_MODEL`. It is not a substitute for official SDS documents or institutional chemical safety procedures.
- Validate the Vercel Python runtime and migration workflow with the selected Vercel project settings before inviting users. This archive is a project source package, not proof of a successful live deployment.
- Add institution-specific backups, monitoring, rate limits, and security review before production use.
