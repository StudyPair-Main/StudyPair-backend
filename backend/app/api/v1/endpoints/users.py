from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from postgrest.exceptions import APIError

from app.core.security import get_current_user
from app.db.models.user import User
from app.db.supabase_client import supabase
from app.schemas.user import PublicUser, UserMe, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserMe, summary="Get my profile")
def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.patch("/me", response_model=UserMe, summary="Update my profile")
def update_my_profile(payload: UserUpdate, current_user: User = Depends(get_current_user)):
    changes = {
        field: value.strip() if isinstance(value, str) else value
        for field, value in payload.model_dump(exclude_unset=True).items()
    }
    if not changes:
        return current_user
    try:
        result = supabase.table("users").update(changes).eq("id", str(current_user.id)).execute()
    except APIError:
        raise HTTPException(status_code=502, detail="Could not update your profile")
    if not result.data:
        raise HTTPException(status_code=404, detail="User profile not found")
    return result.data[0]


@router.get("/{user_id}", response_model=PublicUser, summary="Get a public profile")
def get_public_profile(user_id: UUID, _current_user: User = Depends(get_current_user)):
    try:
        result = (
            supabase.table("users")
            .select("id, fullname, department, bio")
            .eq("id", str(user_id))
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load the profile")
    if not result.data:
        raise HTTPException(status_code=404, detail="User not found")
    return result.data[0]