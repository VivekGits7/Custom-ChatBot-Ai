from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.models.db_schemas import EntryFormDB
from app.models.schemas import (
    QueryResponse,
    QueryRequest,
    EntryForm,
    EntryFormResponse,
    EntryTypeEnum
)

from app.services.openai_service import OpenAI_Service

from app.services.database_service import (
    save_query_response,
    delete_query_response,
    get_query_response,
    get_all_responses,
    create_entry_form,
    get_entry_form,
    verify_entry_exists,
    get_responses_by_entry,
    generate_short_uuid,
    delete_entry_form
)
from app.logger import get_logger
from app.database import get_db

import uuid
import base64


def generate_short_uuid() -> str:
    """Generate an 8-character UUID using base64 encoding."""
    # Generate UUID bytes and encode to base64
    uid_bytes = uuid.uuid4().bytes[:6]  # Use first 6 bytes
    encoded = base64.urlsafe_b64encode(uid_bytes).decode('utf-8')
    return encoded.rstrip('=')[:8]  # Remove padding and limit to 8 chars


router = APIRouter()
log = get_logger(__name__)


@router.post(
    "/chat-entry-form",
    response_model=EntryFormResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create entry form",
    description="Create a new entry form to enable query submission"
)
async def chat_entry_form(form_data: EntryForm, db: Session = Depends(get_db)):
    """Create a new entry form record."""
    log.info(f"📝 Creating entry form for email: {form_data.email}")

    try:
        entry_response = await create_entry_form(db, form_data)

        if not entry_response:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create entry form"
            )

        log.info(f"✅ Entry form created successfully with ID: {entry_response.id}")
        return entry_response

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Error creating entry form: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error creating entry form: {str(e)}"
        )


@router.get(
    "/entry-form/{entry_id}",
    status_code=status.HTTP_200_OK,
    summary="Get entry form",
    description="Retrieve entry form details by ID"
)
async def get_entry_form_endpoint(entry_id: str, db: Session = Depends(get_db)):
    """Get entry form by ID."""
    try:
        entry = get_entry_form(db, entry_id)

        if not entry:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Entry form with ID {entry_id} not found"
            )

        return {
            "id": entry.id,
            "name": entry.name,
            "email": entry.email,
            "type": entry.type,
            "created_at": entry.created_at.isoformat()
        }

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Error retrieving entry form: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error retrieving entry form: {str(e)}"
        )


@router.delete(
    "/entry-form/{entry_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete entry form",
    description="Delete an entry form and all associated query responses"
)
async def delete_entry_form_endpoint(entry_id: str, db: Session = Depends(get_db)):
    """Delete an entry form by ID."""
    try:
        log.info(f"🗑️ Attempting to delete entry form: {entry_id}")

        success = delete_entry_form(db, entry_id)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Entry form with ID {entry_id} not found"
            )

        log.info(f"✅ Successfully deleted entry form: {entry_id}")
        return {
            "detail": f"Successfully deleted entry form with ID: {entry_id}",
            "message": "All associated query responses have also been deleted"
        }

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Failed to delete entry form: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete entry form: {str(e)}"
        )

@router.post(
    "/query",
    response_model=QueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Process user query",
    description="Process a user query and return answer, relevant questions, and YouTube videos. Requires valid entry_id."
)
async def process_query(query_data: QueryRequest, db: Session = Depends(get_db)):
    """Process user query with entry form validation."""
    log.info(f"\n\n💬 Received query: {query_data.query}")
    log.info(f"📋 Entry ID: {query_data.entry_id}\n")

    # Validate entry form exists
    if not verify_entry_exists(db, query_data.entry_id):
        log.error(f"❌ Entry form with ID {query_data.entry_id} not found")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entry form with ID {query_data.entry_id} not found. Please submit the entry form first."
        )
    # Query the entry form to determine the type
    entry_form = (
        db.query(EntryFormDB)
        .filter(EntryFormDB.id == query_data.entry_id)
        .first()
    )

    if not entry_form:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entry form with id {query_data.entry_id} not found"
        )

    # Select the appropriate prompt based on entry type
    if entry_form.type == EntryTypeEnum.HEDIC:
        PROMPT_INSTRUCTION = (
            f"You are an advanced AI assistant designed to help users by providing accurate answers, relevant questions, and YouTube video links based on their queries. this is query: {query_data.query} give me list of 3 - 5 relevant questions and also 3-5 youtube video links with title, url, thumbnail, channel related to the query in structured format and dont change the id field"
        )
    elif entry_form.type == EntryTypeEnum.STRESS:
        PROMPT_INSTRUCTION = (
            f"You are an advanced AI assistant designed to help users by providing accurate answers, relevant questions, and YouTube video links based on their queries. this is query: {query_data.query} give me list of 3 - 5 relevant questions and also 3-5 youtube video links with title, url, thumbnail, channel related to the query in structured format and dont change the id field"
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid entry type: {entry_form.type}. Expected 'HEDIC' or 'STRESS'"
        )

    try:
        log.info("🤖 Sending query to OpenAI service...")
        ai_response = await OpenAI_Service(PROMPT_INSTRUCTION)

        if isinstance(ai_response, QueryResponse):
            response = ai_response
        else:
            response = QueryResponse(**ai_response)

        response.id = generate_short_uuid()
        response.entry_id = query_data.entry_id

        log.info(f"✅ Generated response ID: {response.id}")

        # Save to database
        try:
            save_success = await save_query_response(db, response, query_data.query, query_data.entry_id)

            if save_success:
                log.info("✅ Data insertion completed successfully.")
            else:
                log.warning("⚠️ Data insertion skipped or failed.")

        except Exception as e:
            log.error(f"❌ Database insertion failed: {e}")
            log.warning("⚠️ Continuing without database save.")

        await Console_log_Print(response, query_data.query)

        return response

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Error processing query: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error processing query: {str(e)}"
        )

async def Console_log_Print(Response: QueryResponse, query: str):
    # use to print in console
    print(f"❓ Question : {query} \n")
    print(f"✅ Answer: {Response.answer} \n")
    print("🔍 Relevant Questions:")
    for i in Response.relevant_questions:
        print(i)
    print("\n🎥 YouTube Videos:")
    for video in Response.youtube_videos:
        print(f"{video.title} - {video.url}")
    print()


@router.delete(
    "/delete/{response_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete query response",
    description="Delete a query response and all associated YouTube videos"
)
async def delete_response(response_id: str, db: Session = Depends(get_db)):
    """Delete a specific query response by ID."""
    try:
        log.info("🗑️ Attempting to delete response...")
        success = delete_query_response(db, response_id)
        if success:
            log.info(f"🗑️ Successfully deleted response with ID: {response_id}")
            return {"detail": f"Successfully deleted response with ID: {response_id}"}
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Response with ID {response_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Failed to delete response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete response: {e}"
        )


@router.get(
    "/response/{response_id}",
    response_model=QueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get query response",
    description="Retrieve a specific query response by ID"
)
async def get_response(response_id: str, db: Session = Depends(get_db)):
    """Get a specific query response by ID."""
    try:
        log.info("🔍 Retrieving response...")
        response = get_query_response(db, response_id)
        if response:
            return response
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Response with ID {response_id} not found"
            )
    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Failed to retrieve response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve response: {e}"
        )


@router.get(
    "/responses",
    status_code=status.HTTP_200_OK,
    summary="Get all query responses",
    description="Retrieve all query responses with pagination"
)
async def get_all_responses_endpoint(
    db: Session = Depends(get_db)
):
    """Get all query responses with pagination."""
    try:
        log.info("🔍 Retrieving all responses...")
        responses = get_all_responses(db)
        return {
            "total": len(responses),
            "responses": responses
        }
    except Exception as e:
        log.error(f"❌ Failed to retrieve responses: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve responses: {e}"
        )


@router.get(
    "/response/{response_id}",
    response_model=QueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get query response",
    description="Retrieve a specific query response by ID"
)
async def get_response(response_id: str, db: Session = Depends(get_db)):
    """Get a specific query response by ID."""
    try:
        log.info(f"🔍 Retrieving response: {response_id}")
        response = get_query_response(db, response_id)

        if not response:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Response with ID {response_id} not found"
            )

        return response

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Failed to retrieve response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve response: {str(e)}"
        )


@router.get(
    "/all-responses",
    status_code=status.HTTP_200_OK,
    summary="Get all query responses",
    description="Retrieve all query responses with pagination"
)
async def get_all_responses_endpoint(db: Session = Depends(get_db)):
    """Get all query responses with pagination."""
    try:
        responses = get_all_responses(db)

        return {
            "total": len(responses),
            "responses": responses
        }

    except Exception as e:
        log.error(f"❌ Failed to retrieve responses: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve responses: {str(e)}"
        )


@router.get(
    "/entry/{entry_id}/responses",
    status_code=status.HTTP_200_OK,
    summary="Get responses by entry",
    description="Get all query responses for a specific entry form"
)
async def get_responses_by_entry_endpoint(entry_id: str, db: Session = Depends(get_db)):
    """Get all query responses for a specific entry form."""
    try:
        log.info(f"🔍 Retrieving responses for entry: {entry_id}")

        # Verify entry exists
        if not verify_entry_exists(db, entry_id):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Entry form with ID {entry_id} not found"
            )

        responses = get_responses_by_entry(db, entry_id)

        return {
            "entry_id": entry_id,
            "total": len(responses),
            "responses": responses
        }

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Failed to retrieve responses: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to retrieve responses: {str(e)}"
        )


@router.delete(
    "/delete/{response_id}",
    status_code=status.HTTP_200_OK,
    summary="Delete query response",
    description="Delete a query response"
)
async def delete_response(response_id: str, db: Session = Depends(get_db)):
    """Delete a specific query response by ID."""
    try:
        log.info(f"🗑️ Attempting to delete response: {response_id}")
        success = delete_query_response(db, response_id)

        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Response with ID {response_id} not found"
            )

        log.info(f"✅ Successfully deleted response: {response_id}")
        return {"detail": f"Successfully deleted response with ID: {response_id}"}

    except HTTPException:
        raise
    except Exception as e:
        log.error(f"❌ Failed to delete response: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to delete response: {str(e)}"
        )
