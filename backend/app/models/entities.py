
"""SQLAlchemy entities for the multi-tenant Medical MIS MVP.

Database-level protections such as RLS, immutable signed examinations,
append-only versions/audit logs, and specialist-role validation must also
be implemented in reviewed Alembic migrations.
"""

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    and_,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint, INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship, foreign

from .base import Base, UUIDPrimaryKey, TimestampMixin


class Clinic(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "clinics"

    name: Mapped[str] = mapped_column(String(255), nullable=False)
    address: Mapped[Optional[str]] = mapped_column(Text)
    phone: Mapped[Optional[str]] = mapped_column(String(30))
    email: Mapped[Optional[str]] = mapped_column(String(255))

    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="UTC",
        server_default=text("'UTC'"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )


class User(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )

    memberships: Mapped[list["ClinicMembership"]] = relationship(
        back_populates="user"
    )

    __table_args__ = (
        # Email uniqueness is case-insensitive.
        Index(
            "uq_users_email_lower",
            text("lower(email)"),
            unique=True,
        ),
        Index("ix_users_active", "is_active"),
    )


class ClinicMembership(Base, UUIDPrimaryKey):
    __tablename__ = "clinic_memberships"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
    )

    role: Mapped[str] = mapped_column(String(30), nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    user: Mapped["User"] = relationship(back_populates="memberships")
    clinic: Mapped["Clinic"] = relationship()

    __table_args__ = (
        UniqueConstraint(
            "clinic_id",
            "user_id",
            name="uq_membership_clinic_user",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_membership_clinic_id",
        ),
        CheckConstraint(
            "role IN ('admin', 'specialist')",
            name="ck_membership_role",
        ),
        Index("ix_memberships_user", "user_id"),
        Index(
            "ix_memberships_clinic_role",
            "clinic_id",
            "role",
            "is_active",
        ),
    )


class SpecialistProfile(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "specialist_profiles"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    membership_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    full_name_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    specialty: Mapped[str] = mapped_column(String(150), nullable=False)
    license_number_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)
    work_phone_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)

    membership: Mapped["ClinicMembership"] = relationship(
        primaryjoin=lambda: and_(
            foreign(SpecialistProfile.membership_id) == ClinicMembership.id,
            SpecialistProfile.clinic_id == ClinicMembership.clinic_id,
        ),
    )

    __table_args__ = (
        UniqueConstraint(
            "membership_id",
            name="uq_specialist_profile_membership",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_specialist_profiles_clinic_id",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "membership_id"],
            ["clinic_memberships.clinic_id", "clinic_memberships.id"],
            ondelete="RESTRICT",
            name="fk_specialist_profile_membership_tenant",
        ),
    )


class Client(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "clients"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    first_name_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    last_name_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    middle_name_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)
    birth_date_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    phone_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)

    # Deterministic keyed token (HMAC), never a plain hash of birth date.
    birthday_token: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    examinations: Mapped[list["Examination"]] = relationship(
        back_populates="client",
        primaryjoin=lambda: and_(
            Client.id == foreign(Examination.client_id),
            Client.clinic_id == Examination.clinic_id,
        ),
    )

    appointments: Mapped[list["Appointment"]] = relationship(
        back_populates="client",
        primaryjoin=lambda: and_(
            Client.id == foreign(Appointment.client_id),
            Client.clinic_id == Appointment.clinic_id,
        ),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "created_by"],
            ["clinic_memberships.clinic_id", "clinic_memberships.id"],
            ondelete="RESTRICT",
            name="fk_clients_creator_tenant",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_clients_clinic_id",
        ),
        Index("ix_clients_clinic_active", "clinic_id", "is_active"),
        Index("ix_clients_clinic_created", "clinic_id", "created_at"),
        Index("ix_clients_clinic_birthday", "clinic_id", "birthday_token"),
    )


class ClientSpecialist(Base, UUIDPrimaryKey):
    __tablename__ = "client_specialists"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    specialist_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    assigned_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    specialist: Mapped["SpecialistProfile"] = relationship(
        primaryjoin=lambda: and_(
            foreign(ClientSpecialist.specialist_id) == SpecialistProfile.id,
            ClientSpecialist.clinic_id == SpecialistProfile.clinic_id,
        ),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "client_id"],
            ["clients.clinic_id", "clients.id"],
            ondelete="RESTRICT",
            name="fk_client_specialist_client_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "specialist_id"],
            ["specialist_profiles.clinic_id", "specialist_profiles.id"],
            ondelete="RESTRICT",
            name="fk_client_specialist_profile_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "assigned_by"],
            ["clinic_memberships.clinic_id", "clinic_memberships.id"],
            ondelete="RESTRICT",
            name="fk_client_specialist_assigner_tenant",
        ),
        Index(
            "uq_client_specialist_active",
            "clinic_id",
            "client_id",
            "specialist_id",
            unique=True,
            postgresql_where=text("is_active IS TRUE"),
        ),
        Index(
            "ix_client_specialists_owner",
            "clinic_id",
            "specialist_id",
            "is_active",
        ),
        Index(
            "ix_client_specialists_client",
            "clinic_id",
            "client_id",
        ),
    )


class Appointment(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "appointments"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    specialist_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    start_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    end_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="scheduled",
        server_default=text("'scheduled'"),
    )
    appointment_type: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="primary",
        server_default=text("'primary'"),
    )

    notes_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)
    created_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    client: Mapped["Client"] = relationship(
        back_populates="appointments",
        primaryjoin=lambda: and_(
            foreign(Appointment.client_id) == Client.id,
            Appointment.clinic_id == Client.clinic_id,
        ),
    )

    specialist: Mapped["SpecialistProfile"] = relationship(
        primaryjoin=lambda: and_(
            foreign(Appointment.specialist_id) == SpecialistProfile.id,
            Appointment.clinic_id == SpecialistProfile.clinic_id,
        ),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "client_id"],
            ["clients.clinic_id", "clients.id"],
            ondelete="RESTRICT",
            name="fk_appointments_client_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "specialist_id"],
            ["specialist_profiles.clinic_id", "specialist_profiles.id"],
            ondelete="RESTRICT",
            name="fk_appointments_specialist_profile_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "created_by"],
            ["clinic_memberships.clinic_id", "clinic_memberships.id"],
            ondelete="RESTRICT",
            name="fk_appointments_creator_tenant",
        ),
        CheckConstraint(
            "end_at > start_at",
            name="ck_appointments_positive_duration",
        ),
        CheckConstraint(
            "status IN ('scheduled','completed','cancelled','no_show')",
            name="ck_appointments_status",
        ),
        CheckConstraint(
            "appointment_type IN ('primary','repeat')",
            name="ck_appointments_type",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_appointments_clinic_id",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            "client_id",
            "specialist_id",
            name="uq_appointments_identity_context",
        ),
        # PostgreSQL exclusion constraint prevents overlapping scheduled
        # appointments for the same specialist in the same clinic.
        ExcludeConstraint(
            ("clinic_id", "="),
            ("specialist_id", "="),
            (
                text("tstzrange(start_at, end_at, '[)')"),
                "&&",
            ),
            where=text("status = 'scheduled'"),
            using="gist",
            name="ex_appointments_no_overlap",
        ),
        Index(
            "ix_appointments_specialist_time",
            "clinic_id",
            "specialist_id",
            "start_at",
        ),
        Index(
            "ix_appointments_client_time",
            "clinic_id",
            "client_id",
            "start_at",
        ),
        Index(
            "ix_appointments_status_time",
            "clinic_id",
            "status",
            "start_at",
        ),
    )


class Examination(Base, UUIDPrimaryKey, TimestampMixin):
    __tablename__ = "examinations"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    specialist_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True)
    )

    examination_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )

    complaints_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)
    objective_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)
    diagnosis_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)
    recommendations_enc: Mapped[Optional[bytes]] = mapped_column(LargeBinary)

    next_visit_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )

    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="draft",
        server_default=text("'draft'"),
    )
    signed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )

    client: Mapped["Client"] = relationship(
        back_populates="examinations",
        primaryjoin=lambda: and_(
            foreign(Examination.client_id) == Client.id,
            Examination.clinic_id == Client.clinic_id,
        ),
    )

    specialist: Mapped["SpecialistProfile"] = relationship(
        primaryjoin=lambda: and_(
            foreign(Examination.specialist_id) == SpecialistProfile.id,
            Examination.clinic_id == SpecialistProfile.clinic_id,
        ),
    )

    appointment: Mapped[Optional["Appointment"]] = relationship(
        viewonly=True,
        primaryjoin=lambda: and_(
            Examination.clinic_id == Appointment.clinic_id,
            Examination.appointment_id == Appointment.id,
            Examination.client_id == Appointment.client_id,
            Examination.specialist_id == Appointment.specialist_id,
        ),
    )

    versions: Mapped[list["ExaminationVersion"]] = relationship(
        back_populates="examination",
        order_by="ExaminationVersion.version",
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "client_id"],
            ["clients.clinic_id", "clients.id"],
            ondelete="RESTRICT",
            name="fk_examinations_client_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "specialist_id"],
            ["specialist_profiles.clinic_id", "specialist_profiles.id"],
            ondelete="RESTRICT",
            name="fk_examinations_specialist_profile_tenant",
        ),
        ForeignKeyConstraint(
            [
                "clinic_id",
                "appointment_id",
                "client_id",
                "specialist_id",
            ],
            [
                "appointments.clinic_id",
                "appointments.id",
                "appointments.client_id",
                "appointments.specialist_id",
            ],
            ondelete="RESTRICT",
            name="fk_examinations_appointment_context",
        ),
        CheckConstraint(
            "status IN ('draft','completed','signed')",
            name="ck_examinations_status",
        ),
        CheckConstraint(
            "(status = 'signed' AND signed_at IS NOT NULL) OR "
            "(status <> 'signed' AND signed_at IS NULL)",
            name="ck_examinations_signed_timestamp",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_examinations_clinic_id",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            "client_id",
            "specialist_id",
            name="uq_examinations_identity_context",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            "specialist_id",
            name="uq_examinations_specialist_context",
        ),
        Index(
            "ix_examinations_client_date",
            "clinic_id",
            "client_id",
            examination_date.desc(),
        ),
        Index(
            "ix_examinations_specialist_date",
            "clinic_id",
            "specialist_id",
            examination_date.desc(),
        ),
        Index(
            "ix_examinations_followup",
            "clinic_id",
            "next_visit_at",
        ),
    )


class ExaminationVersion(Base, UUIDPrimaryKey):
    __tablename__ = "examination_versions"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    examination_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    data_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    changed_by: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    change_reason: Mapped[Optional[str]] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    examination: Mapped["Examination"] = relationship(
        back_populates="versions",
        primaryjoin=lambda: and_(
            foreign(ExaminationVersion.examination_id) == Examination.id,
            ExaminationVersion.clinic_id == Examination.clinic_id,
        ),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "examination_id"],
            ["examinations.clinic_id", "examinations.id"],
            ondelete="RESTRICT",
            name="fk_exam_versions_exam_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "changed_by"],
            ["clinic_memberships.clinic_id", "clinic_memberships.id"],
            ondelete="RESTRICT",
            name="fk_exam_versions_actor_tenant",
        ),
        CheckConstraint(
            "version > 0",
            name="ck_examination_version_positive",
        ),
        UniqueConstraint(
            "clinic_id",
            "examination_id",
            "version",
            name="uq_examination_version",
        ),
        Index(
            "ix_exam_versions_clinic_exam",
            "clinic_id",
            "examination_id",
        ),
    )


class Reminder(Base, UUIDPrimaryKey):
    __tablename__ = "reminders"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    client_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    specialist_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    appointment_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True)
    )
    examination_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True)
    )

    reminder_type: Mapped[str] = mapped_column(String(30), nullable=False)
    remind_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "client_id"],
            ["clients.clinic_id", "clients.id"],
            ondelete="RESTRICT",
            name="fk_reminders_client_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "specialist_id"],
            ["specialist_profiles.clinic_id", "specialist_profiles.id"],
            ondelete="RESTRICT",
            name="fk_reminders_specialist_profile_tenant",
        ),
        ForeignKeyConstraint(
            [
                "clinic_id",
                "appointment_id",
                "client_id",
                "specialist_id",
            ],
            [
                "appointments.clinic_id",
                "appointments.id",
                "appointments.client_id",
                "appointments.specialist_id",
            ],
            ondelete="RESTRICT",
            name="fk_reminders_appointment_context",
        ),
        ForeignKeyConstraint(
            [
                "clinic_id",
                "examination_id",
                "client_id",
                "specialist_id",
            ],
            [
                "examinations.clinic_id",
                "examinations.id",
                "examinations.client_id",
                "examinations.specialist_id",
            ],
            ondelete="RESTRICT",
            name="fk_reminders_examination_context",
        ),
        CheckConstraint(
            "reminder_type IN ('appointment_24h','birthday','follow_up','custom')",
            name="ck_reminders_type",
        ),
        CheckConstraint(
            "status IN ('pending','processing','sent','failed','cancelled')",
            name="ck_reminders_status",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_reminders_clinic_id",
        ),
        Index("ix_reminders_due", "status", "remind_at"),
        Index(
            "ix_reminders_clinic_specialist_due",
            "clinic_id",
            "specialist_id",
            "remind_at",
        ),
    )


class TelegramConnection(Base, UUIDPrimaryKey):
    __tablename__ = "telegram_connections"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    membership_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    telegram_user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    chat_id_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    verification_token_hash: Mapped[Optional[str]] = mapped_column(String(255))

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "membership_id"],
            ["clinic_memberships.clinic_id", "clinic_memberships.id"],
            ondelete="RESTRICT",
            name="fk_telegram_membership_tenant",
        ),
        UniqueConstraint(
            "membership_id",
            name="uq_telegram_membership",
        ),
        UniqueConstraint(
            "clinic_id",
            "telegram_user_id",
            name="uq_telegram_clinic_user",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_telegram_connections_clinic_id",
        ),
    )


class NotificationOutbox(Base, UUIDPrimaryKey):
    __tablename__ = "notification_outbox"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )
    reminder_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    # Keep only delivery metadata/opaque IDs here; never put PHI in this JSON.
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)

    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="pending",
        server_default=text("'pending'"),
    )
    attempts: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    available_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "reminder_id"],
            ["reminders.clinic_id", "reminders.id"],
            ondelete="RESTRICT",
            name="fk_outbox_reminder_tenant",
        ),
        CheckConstraint(
            "status IN ('pending','processing','sent','failed')",
            name="ck_outbox_status",
        ),
        CheckConstraint(
            "attempts >= 0",
            name="ck_outbox_attempts",
        ),
        Index("ix_outbox_ready", "status", "available_at"),
    )


class NotificationLog(Base, UUIDPrimaryKey):
    __tablename__ = "notification_logs"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    reminder_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    telegram_connection_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True)
    )
    telegram_message_id: Mapped[Optional[int]] = mapped_column(BigInteger)

    status: Mapped[str] = mapped_column(String(30), nullable=False)

    # Store sanitized technical errors only; never include message body or PHI.
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    sent_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "reminder_id"],
            ["reminders.clinic_id", "reminders.id"],
            ondelete="RESTRICT",
            name="fk_notification_logs_reminder_tenant",
        ),
        ForeignKeyConstraint(
            ["clinic_id", "telegram_connection_id"],
            ["telegram_connections.clinic_id", "telegram_connections.id"],
            ondelete="RESTRICT",
            name="fk_notification_logs_telegram_tenant",
        ),
        CheckConstraint(
            "status IN ('sent','failed')",
            name="ck_notification_logs_status",
        ),
        Index(
            "ix_notification_logs_reminder",
            "clinic_id",
            "reminder_id",
        ),
    )


class SpeechSession(Base, UUIDPrimaryKey):
    __tablename__ = "speech_sessions"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    examination_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    specialist_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )

    field_name: Mapped[str] = mapped_column(String(50), nullable=False)

    model_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        default="vosk",
        server_default=text("'vosk'"),
    )
    language: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="ru-RU",
        server_default=text("'ru-RU'"),
    )
    status: Mapped[str] = mapped_column(
        String(30),
        nullable=False,
        default="processing",
        server_default=text("'processing'"),
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    finished_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )

    transcripts: Mapped[list["SpeechTranscript"]] = relationship(
        back_populates="session"
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "examination_id", "specialist_id"],
            [
                "examinations.clinic_id",
                "examinations.id",
                "examinations.specialist_id",
            ],
            ondelete="RESTRICT",
            name="fk_speech_exam_specialist_context",
        ),
        CheckConstraint(
            "status IN ('processing','completed','failed','cancelled')",
            name="ck_speech_sessions_status",
        ),
        UniqueConstraint(
            "clinic_id",
            "id",
            name="uq_speech_sessions_clinic_id",
        ),
        Index(
            "ix_speech_sessions_exam",
            "clinic_id",
            "examination_id",
        ),
    )


class SpeechTranscript(Base, UUIDPrimaryKey):
    __tablename__ = "speech_transcripts"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    session_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        nullable=False,
    )
    transcript_enc: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)

    is_final: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    session: Mapped["SpeechSession"] = relationship(
        back_populates="transcripts",
        primaryjoin=lambda: and_(
            foreign(SpeechTranscript.session_id) == SpeechSession.id,
            SpeechTranscript.clinic_id == SpeechSession.clinic_id,
        ),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "session_id"],
            ["speech_sessions.clinic_id", "speech_sessions.id"],
            ondelete="RESTRICT",
            name="fk_speech_transcripts_session_tenant",
        ),
        Index(
            "ix_speech_transcripts_session",
            "clinic_id",
            "session_id",
            "created_at",
        ),
    )


class AuthSession(Base, UUIDPrimaryKey):
    __tablename__ = "auth_sessions"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    refresh_token_hash: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        unique=True,
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    revoked_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True)
    )
    ip_address: Mapped[Optional[str]] = mapped_column(INET)
    user_agent: Mapped[Optional[str]] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index(
            "ix_auth_sessions_user_expiry",
            "user_id",
            "expires_at",
        ),
    )


class AuditLog(Base, UUIDPrimaryKey):
    __tablename__ = "audit_logs"

    clinic_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("clinics.id", ondelete="RESTRICT"),
        nullable=False,
    )

    # User actions carry a membership from this clinic.
    # System events may use actor_type="system" and NULL membership_id.
    actor_type: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="user",
        server_default=text("'user'"),
    )
    membership_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True)
    )
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        Uuid(as_uuid=True)
    )
    ip_address: Mapped[Optional[str]] = mapped_column(INET)
    user_agent: Mapped[Optional[str]] = mapped_column(Text)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["clinic_id", "membership_id"],
            ["clinic_memberships.clinic_id", "clinic_memberships.id"],
            ondelete="RESTRICT",
            name="fk_audit_actor_membership_tenant",
        ),
        CheckConstraint(
            "(actor_type = 'user' AND membership_id IS NOT NULL) OR "
            "(actor_type = 'system' AND membership_id IS NULL)",
            name="ck_audit_actor_context",
        ),
        CheckConstraint(
            "actor_type IN ('user','system')",
            name="ck_audit_actor_type",
        ),
        Index(
            "ix_audit_clinic_created",
            "clinic_id",
            "created_at",
        ),
        Index(
            "ix_audit_clinic_entity",
            "clinic_id",
            "entity_type",
            "entity_id",
        ),
        Index(
            "ix_audit_membership_created",
            "clinic_id",
            "membership_id",
            "created_at",
        ),
    )
