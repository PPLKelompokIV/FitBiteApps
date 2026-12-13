from datetime import date, datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class JournalHistoryItem(BaseModel):
    id: int
    user_id: int
    entry_date: date
    title: str
    content: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class JournalHistoryResponse(BaseModel):
    success: bool = True
    user_id: int
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    total: int
    items: List[JournalHistoryItem]