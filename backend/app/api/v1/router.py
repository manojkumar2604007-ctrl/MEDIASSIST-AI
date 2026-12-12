from fastapi import APIRouter

from app.api.v1.admin import router as admin_router
from app.api.v1.ai import router as ai_router
from app.api.v1.appointments import router as appointments_router
from app.api.v1.auth import router as auth_router
from app.api.v1.consents import router as consents_router
from app.api.v1.doctors import router as doctors_router
from app.api.v1.documents import router as documents_router
from app.api.v1.fundus import router as fundus_router
from app.api.v1.fundus_ai import router as fundus_ai_router
from app.api.v1.medical_records import router as medical_records_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.oct import router as oct_router
from app.api.v1.patients import router as patients_router
from app.api.v1.profiles import router as profiles_router
from app.api.v1.rbac_test import router as rbac_test_router
from app.api.v1.system import router as system_router
from app.api.v1.verification import router as verification_router
from app.api.v1.vision_tests import router as vision_tests_router

api_v1_router = APIRouter()
api_v1_router.include_router(system_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(rbac_test_router)
api_v1_router.include_router(patients_router)
api_v1_router.include_router(doctors_router)
api_v1_router.include_router(profiles_router)
api_v1_router.include_router(verification_router)
api_v1_router.include_router(consents_router)
api_v1_router.include_router(medical_records_router)
api_v1_router.include_router(fundus_router)
api_v1_router.include_router(fundus_ai_router)
api_v1_router.include_router(oct_router)
api_v1_router.include_router(vision_tests_router)
api_v1_router.include_router(documents_router)
api_v1_router.include_router(ai_router)
api_v1_router.include_router(appointments_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(admin_router)
