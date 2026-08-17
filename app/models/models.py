from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import String, Boolean, DateTime, ForeignKey, Text, Integer, Float
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.database import Base

def utc_now() -> datetime:
    """Helper to return current UTC datetime."""
    return datetime.now(timezone.utc)

class Officer(Base):
    """
    Marketing Officer table.
    Stores officers available for lead routing.
    """
    __tablename__ = "officers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=utc_now,
        nullable=False
    )

    # Relationships
    leads: Mapped[list["Lead"]] = relationship("Lead", back_populates="assigned_officer")


class Lead(Base):
    """
    Lead table.
    Tracks leads, lead source/type, and assigned Marketing Officer.
    """
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    phone_number: Mapped[str] = mapped_column(String(50), nullable=False, unique=True, index=True)
    assigned_officer_id: Mapped[int] = mapped_column(Integer, ForeignKey("officers.id"), nullable=False)
    lead_type: Mapped[str] = mapped_column(String(50), default="inbound", nullable=False) # e.g. inbound, client, agent
    last_contacted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    response_time_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=utc_now,
        nullable=False
    )

    # Relationships
    assigned_officer: Mapped["Officer"] = relationship("Officer", back_populates="leads")
    messages: Mapped[list["Message"]] = relationship("Message", back_populates="lead")


class Message(Base):
    """
    Message table.
    Stores original and AI-rewritten WhatsApp messages for a lead.
    """
    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(Integer, ForeignKey("leads.id"), nullable=False)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    rewritten_text: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), 
        default=utc_now,
        nullable=False
    )

    # Relationships
    lead: Mapped["Lead"] = relationship("Lead", back_populates="messages")
