from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.clinical_diagnostics import FundusImage
from app.models.fundus_ai import (
    FundusAiAnalysis,
    FundusAiPrediction,
    FundusAiReview,
)


class FundusAiRepository:
    """Data-access layer for Phase 9 Fundus AI analyses, predictions, and reviews."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_fundus_image_by_id(self, image_id: UUID) -> Optional[FundusImage]:
        stmt = (
            select(FundusImage)
            .options(
                joinedload(FundusImage.patient),
                joinedload(FundusImage.uploaded_by),
            )
            .where(FundusImage.id == image_id)
        )
        return self.db.execute(stmt).scalar_one_or_none()

    def create_analysis(self, analysis: FundusAiAnalysis) -> FundusAiAnalysis:
        self.db.add(analysis)
        self.db.flush()
        return analysis

    def add_prediction(self, prediction: FundusAiPrediction) -> FundusAiPrediction:
        self.db.add(prediction)
        self.db.flush()
        return prediction

    def add_review(self, review: FundusAiReview) -> FundusAiReview:
        self.db.add(review)
        self.db.flush()
        return review

    def get_analysis_by_id(self, analysis_id: UUID) -> Optional[FundusAiAnalysis]:
        stmt = (
            select(FundusAiAnalysis)
            .options(
                joinedload(FundusAiAnalysis.fundus_image),
                joinedload(FundusAiAnalysis.patient),
                joinedload(FundusAiAnalysis.requested_by),
                selectinload(FundusAiAnalysis.predictions),
                selectinload(FundusAiAnalysis.reviews).joinedload(FundusAiReview.reviewer),
            )
            .where(FundusAiAnalysis.id == analysis_id)
        )
        return self.db.execute(stmt).unique().scalar_one_or_none()

    def list_analyses_for_image(self, image_id: UUID) -> list[FundusAiAnalysis]:
        stmt = (
            select(FundusAiAnalysis)
            .options(
                joinedload(FundusAiAnalysis.fundus_image),
                joinedload(FundusAiAnalysis.patient),
                joinedload(FundusAiAnalysis.requested_by),
                selectinload(FundusAiAnalysis.predictions),
                selectinload(FundusAiAnalysis.reviews).joinedload(FundusAiReview.reviewer),
            )
            .where(FundusAiAnalysis.fundus_image_id == image_id)
            .order_by(FundusAiAnalysis.created_at.desc())
        )
        return list(self.db.execute(stmt).unique().scalars().all())

    def list_analyses_for_patient(
        self,
        patient_user_id: UUID,
        *,
        limit: int = 50,
        offset: int = 0,
    ) -> list[FundusAiAnalysis]:
        stmt = (
            select(FundusAiAnalysis)
            .options(
                joinedload(FundusAiAnalysis.fundus_image),
                joinedload(FundusAiAnalysis.patient),
                joinedload(FundusAiAnalysis.requested_by),
                selectinload(FundusAiAnalysis.predictions),
                selectinload(FundusAiAnalysis.reviews).joinedload(FundusAiReview.reviewer),
            )
            .where(FundusAiAnalysis.patient_user_id == patient_user_id)
            .order_by(FundusAiAnalysis.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.execute(stmt).unique().scalars().all())
