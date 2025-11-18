from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
import uuid
import base64
from typing import Optional, List

from starlette import status
from app.models.db_schemas import QueryResponseDB, EntryFormDB
from app.models.schemas import QueryResponse, VideoLink, EntryForm, EntryFormResponse
from app.logger import get_logger

log = get_logger(__name__)

def generate_short_uuid() -> str:
    """Generate an 8-character UUID using base64 encoding."""
    uid_bytes = uuid.uuid4().bytes[:6]  # Use first 6 bytes
    encoded = base64.urlsafe_b64encode(uid_bytes).decode('utf-8')
    return encoded.rstrip('=')[:8]

# ==================== ENTRY FORM OPERATIONS ====================

async def create_entry_form(db: Session, form_data: EntryForm) -> Optional[EntryFormResponse]:
    """Create a new entry form record or update existing one if email exists."""
    try:
        # Check if email already exists
        existing_entry = db.query(EntryFormDB).filter(EntryFormDB.email == form_data.email).first()

        if existing_entry:
            # Update existing entry (keep id and email, update name and type)
            log.info(f"📧 Email {form_data.email} already exists. Updating entry with ID: {existing_entry.id}")

            existing_entry.name = form_data.name
            existing_entry.type = form_data.type
            # created_at remains unchanged automatically

            db.commit()
            db.refresh(existing_entry)

            log.info(f"✅ Successfully updated entry form with ID: {existing_entry.id}")

            return EntryFormResponse(
                id=existing_entry.id,
                name=existing_entry.name,
                phone=existing_entry.phone,
                email=existing_entry.email,
                type=existing_entry.type,
                created_at=existing_entry.created_at.isoformat()
            )

        # If email doesn't exist, create new entry
        # Generate unique ID
        entry_id = generate_short_uuid()

        # Check if ID already exists (collision check)
        existing_id = db.query(EntryFormDB).filter(EntryFormDB.id == entry_id).first()
        if existing_id:
            log.warning(f"⚠️ Entry form with ID {entry_id} already exists. Regenerating...")
            entry_id = generate_short_uuid()

        # Create entry form record
        db_entry = EntryFormDB(
            id=entry_id,
            name=form_data.name,
            phone=form_data.phone,
            email=form_data.email,
            type=form_data.type
        )

        db.add(db_entry)
        db.commit()
        db.refresh(db_entry)

        log.info(f"✅ Successfully created entry form with ID: {entry_id}")

        return EntryFormResponse(
            id=db_entry.id,
            name=db_entry.name,
            phone=db_entry.phone,
            email=db_entry.email,
            type=db_entry.type,
            created_at=db_entry.created_at.isoformat()
        )

    except SQLAlchemyError as e:
        db.rollback()
        log.error(f"❌ Database error while creating/updating entry form: {e}")
        return None
    except Exception as e:
        db.rollback()
        log.error(f"❌ Unexpected error while creating/updating entry form: {e}")
        return None


def get_entry_form(db: Session, entry_id: str) -> Optional[EntryFormDB]:
    """Retrieve an entry form by ID."""
    try:
        entry = db.query(EntryFormDB).filter(EntryFormDB.id == entry_id).first()
        if not entry:
            log.warning(f"⚠️ No entry form found with ID: {entry_id}")
        return entry

    except Exception as e:
        log.error(f"❌ Error retrieving entry form: {e}")
        return None


def verify_entry_exists(db: Session, entry_id: str) -> bool:
    """Verify if an entry form exists."""
    try:
        exists = db.query(EntryFormDB).filter(EntryFormDB.id == entry_id).first() is not None
        return exists
    except Exception as e:
        log.error(f"❌ Error verifying entry form: {e}")
        return False


def delete_entry_form(db: Session, entry_id: str) -> bool:
    """Delete an entry form and all associated query responses."""
    try:
        # First, check if entry exists
        db_entry = db.query(EntryFormDB).filter(EntryFormDB.id == entry_id).first()

        if not db_entry:
            log.warning(f"⚠️ No entry form found with ID: {entry_id}")
            return False

        # Delete all associated query responses first (due to foreign key constraint)
        associated_responses = db.query(QueryResponseDB).filter(
            QueryResponseDB.entry_id == entry_id
        ).all()

        if associated_responses:
            log.info(f"🗑️ Deleting {len(associated_responses)} associated query responses...")
            for response in associated_responses:
                db.delete(response)

        # Now delete the entry form
        db.delete(db_entry)
        db.commit()

        log.info(f"✅ Successfully deleted entry form with ID: {entry_id}")
        return True

    except SQLAlchemyError as e:
        db.rollback()
        log.error(f"❌ Database error while deleting entry form: {e}")
        return False
    except Exception as e:
        db.rollback()
        log.error(f"❌ Unexpected error while deleting entry form: {e}")
        return False

# ==================== QUERY RESPONSE OPERATIONS ====================

async def save_query_response(
        db: Session,
        response: QueryResponse,
        query: str,
        entry_id: str
) -> bool:
    """Save a QueryResponse to the database with JSONB format."""
    try:
        # Check if ID already exists (collision check)
        existing = db.query(QueryResponseDB).filter(QueryResponseDB.id == response.id).first()
        if existing:
            log.warning(f"⚠️ Response with ID {response.id} already exists. Skipping insert.")
            return False

        # Verify entry form exists
        if not verify_entry_exists(db, entry_id):
            log.error(f"❌ Entry form with ID {entry_id} does not exist")
            return False

        # Convert YouTube videos to JSONB format
        youtube_videos_json = [
            {
                "title": video.title,
                "url": video.url,
                "thumbnail": video.thumbnail,
                "channel": video.channel
            }
            for video in response.youtube_videos
        ]

        # Create main response record
        db_response = QueryResponseDB(
            id=response.id,
            entry_id=entry_id,
            query=query,
            answer=response.answer,
            relevant_questions=response.relevant_questions,  # Store as JSONB array
            youtube_videos=youtube_videos_json  # Store as JSONB array
        )

        # Save to database
        db.add(db_response)
        db.commit()
        db.refresh(db_response)

        log.info(f"✅ Successfully saved query response with ID: {response.id}")
        return True

    except SQLAlchemyError as e:
        db.rollback()
        log.error(f"❌ Database error while saving query response: {e}")
        return False
    except Exception as e:
        db.rollback()
        log.error(f"❌ Unexpected error while saving query response: {e}")
        return False


def get_query_response(db: Session, response_id: str) -> Optional[QueryResponse]:
    """Retrieve a QueryResponse from the database by ID."""
    try:
        db_response = db.query(QueryResponseDB).filter(QueryResponseDB.id == response_id).first()

        if not db_response:
            log.warning(f"⚠️ No response found with ID: {response_id}")
            return None

        # Convert from JSONB to Pydantic model
        return QueryResponse(
            id=db_response.id,
            entry_id=db_response.entry_id,
            answer=db_response.answer,
            relevant_questions=db_response.relevant_questions,  # Already a list from JSONB
            youtube_videos=[
                VideoLink(**video)
                for video in db_response.youtube_videos  # Already a list from JSONB
            ]
        )

    except Exception as e:
        log.error(f"❌ Error retrieving query response: {e}")
        return None


def get_all_responses(db: Session) -> List[QueryResponse]:
    """Retrieve all QueryResponses from the database with pagination."""
    try:
        db_responses = db.query(QueryResponseDB).all()

        return [
            QueryResponse(
                id=r.id,
                entry_id=r.entry_id,
                answer=r.answer,
                relevant_questions=r.relevant_questions,
                youtube_videos=[
                    VideoLink(**video)
                    for video in r.youtube_videos
                ]
            )
            for r in db_responses
        ]

    except Exception as e:
        log.error(f"❌ Error retrieving all responses: {e}")
        return []


def delete_query_response(db: Session, response_id: str) -> bool:
    """Delete a QueryResponse from the database."""
    try:
        db_response = db.query(QueryResponseDB).filter(
            QueryResponseDB.id == response_id
        ).first()

        if not db_response:
            log.warning(f"⚠️ No response found with ID: {response_id}")
            return False

        db.delete(db_response)
        db.commit()
        log.info(f"✅ Successfully deleted query response with ID: {response_id}")
        return True

    except Exception as e:
        db.rollback()
        log.error(f"❌ Error deleting query response: {e}")
        return False


def get_responses_by_entry(db: Session, entry_id: str) -> List[QueryResponse]:
    """Get all query responses for a specific entry form."""
    try:
        db_responses = db.query(QueryResponseDB).filter(
            QueryResponseDB.entry_id == entry_id
        ).all()

        return [
            QueryResponse(
                id=r.id,
                entry_id=r.entry_id,
                answer=r.answer,
                relevant_questions=r.relevant_questions,
                youtube_videos=[
                    VideoLink(**video)
                    for video in r.youtube_videos
                ]
            )
            for r in db_responses
        ]

    except Exception as e:
        log.error(f"❌ Error retrieving responses for entry: {e}")
        return []