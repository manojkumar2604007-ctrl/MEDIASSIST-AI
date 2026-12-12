from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.profile import ProfileImageResponse
from app.schemas.system import ApiResponse
from app.services.profile_service import ProfileImageService, get_storage_service
from app.services.storage_service import SupabaseStorageService

router = APIRouter(prefix="/profiles", tags=["Profile Images"])


@router.post(
    "/me/image",
    response_model=ApiResponse[ProfileImageResponse],
    summary="Upload or replace the authenticated user's profile image",
)
async def upload_my_profile_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_storage_service),
) -> ApiResponse[ProfileImageResponse]:
    service = ProfileImageService(db, storage=storage)
    data = await service.upload_image(current_user, file)
    return ApiResponse(
        success=True,
        message="Profile image uploaded successfully.",
        data=data,
    )


@router.get(
    "/me/image",
    response_model=ApiResponse[ProfileImageResponse],
    summary="Get signed URL for the authenticated user's profile image",
)
def get_my_profile_image(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_storage_service),
) -> ApiResponse[ProfileImageResponse]:
    service = ProfileImageService(db, storage=storage)
    data = service.get_image_info(current_user)
    return ApiResponse(
        success=True,
        message="Profile image status retrieved.",
        data=data,
    )


@router.delete(
    "/me/image",
    response_model=ApiResponse[ProfileImageResponse],
    summary="Remove the authenticated user's profile image",
)
def delete_my_profile_image(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    storage: SupabaseStorageService = Depends(get_storage_service),
) -> ApiResponse[ProfileImageResponse]:
    service = ProfileImageService(db, storage=storage)
    data = service.delete_image(current_user)
    return ApiResponse(
        success=True,
        message="Profile image removed successfully.",
        data=data,
    )
