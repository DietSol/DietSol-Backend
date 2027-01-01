from pydantic import BaseModel, EmailStr, Field
from typing import Optional


class StaffCreate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=72)
    phone_number: Optional[str] = Field(default=None, max_length=20)
    location: Optional[str] = None

    permissions: dict[str, dict[str, bool]] = Field(
        default_factory=dict
    )

class StaffUpdate(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    phone_number: Optional[str] = Field(default=None, max_length=20)
    location: Optional[str] = None
    permissions: dict[str, dict[str, bool]] = Field(default_factory=dict)

class StaffStatusUpdate(BaseModel):
    is_active: bool