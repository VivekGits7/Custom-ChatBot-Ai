from fastapi import HTTPException, status


class OpenAIServiceException(HTTPException):
    """Exception for OpenAI service errors."""

    def __init__(self, detail: str):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"OpenAI Service Error: {detail}"
        )