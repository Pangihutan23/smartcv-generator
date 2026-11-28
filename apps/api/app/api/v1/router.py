from fastapi import APIRouter

from app.api.v1.endpoints import (
    assistant,
    auth,
    cv_export,
    cvs,
    health,
    matching,
    repository,
    resume,
    users,
)

router = APIRouter()
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(repository.router)
router.include_router(cvs.router)
router.include_router(cv_export.router)
router.include_router(resume.router)
router.include_router(matching.router)
router.include_router(assistant.router)
