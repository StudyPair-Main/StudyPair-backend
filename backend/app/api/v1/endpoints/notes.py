from app.db.supabase_client import supabase as db
from app.core.security import get_current_user
from app.schemas.note import NoteCreate, NoteOut
from fastapi import APIRouter, Depends, HTTPException
from app.db.models.user import User
from postgrest.exceptions import APIError

router = APIRouter(prefix="/notes", tags=["notes"])

@router.post("", response_model=NoteOut, status_code=201)
def create_note(payload: NoteCreate, user: User = Depends(get_current_user)):
    data = {**payload.model_dump(), "user_id": str(user.id)}
    try:
        result = db.table("notes").insert(data).execute()
    except APIError: 
        raise HTTPException(status_code=502, detail="Could not save note")
    return result.data[0]

@router.get("", response_model=list[NoteOut])
def list_notes(user:User = Depends(get_current_user)):
    try:
        result = db.table("notes").select("*").eq("user_id", str(user.id)).order("created_at", desc=True).execute()
    except APIError:
        raise HTTPException(status_code=502, detail="Could not load your notes")
    return result.data

