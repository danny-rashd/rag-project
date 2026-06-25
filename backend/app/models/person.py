from __future__ import annotations

from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.sql import func

from app.database import Base

if TYPE_CHECKING:
    from app.models.face_ref import FaceRef
    from app.models.voice_print_ref import VoicePrintRef


class Person(Base):
    __tablename__ = "persons"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(255))
    signature_path: Mapped[str | None] = mapped_column(String(512))
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    place_of_birth: Mapped[str | None] = mapped_column(String(255))
    age: Mapped[int | None] = mapped_column(Integer)
    gender: Mapped[str | None] = mapped_column(String(32))
    race: Mapped[str | None] = mapped_column(String(64))
    nationality: Mapped[str | None] = mapped_column(String(64))
    home_address: Mapped[str | None] = mapped_column(String(512))
    phone_number: Mapped[str | None] = mapped_column(String(32))
    email_address: Mapped[str | None] = mapped_column(String(255))
    passport_number: Mapped[str | None] = mapped_column(String(64))
    drivers_license_number: Mapped[str | None] = mapped_column(String(64))
    national_id_number: Mapped[str | None] = mapped_column(String(64))
    affiliation: Mapped[str | None] = mapped_column(String(255))
    last_seen_file_id: Mapped[int | None] = mapped_column(ForeignKey("uploaded_files.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    face_refs: Mapped[list["FaceRef"]] = relationship(back_populates="person")
    voice_print_refs: Mapped[list["VoicePrintRef"]] = relationship(back_populates="person")
