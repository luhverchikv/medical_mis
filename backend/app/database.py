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

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


def set_tenant_context(
    session: Session,
    user_id: str,
    clinic_id: str,
) -> str:
    """
    Устанавливает контекст пользователя и клиники.

    Вызывать только после успешной аутентификации пользователя.
    Проверяет активное членство в выбранной клинике.

    Возвращает ID подтверждённого членства.
    При отсутствии активного членства выбрасывает PermissionError.
    """

    # Контекст действует только в пределах текущей транзакции.
    session.execute(
        text("""
            SELECT set_config(
                'app.current_user_id',
                :user_id,
                true
            )
        """),
        {"user_id": str(user_id)},
    )

    session.execute(
        text("""
            SELECT set_config(
                'app.current_clinic_id',
                :clinic_id,
                true
            )
        """),
        {"clinic_id": str(clinic_id)},
    )

    # RLS разрешает увидеть только активное членство
    # текущего пользователя в выбранной клинике.
    membership_id = session.execute(
        text("""
            SELECT id
            FROM clinic_memberships
            WHERE user_id = :user_id
              AND clinic_id = :clinic_id
              AND is_active IS TRUE
            LIMIT 1
        """),
        {
            "user_id": str(user_id),
            "clinic_id": str(clinic_id),
        },
    ).scalar_one_or_none()

    if membership_id is None:
        raise PermissionError(
            "У пользователя нет активного членства в этой клинике."
        )

    # Устанавливаем подтверждённое членство.
    session.execute(
        text("""
            SELECT set_config(
                'app.current_membership_id',
                :membership_id,
                true
            )
        """),
        {"membership_id": str(membership_id)},
    )

    return str(membership_id)