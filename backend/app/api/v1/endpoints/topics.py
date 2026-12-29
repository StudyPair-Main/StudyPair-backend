from fastapi import APIRouter, Depends, HTTPException, Query
from postgrest.exceptions import APIError

from app.core.security import get_current_user
from app.db.models.user import User
from app.db.supabase_client import supabase
from app.schemas.topic import TopicCreate, TopicOut

router = APIRouter(prefix="/topics", tags=["topics"])


@router.get("", response_model=list[TopicOut], summary="Find topics")
def list_topics(
    search: str | None = Query(default=None, max_length=200),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    _current_user: User = Depends(get_current_user),
):
    query = supabase.table("topics").select("*")
    term = (search or "").strip()
    if term:
        escaped_term = term.replace("\\", "\\\\").replace('"', '\\"')
        pattern = f'"%{escaped_term}%"'
        query = query.or_(
            f"course.ilike.{pattern},name.ilike.{pattern},description.ilike.{pattern}"
        )
    try:
        start = (page - 1) * page_size
        result = (
            query.order("course")
            .order("name")
            .order("id")
            .range(start, start + page_size - 1)
            .execute()
        )
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load topics")
    return result.data


@router.post("", response_model=TopicOut, status_code=201, summary="Create a topic")
def create_topic(payload: TopicCreate, current_user: User = Depends(get_current_user)):
    data = {**payload.model_dump(), "created_by": str(current_user.id)}
    try:
        result = supabase.table("topics").insert(data).execute()
    except APIError:
        raise HTTPException(status_code=502, detail="Could not save topic")
    if not result.data:
        raise HTTPException(status_code=502, detail="Could not save topic")
    return result.data[0]
