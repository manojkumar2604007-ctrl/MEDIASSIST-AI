from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.ai.fundus.model_adapter import FundusModelAdapter
from app.api.deps import get_current_user, require_doctor, require_patient
from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.user import User
from app.schemas.fundus_ai import (
    FundusAiAnalysisListData,
    FundusAiAnalysisResponse,
    FundusAiCapabilitiesResponse,
    FundusAiReviewCreateRequest,
)
from app.schemas.system import ApiResponse
from app.services.clinical_diagnostics_service import get_fundus_storage_service
from app.services.fundus_ai_service import (
    FundusAiService,
    get_fundus_ai_adapter_dep,
)
from app.services.storage_service import SupabaseStorageService

router = APIRouter(prefix="/fundus-ai", tags=["Fundus AI Analysis"])


@router.get(
    "/capabilities",
    response_model=ApiResponse[FundusAiCapabilitiesResponse],
    summary="Report fundus AI model availability, license, limitations, and CPU runtime info",
)
def get_fundus_ai_capabilities(
    _current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    model_adapter: FundusModelAdapter = Depends(get_fundus_ai_adapter_dep),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[FundusAiCapabilitiesResponse]:
    data = FundusAiService(
        db, model_adapter=model_adapter, settings=settings
    ).get_capabilities()
    return ApiResponse(
        success=True,
        message="Fundus AI capabilities retrieved.",
        data=data,
    )


@router.post(
    "/images/{image_id}/analyze",
    status_code=status.HTTP_201_CREATED,
    response_model=ApiResponse[FundusAiAnalysisResponse],
    summary="Run local fundus AI model analysis on an authorized fundus image",
)
def analyze_fundus_image(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    fundus_storage: SupabaseStorageService = Depends(get_fundus_storage_service),
    model_adapter: FundusModelAdapter = Depends(get_fundus_ai_adapter_dep),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[FundusAiAnalysisResponse]:
    data = FundusAiService(
        db,
        fundus_storage=fundus_storage,
        model_adapter=model_adapter,
        settings=settings,
    ).analyze_fundus_image(
        current_user=current_user,
        image_id=image_id,
    )
    return ApiResponse(
        success=True,
        message="Fundus AI analysis completed.",
        data=data,
    )


@router.get(
    "/images/{image_id}/analyses",
    response_model=ApiResponse[FundusAiAnalysisListData],
    summary="List fundus AI analyses for a specific fundus image",
)
def list_image_analyses(
    image_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    model_adapter: FundusModelAdapter = Depends(get_fundus_ai_adapter_dep),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[FundusAiAnalysisListData]:
    data = FundusAiService(
        db, model_adapter=model_adapter, settings=settings
    ).list_image_analyses(
        current_user=current_user,
        image_id=image_id,
    )
    return ApiResponse(
        success=True,
        message="Fundus image AI analyses retrieved.",
        data=data,
    )


@router.get(
    "/analyses/{analysis_id}",
    response_model=ApiResponse[FundusAiAnalysisResponse],
    summary="Get details, predictions, and clinician reviews for a fundus AI analysis",
)
def get_analysis_detail(
    analysis_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    model_adapter: FundusModelAdapter = Depends(get_fundus_ai_adapter_dep),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[FundusAiAnalysisResponse]:
    data = FundusAiService(
        db, model_adapter=model_adapter, settings=settings
    ).get_analysis_detail(
        current_user=current_user,
        analysis_id=analysis_id,
    )
    return ApiResponse(
        success=True,
        message="Fundus AI analysis details retrieved.",
        data=data,
    )


@router.post(
    "/analyses/{analysis_id}/review",
    response_model=ApiResponse[FundusAiAnalysisResponse],
    summary="Submit clinician review status and notes without altering raw model predictions",
)
def review_fundus_ai_analysis(
    analysis_id: UUID,
    payload: FundusAiReviewCreateRequest,
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    model_adapter: FundusModelAdapter = Depends(get_fundus_ai_adapter_dep),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[FundusAiAnalysisResponse]:
    data = FundusAiService(
        db, model_adapter=model_adapter, settings=settings
    ).submit_clinician_review(
        current_user=current_user,
        analysis_id=analysis_id,
        payload=payload,
    )
    return ApiResponse(
        success=True,
        message="Clinician review recorded.",
        data=data,
    )


@router.get(
    "/patient/me/history",
    response_model=ApiResponse[FundusAiAnalysisListData],
    summary="List authenticated patient's fundus AI analysis history",
)
def get_my_fundus_ai_history(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_patient),
    db: Session = Depends(get_db),
    model_adapter: FundusModelAdapter = Depends(get_fundus_ai_adapter_dep),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[FundusAiAnalysisListData]:
    data = FundusAiService(
        db, model_adapter=model_adapter, settings=settings
    ).get_patient_history(
        current_user=current_user,
        patient_user_id=current_user.id,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Patient fundus AI history retrieved.",
        data=data,
    )


@router.get(
    "/doctor/patients/{patient_user_id}/history",
    response_model=ApiResponse[FundusAiAnalysisListData],
    summary="List authorized patient's fundus AI analysis history for a consented verified doctor",
)
def get_doctor_patient_fundus_ai_history(
    patient_user_id: UUID,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(require_doctor),
    db: Session = Depends(get_db),
    model_adapter: FundusModelAdapter = Depends(get_fundus_ai_adapter_dep),
    settings: Settings = Depends(get_settings),
) -> ApiResponse[FundusAiAnalysisListData]:
    data = FundusAiService(
        db, model_adapter=model_adapter, settings=settings
    ).get_patient_history(
        current_user=current_user,
        patient_user_id=patient_user_id,
        limit=limit,
        offset=offset,
    )
    return ApiResponse(
        success=True,
        message="Patient fundus AI history retrieved.",
        data=data,
    )
