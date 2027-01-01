from app.db.supabase_client import supabase as db
from app.core.security import get_current_user
from app.schemas.note import NoteCreate, NoteOut
from fastapi import APIRouter, Depends, HTTPException
from app.db.models.user import User
from postgrest.exceptions import APIError
from uuid import UUID
from app.db.services import summarise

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

@router.post("/{note_id}/summary", response_model=NoteOut)
def summarise_note(note_id: UUID, user: User = Depends(get_current_user)):
    found = (
        db.table("notes").select("*")
        .eq("id", str(note_id)).eq("user_id", str(user.id))
        .execute()
    )
    if not found.data:
        raise HTTPException(status_code=404, detail="Note not found")

    note = found.data[0]
    if note["summary"]:
        return note  # already summarised, saves your Gemini quota

    try:
        summary = summarise(note["content"])
    except Exception as e:
        print("GEMINI ERROR:", e)
        raise HTTPException(status_code=502, detail="Could not summarise, try again")

    updated = db.table("notes").update({"summary": summary}).eq("id", str(note_id)).execute()
    return updated.data[0]


