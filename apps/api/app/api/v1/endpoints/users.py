from fastapi import APIRouter, Response

from app.api.deps import AppSettings, Claims, CurrentUserID, DatabaseSession
from app.api.v1.endpoints.auth import clear_refresh_cookie
from app.schemas.auth import DeactivateAccount
from app.schemas.user import ProfileUpdate, ProfileView
from app.services import user_service

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me")
def profile(response: Response, db: DatabaseSession, user_id: CurrentUserID) -> ProfileView:
    response.headers["Cache-Control"] = "no-store"
    return ProfileView.model_validate(user_service.read_profile(db, user_id))


@router.patch("/me")
def update_profile(
    data: ProfileUpdate, response: Response, db: DatabaseSession, claims: Claims
) -> ProfileView:
    response.headers["Cache-Control"] = "no-store"
    return ProfileView.model_validate(user_service.update_profile(db, claims, data))


@router.post("/me/deactivate", status_code=204)
def deactivate(
    data: DeactivateAccount,
    response: Response,
    db: DatabaseSession,
    claims: Claims,
    settings: AppSettings,
) -> None:
    user_service.deactivate_account(db, claims, data.current_password)
    clear_refresh_cookie(response, settings)
