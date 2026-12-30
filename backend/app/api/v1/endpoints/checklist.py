import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from postgrest.exceptions import APIError

from app.core.security import get_current_user
from app.db.models.user import User
from app.db.supabase_client import supabase
from app.schemas.checklist import ChecklistItemCreate, ChecklistItemOut, ChecklistItemPatch

router = APIRouter(prefix="/study-requests", tags=["study requests"])
logger = logging.getLogger(__name__)


def _require_request_member(request_id: UUID, current_user: User) -> str:
    try:
        request_result = (
            supabase.table("study_requests")
            .select("id, status")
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
    return request_result.data[0]["status"]


@router.get(
    "/{request_id}/checklist",
    response_model=list[ChecklistItemOut],
    summary="List study room checklist items",
)
def list_checklist_items(
    request_id: UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
):
    _require_request_member(request_id, current_user)
    start = (page - 1) * page_size
    try:
        result = (
            supabase.table("checklist_items")
            .select("id, request_id, title, done, created_at")
            .eq("request_id", str(request_id))
            .order("created_at")
            .order("id")
            .range(start, start + page_size - 1)
            .execute()
        )
    except APIError as exc:
        logger.error(
            "Could not load checklist for study request %s: code=%s message=%s details=%s",
            request_id,
            exc.code,
            exc.message,
            exc.details,
        )
        raise HTTPException(status_code=502, detail="Could not load the study room checklist") from None
    return result.data


@router.post(
    "/{request_id}/checklist",
    response_model=ChecklistItemOut,
    status_code=201,
    summary="Add a study room checklist item",
)
def create_checklist_item(
    request_id: UUID,
    payload: ChecklistItemCreate,
    current_user: User = Depends(get_current_user),
):
    request_status = _require_request_member(request_id, current_user)
    if request_status in {"cancelled", "completed"}:
        raise HTTPException(
            status_code=409,
            detail="Cannot add checklist items to a cancelled or completed study room",
        )
    try:
        result = (
            supabase.table("checklist_items")
            .insert({"request_id": str(request_id), "title": payload.title})
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not add the checklist item") from None
    if not result.data:
        raise HTTPException(status_code=502, detail="Could not add the checklist item")
    return result.data[0]


@router.patch(
    "/{request_id}/checklist/{item_id}",
    response_model=ChecklistItemOut,
    summary="Edit a study room checklist item",
)
def update_checklist_item(
    request_id: UUID,
    item_id: UUID,
    payload: ChecklistItemPatch,
    current_user: User = Depends(get_current_user),
):
    request_status = _require_request_member(request_id, current_user)
    if request_status in {"cancelled", "completed"}:
        raise HTTPException(
            status_code=409,
            detail="Cannot edit checklist items in a cancelled or completed study room",
        )
    try:
        result = (
            supabase.table("checklist_items")
            .update(payload.model_dump(exclude_unset=True))
            .eq("request_id", str(request_id))
            .eq("id", str(item_id))
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not update the checklist item") from None
    if not result.data:
        raise HTTPException(status_code=404, detail="Checklist item not found")
    return result.data[0]


@router.delete(
    "/{request_id}/checklist/{item_id}",
    status_code=204,
    response_class=Response,
    summary="Remove a study room checklist item",
)
def delete_checklist_item(
    request_id: UUID,
    item_id: UUID,
    current_user: User = Depends(get_current_user),
):
    request_status = _require_request_member(request_id, current_user)
    if request_status in {"cancelled", "completed"}:
        raise HTTPException(
            status_code=409,
            detail="Cannot remove checklist items from a cancelled or completed study room",
        )
    try:
        item_result = (
            supabase.table("checklist_items")
            .select("id")
            .eq("request_id", str(request_id))
            .eq("id", str(item_id))
            .execute()
        )
        if not item_result.data:
            raise HTTPException(status_code=404, detail="Checklist item not found")
        (
            supabase.table("checklist_items")
            .delete()
            .eq("request_id", str(request_id))
            .eq("id", str(item_id))
            .execute()
        )
    except HTTPException:
        raise
    except APIError:
        raise HTTPException(status_code=502, detail="Could not remove the checklist item") from None
    return Response(status_code=204)
