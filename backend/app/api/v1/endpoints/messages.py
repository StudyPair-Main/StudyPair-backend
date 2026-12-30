from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from postgrest.exceptions import APIError

from app.core.security import get_current_user
from app.db.models.user import User
from app.db.supabase_client import supabase
from app.schemas.message import MessageCreate, MessageOut

router = APIRouter(prefix="/study-requests", tags=["study requests"])


def _require_request_member(request_id: UUID, current_user: User) -> None:
    try:
        request_result = (
            supabase.table("study_requests")
            .select("id")
            .eq("id", str(request_id))
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load the study room") from None
    if not request_result.data:
        raise HTTPException(status_code=404, detail="Study room not found")

    try:
        member_result = (
            supabase.table("request_members")
            .select("user_id")
            .eq("request_id", str(request_id))
            .eq("user_id", str(current_user.id))
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not verify study room membership") from None
    if not member_result.data:
        raise HTTPException(status_code=403, detail="You must be a member of this study room")


@router.get(
    "/{request_id}/messages",
    response_model=list[MessageOut],
    summary="Read study room messages",
)
def list_study_request_messages(
    request_id: UUID,
    current_user: User = Depends(get_current_user),
):
    _require_request_member(request_id, current_user)
    try:
        result = (
            supabase.table("messages")
            .select("id, request_id, sender_id, body, created_at")
            .eq("request_id", str(request_id))
            .order("created_at")
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load study room messages") from None
    return result.data


@router.post(
    "/{request_id}/messages",
    response_model=MessageOut,
    status_code=201,
    summary="Send a study room message",
)
def create_study_request_message(
    request_id: UUID,
    payload: MessageCreate,
    current_user: User = Depends(get_current_user),
):
    _require_request_member(request_id, current_user)
    try:
        result = (
            supabase.table("messages")
            .insert(
                {
                    "request_id": str(request_id),
                    "sender_id": str(current_user.id),
                    "body": payload.body,
                }
            )
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not send study room message") from None
    if not result.data:
        raise HTTPException(status_code=502, detail="Could not send study room message")
    return result.data[0]
