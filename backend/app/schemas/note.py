from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

class NoteCreate(BaseModel):
    title: str = Field(min_length=1)
    content : str = Field(min_length=1, max_length=20000)

class NoteOut(NoteCreate):
    model_config = ConfigDict(from_attributes=True)

    id:UUID
    summary:str | None =None
    created_at : datetime