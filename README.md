# Medical MIS — database foundation

This is a starter backend database package for a clinic-based, multi-tenant medical web application.

## Stack
- PostgreSQL 15+
- SQLAlchemy 2.0
- Alembic
- psycopg 3
- AES-256-GCM application-level field encryption

## Important design notes
- A patient belongs to a clinic (`clients.clinic_id`), not permanently to one doctor.
- `client_specialists` controls which specialists are assigned to a patient.
- Tenant-owned rows include `clinic_id`; composite foreign keys prevent cross-clinic references.
- PostgreSQL RLS is enabled by the initial migration. The application must set the transaction-local `app.current_clinic_id` only after verifying the authenticated user's active clinic membership.
- The runtime database role must not own the tables and must not have `BYPASSRLS`. Use a separate migration/owner role for Alembic.
- Sensitive fields are stored as BYTEA ciphertext. The AES key in `.env` is for local development only; production requires KMS/HSM-backed key management, rotation, backup and recovery procedures.
- Do not put patient names, diagnoses, complaints, phone numbers or other health data in Telegram messages.

## Setup

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
cp .env.example .env
```

Generate a development encryption key:

```bash
python -c "import os,base64; print(base64.b64encode(os.urandom(32)).decode())"
```

Put the result in `DATA_ENCRYPTION_KEY_B64` in `.env`. Set `DATABASE_URL` to your PostgreSQL connection string.

Create an empty database and run:

```bash
alembic upgrade head
```

## Important first-migration note
`0001_initial_schema.py` is a bootstrap migration using the SQLAlchemy metadata to create the initial schema, followed by explicit RLS policies. This is convenient for a brand-new prototype database. For production release, freeze this schema and replace the metadata-driven bootstrap with reviewed explicit Alembic operations (or generate and review an explicit initial revision). Never edit an already-applied migration; create a new revision.

## RLS transaction context
After authentication, verify membership using a trusted backend path, then set tenant context inside the same transaction as all tenant queries:

```python
with SessionLocal.begin() as session:
    # First verify user_id -> active clinic_membership in trusted auth code.
    set_tenant_context(session, clinic_id=str(clinic_id), membership_id=str(membership_id))
    # Tenant-scoped queries follow here.
```

Do not expose `set_tenant_context` as an endpoint that accepts arbitrary clinic IDs. The authentication/bootstrap flow needs a narrowly scoped way to validate membership before setting RLS context. In production, use a separate DB role or a carefully reviewed SECURITY DEFINER function for that lookup.

## Encryption use

```python
from app.services.encryption import encrypt_text, decrypt_text
ciphertext = encrypt_text("Иванов Иван", purpose="clients.first_name")
plaintext = decrypt_text(ciphertext, purpose="clients.first_name")
```

Use a different `purpose` string for every field to prevent ciphertext from being substituted between columns. Encrypt/decrypt only in backend service code. Do not return ciphertext to the browser.

## Known next implementation tasks
1. Add auth endpoints and Argon2id password hashing.
2. Implement clinic membership verification and tenant context middleware/dependency.
3. Add RLS policies to any future tenant tables and tests for cross-tenant access.
4. Add a key-management abstraction and key rotation before real patient data is used.
5. Implement an atomic outbox worker and Telegram bot linking flow.
6. Add appointment overlap exclusion constraint after deciding whether parallel appointments/rooms are supported.
7. Add immutable audit-log permissions and signed-note update workflow.
8. Add automated tests for constraints, RLS, encryption, and role permissions.

This starter is not yet a certified or production-ready medical record system. Use synthetic data until security, privacy, legal and operational reviews are complete.
