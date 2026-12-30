from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from postgrest.exceptions import APIError

from app.core.security import get_current_user
from app.db.models.user import User
from app.db.supabase_client import supabase
from app.schemas.message import MessageCreate, MessageOut
from app.schemas.study_request import StudyRequestCreate, StudyRequestOut

router = APIRouter(prefix="/study-requests", tags=["study requests"])


def _load_request(request_id: UUID) -> dict:
    try:
        result = (
            supabase.table("study_requests")
            .select("*")
            .eq("id", str(request_id))
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load the study room") from None
    if not result.data:
        raise HTTPException(status_code=404, detail="Study room not found")
    return result.data[0]


def _load_rooms(rows: list[dict]) -> list[dict]:
    """Attach public topic and member details to a batch of room rows."""
    if not rows:
        return []

    request_ids = [row["id"] for row in rows]
    topic_ids = list({row["topic_id"] for row in rows})
    try:
        member_result = (
            supabase.table("request_members")
            .select("request_id, user_id, joined_at, attended")
            .in_("request_id", request_ids)
            .order("joined_at")
            .execute()
        )
        topic_result = (
            supabase.table("topics")
            .select("id, course, name, description, category")
            .in_("id", topic_ids)
            .execute()
        )
        member_rows = member_result.data
        topic_rows = topic_result.data
        user_ids = list({member["user_id"] for member in member_rows})
        if user_ids:
            user_result = (
                supabase.table("users")
                .select("id, fullname, department, bio")
                .in_("id", user_ids)
                .execute()
            )
            users = {str(user["id"]): user for user in user_result.data}
        else:
            users = {}
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load study room details") from None

    topics = {str(topic["id"]): topic for topic in topic_rows}
    members_by_request: dict[str, list[dict]] = {str(request_id): [] for request_id in request_ids}
    for member in member_rows:
        profile = users.get(str(member["user_id"]))
        if profile is None:
            continue
        members_by_request[str(member["request_id"])].append(
            {
                **profile,
                "joined_at": member["joined_at"],
                "attended": member["attended"],
            }
        )

    enriched = []
    for row in rows:
        topic = topics.get(str(row["topic_id"]))
        if topic is None:
            raise HTTPException(status_code=502, detail="Study room topic is unavailable")
        enriched.append(
            {
                **row,
                "topic": topic,
                "members": members_by_request[str(row["id"])],
            }
        )
    return enriched


@router.post("", response_model=StudyRequestOut, status_code=201, summary="Create a study room")
def create_study_request(
    payload: StudyRequestCreate,
    current_user: User = Depends(get_current_user),
):
    data = {**payload.model_dump(mode="json"), "user_id": str(current_user.id)}
    try:
        result = supabase.table("study_requests").insert(data).execute()
    except APIError:
        raise HTTPException(status_code=502, detail="Could not create the study room") from None
    if not result.data:
        raise HTTPException(status_code=502, detail="Could not create the study room")

    room = result.data[0]
    try:
        supabase.table("request_members").insert(
            {"request_id": room["id"], "user_id": str(current_user.id)}
        ).execute()
    except APIError:
        # Keep a room from being left behind if its creator could not be added.
        try:
            supabase.table("study_requests").delete().eq("id", room["id"]).execute()
        except APIError:
            pass
        raise HTTPException(status_code=502, detail="Could not add the creator to the study room") from None
    return _load_rooms([room])[0]


@router.get("", response_model=list[StudyRequestOut], summary="List open study rooms")
def list_study_requests():
    try:
        result = (
            supabase.table("study_requests")
            .select("*")
            .eq("status", "open")
            .order("start_time")
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load study rooms") from None
    return _load_rooms(result.data)


@router.get("/mine", response_model=list[StudyRequestOut], summary="List my study rooms")
def list_my_study_requests(current_user: User = Depends(get_current_user)):
    user_id = str(current_user.id)
    try:
        created_result = (
            supabase.table("study_requests").select("*").eq("user_id", user_id).execute()
        )
        membership_result = (
            supabase.table("request_members")
            .select("request_id")
            .eq("user_id", user_id)
            .execute()
        )
        request_ids = {str(member["request_id"]) for member in membership_result.data}
        request_ids.update(str(room["id"]) for room in created_result.data)
        if not request_ids:
            return []
        room_result = (
            supabase.table("study_requests").select("*").in_("id", list(request_ids)).execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load your study rooms") from None

    rows = sorted(room_result.data, key=lambda row: row["created_at"], reverse=True)
    return _load_rooms(rows)


@router.get("/{request_id}", response_model=StudyRequestOut, summary="Get a study room")
def get_study_request(request_id: UUID):
    return _load_rooms([_load_request(request_id)])[0]


def _require_request_member(request_id: UUID, current_user: User) -> None:
    _load_request(request_id)
    try:
        result = (
            supabase.table("request_members")
            .select("user_id")
            .eq("request_id", str(request_id))
            .eq("user_id", str(current_user.id))
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not verify study room membership") from None
    if not result.data:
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


@router.post("/{request_id}/join", response_model=StudyRequestOut, summary="Join a study room")
def join_study_request(request_id: UUID, current_user: User = Depends(get_current_user)):
    room = _load_request(request_id)
    if room["status"] != "open":
        raise HTTPException(status_code=409, detail="This study room is not open")

    try:
        member_result = (
            supabase.table("request_members")
            .select("user_id")
            .eq("request_id", str(request_id))
            .execute()
        )
        if any(str(member["user_id"]) == str(current_user.id) for member in member_result.data):
            raise HTTPException(status_code=409, detail="You already joined this study room")
        if len(member_result.data) >= room["max_members"]:
            raise HTTPException(status_code=409, detail="This study room is full")

        supabase.table("request_members").insert(
            {"request_id": str(request_id), "user_id": str(current_user.id)}
        ).execute()
        if len(member_result.data) + 1 >= room["max_members"]:
            supabase.table("study_requests").update({"status": "matched"}).eq(
                "id", str(request_id)
            ).eq("status", "open").execute()
    except HTTPException:
        raise
    except APIError as error:
        if getattr(error, "code", None) == "23505":
            raise HTTPException(status_code=409, detail="You already joined this study room") from None
        raise HTTPException(status_code=502, detail="Could not join the study room") from None
    return _load_rooms([_load_request(request_id)])[0]


@router.delete("/{request_id}/leave", response_model=StudyRequestOut, summary="Leave a study room")
def leave_study_request(request_id: UUID, current_user: User = Depends(get_current_user)):
    room = _load_request(request_id)
    if room["status"] not in {"open", "matched"}:
        raise HTTPException(status_code=409, detail="You cannot leave a study room after it starts")

    try:
        member_result = (
            supabase.table("request_members")
            .select("user_id")
            .eq("request_id", str(request_id))
            .eq("user_id", str(current_user.id))
            .execute()
        )
        if not member_result.data:
            raise HTTPException(status_code=404, detail="You are not a member of this study room")
        (
            supabase.table("request_members")
            .delete()
            .eq("request_id", str(request_id))
            .eq("user_id", str(current_user.id))
            .execute()
        )
        remaining_members = (
            supabase.table("request_members")
            .select("user_id")
            .eq("request_id", str(request_id))
            .execute()
        )
        if not remaining_members.data:
            supabase.table("study_requests").update({"status": "cancelled"}).eq(
                "id", str(request_id)
            ).eq("status", room["status"]).execute()
        elif room["status"] == "matched":
            supabase.table("study_requests").update({"status": "open"}).eq(
                "id", str(request_id)
            ).eq("status", "matched").execute()
    except HTTPException:
        raise
    except APIError:
        raise HTTPException(status_code=502, detail="Could not leave the study room") from None
    return _load_rooms([_load_request(request_id)])[0]


def _update_room_status(
    request_id: UUID,
    current_user: User,
    *,
    allowed_statuses: set[str],
    changes: dict,
    failure_detail: str,
) -> dict:
    room = _load_request(request_id)
    if str(room["user_id"]) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only the room creator can do this")
    if room["status"] not in allowed_statuses:
        raise HTTPException(status_code=409, detail=failure_detail)

    try:
        result = (
            supabase.table("study_requests")
            .update(changes)
            .eq("id", str(request_id))
            .eq("status", room["status"])
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not update the study room") from None
    if not result.data:
        raise HTTPException(status_code=409, detail=failure_detail)
    return result.data[0]


@router.patch("/{request_id}/cancel", response_model=StudyRequestOut, summary="Cancel a study room")
def cancel_study_request(request_id: UUID, current_user: User = Depends(get_current_user)):
    room = _load_request(request_id)
    if str(room["user_id"]) != str(current_user.id):
        raise HTTPException(status_code=403, detail="Only the room creator can do this")
    if room.get("started_at") is not None:
        raise HTTPException(status_code=409, detail="A started study room cannot be cancelled")
    if room["status"] == "matched":
        raise HTTPException(
            status_code=409,
            detail="A matched study room cannot be cancelled; leave the room instead",
        )
    updated = _update_room_status(
        request_id,
        current_user,
        allowed_statuses={"open"},
        changes={"status": "cancelled"},
        failure_detail="This study room cannot be cancelled in its current state",
    )
    return _load_rooms([updated])[0]


@router.patch("/{request_id}/start", response_model=StudyRequestOut, summary="Start studying")
def start_study_request(request_id: UUID, current_user: User = Depends(get_current_user)):
    updated = _update_room_status(
        request_id,
        current_user,
        allowed_statuses={"open", "matched"},
        changes={"status": "in_progress", "started_at": datetime.now(timezone.utc).isoformat()},
        failure_detail="This study room cannot be started in its current state",
    )
    return _load_rooms([updated])[0]


@router.patch("/{request_id}/end", response_model=StudyRequestOut, summary="Finish studying")
def end_study_request(request_id: UUID, current_user: User = Depends(get_current_user)):
    updated = _update_room_status(
        request_id,
        current_user,
        allowed_statuses={"in_progress"},
        changes={"status": "completed", "ended_at": datetime.now(timezone.utc).isoformat()},
        failure_detail="Only a study room in progress can be finished",
    )
    return _load_rooms([updated])[0]
