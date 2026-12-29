from uuid import UUID

from sqlalchemy import FetchedValue, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, server_default=FetchedValue())
    email: Mapped[str] = mapped_column(Text, unique=True, nullable=False)
    fullname: Mapped[str] = mapped_column(Text, nullable=False)
    # Kept only because it is a non-null column in the supplied existing schema.
    # Supabase Auth is the sole authority for password credentials.
    password_hash: Mapped[str] = mapped_column(Text, nullable=False, deferred=True)
    department: Mapped[str | None] = mapped_column(Text)
    bio: Mapped[str | None] = mapped_column(Text)
