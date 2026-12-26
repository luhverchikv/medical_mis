from collections.abc import Generator
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session, sessionmaker
from app.config import settings

engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)
SessionLocal = sessionmaker(bind=engine, class_=Session, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


def set_tenant_context(session: Session, clinic_id: str, membership_id: str) -> None:
    """Set transaction-local PostgreSQL RLS context after backend authorization.

    Call inside an active transaction, only after verifying that the authenticated
    user has an active membership in clinic_id. Never accept these IDs directly
    from an untrusted request without that verification.
    """
    session.execute(text("SELECT set_config('app.current_clinic_id', :clinic_id, true)"), {"clinic_id": clinic_id})
    session.execute(text("SELECT set_config('app.current_membership_id', :membership_id, true)"), {"membership_id": membership_id})
