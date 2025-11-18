from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Enum as SQLEnum
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base
import enum


class EntryTypeEnum(str, enum.Enum):
    """Type of entry."""
    STRESS = "Stress"
    HEDIC = "Hedic"


class EntryFormDB(Base):
    """Table for storing user entry form data."""
    __tablename__ = "entry_forms"

    id = Column(String(8), primary_key=True, index=True)
    name = Column(String(255), nullable=False)
    phone = Column(String(15), nullable=False)
    email = Column(String(255), nullable=False, index=True)
    type = Column(SQLEnum(EntryTypeEnum), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationship with query responses
    query_responses = relationship(
        "QueryResponseDB",
        back_populates="entry_form",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<EntryForm(id='{self.id}', email='{self.email}')>"


class QueryResponseDB(Base):
    """Main table for storing query responses."""
    __tablename__ = "query_responses"

    id = Column(String(8), primary_key=True, index=True)
    entry_id = Column(
        String(8),
        ForeignKey('entry_forms.id', ondelete='CASCADE'),
        nullable=False,
        index=True
    )
    query = Column(Text, nullable=False)
    answer = Column(Text, nullable=False)
    relevant_questions = Column(JSONB, nullable=False)  # Store as JSONB array
    youtube_videos = Column(JSONB, nullable=False)  # Store as JSONB array
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationship back to entry form
    entry_form = relationship("EntryFormDB", back_populates="query_responses")

    def __repr__(self):
        return f"<QueryResponse(id='{self.id}', entry_id='{self.entry_id}')>"