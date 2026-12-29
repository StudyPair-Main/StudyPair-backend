from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_current_user
from app.db.database import get_db
from app.db.models.user import User
from app.schemas.user import PublicUser, UserMe, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserMe, summary="Get my profile")
async def get_my_profile(current_user: User = Depends(get_current_user)) -> User:
    """Return the authenticated user's application profile."""
    return current_user


@router.patch("/me", response_model=UserMe, summary="Update my profile")
async def update_my_profile(
    payload: UserUpdate,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_db),
) -> User:
    """Update editable fields on the authenticated user's own profile."""
    profile = await session.get(User, current_user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="User profile not found")
    changes = payload.model_dump(exclude_unset=True)
    for field, value in changes.items():
        setattr(profile, field, value.strip() if isinstance(value, str) else value)
    await session.commit()
    return profile


@router.get("/{user_id}", response_model=PublicUser, summary="Get a public profile")
async def get_public_profile(
    user_id: UUID,
    session: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> User:
    """Return public profile fields without email or credential data."""
    result = await session.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user
