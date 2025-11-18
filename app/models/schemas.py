from pydantic import BaseModel, Field, EmailStr
from typing import List
from enum import Enum


class EntryTypeEnum(str, Enum):
    """Type of entry."""
    STRESS = "Stress"
    HEDIC = "Hedic"


class VideoLink(BaseModel):
    """YouTube video information."""
    title: str
    url: str
    thumbnail: str
    channel: str


class EntryForm(BaseModel):
    """Input model for user entry form."""
    name: str = Field(..., description="User's name", min_length=1, max_length=255)
    phone: str = Field(..., description="User's phone number", min_length=7, max_length=15)
    email: EmailStr = Field(..., description="User's email address")
    type: EntryTypeEnum = Field(..., description="Type of entry")


class EntryFormResponse(BaseModel):
    """Response model for entry form."""
    id: str = Field(..., description="Unique identifier for the entry (8 characters)")
    name: str
    phone: str
    email: str
    type: EntryTypeEnum
    created_at: str

    class Config:
        from_attributes = True


class QueryRequest(BaseModel):
    """Request model for query endpoint."""
    query: str = Field(..., description="User's query text", min_length=1)
    entry_id: str = Field(..., description="Entry form ID (8 characters)", min_length=8, max_length=8)


class QueryResponse(BaseModel):
    """Response model for query endpoint."""
    id: str = Field(..., description="Unique identifier for the response (8 characters)")
    entry_id: str = Field(..., description="Entry form ID (8 characters)")
    answer: str = Field(..., description="AI-generated answer")
    relevant_questions: List[str] = Field(..., description="List of relevant follow-up questions")
    youtube_videos: List[VideoLink] = Field(..., description="List of relevant YouTube videos")

    class Config:
        from_attributes = True