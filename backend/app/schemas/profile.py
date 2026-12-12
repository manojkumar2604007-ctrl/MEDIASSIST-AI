from typing import Optional

from pydantic import BaseModel

from app.schemas.patient import ProfileCompletionSummary


class ProfileImageResponse(BaseModel):
    has_image: bool
    signed_url: Optional[str] = None
    expires_in: Optional[int] = None
    storage_configured: bool = True
    completion: Optional[ProfileCompletionSummary] = None
