from pydantic import BaseModel, EmailStr, Field
from typing import Optional, Literal


class ProfessionalCreate(BaseModel):
    # User details
    full_name: str = Field(..., min_length=2, max_length=255)
    email: EmailStr
    phone_number: Optional[str] = Field(default=None, max_length=20)
    location: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=72)

    # Professional details
    designation: Literal["PROFESSIONAL", "DOCTOR"]
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    experience_years: Optional[int] = Field(default=None, ge=0)
    license_number: Optional[str] = None

class ProfessionalUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    email: Optional[EmailStr] = None
    phone_number: Optional[str] = Field(default=None, max_length=20)
    location: Optional[str] = None

    designation: Optional[Literal["PROFESSIONAL", "DOCTOR"]] = None
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    experience_years: Optional[int] = Field(default=None, ge=0)
    license_number: Optional[str] = None

class ProfessionalStatusUpdate(BaseModel):
    is_active: bool
