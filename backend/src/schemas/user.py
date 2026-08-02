from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class UserBase(BaseModel):
    email: str
    full_name: Optional[str] = None
    is_active: bool = True

class UserCreate(UserBase):
    sso_id: str

class UserResponse(UserBase):
    id: int
    sso_id: str
    created_at: datetime

    class Config:
        from_attributes = True
