from fastapi import APIRouter

from app.api.v1.endpoints import auth, cvs, health, repository, users

router = APIRouter()
router.include_router(health.router)
router.include_router(auth.router)
router.include_router(users.router)
router.include_router(repository.router)
router.include_router(cvs.router)
