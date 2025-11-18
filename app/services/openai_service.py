from typing import Any, Coroutine
from fastapi import HTTPException
from openai import OpenAI
import json
from app.config import settings
from app.logger import get_logger
from app.models.schemas import QueryResponse

log = get_logger(__name__)

OPENAI_KEY = settings.OPENAI_API_KEY

client = OpenAI(api_key=OPENAI_KEY)

def Extract_Json(response):
    try:
        # Find message with actual content
        for item in response.output:
            if hasattr(item, "content") and item.content:
                content = item.content[0]
                if hasattr(content, "text") and content.text:
                    text = content.text.strip()

                    # 🧹 Clean up potential formatting issues
                    text = text.strip("`")  # remove accidental markdown
                    text = text.replace("\n", "").replace("\r", "")

                    # Try to parse JSON
                    try:
                        parsed_json = json.loads(text)
                        return parsed_json
                    except json.JSONDecodeError as e:
                        log.error("⚠️ JSON decode error:", e)
                        log.info("Attempting to repair malformed JSON...")
                        # You can fix small trailing braces or commas if needed
                        repaired = text.replace("}”", "}").replace("”", '"')
                        repaired = repaired.replace("\t", "").strip()
                        return json.loads(repaired)
        log.error("❌ No valid JSON content found in response")
        return None

    except Exception as e:
        log.error(f"❌ Failed to extract JSON: {e}")
        return None

async def OpenAI_Service(prompt_instructions: str):
    """
    Sends the uploaded PDF (via file_id) to GPT-5 for direct analysis.
    """
    model_name = settings.OPENAI_MODEL
    max_token = settings.OPENAI_MAX_TOKEN

    try:
        response = client.responses.parse(
            model=model_name,
            input=[
                {
                    "role": "user",
                    "content": [
                        {"type": "input_text", "text": prompt_instructions},
                    ],
                }
            ],
            max_output_tokens=max_token,
            text_format=QueryResponse
        )
        log.info("✅ OpenAI response received successfully.")
        response_json = Extract_Json(response)

        if response_json:
            return response_json
        else:
            log.error("No JSON could be extracted.")

    except Exception as e:
        log.error(f"❌ OpenAI API error: {e}")
        raise HTTPException(status=500, detail=f"OpenAI error: {e}")