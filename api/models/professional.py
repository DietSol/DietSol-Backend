import uuid

from sqlalchemy import (
    Column, Text, Integer, Date, DateTime, ForeignKey,String
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from api.core.database import Base


class Professional(Base):
    __tablename__ = "professional"

    user_id = Column(UUID(as_uuid=True),ForeignKey("users.id"), primary_key=True)
    designation = Column(String(30), nullable=False)
    qualification = Column(Text, nullable=True)
    specialization = Column(Text, nullable=True)
    experience_years = Column(Integer, nullable=True)
    license_number = Column(Text, unique=True, nullable=True)
    created_at = Column(DateTime(timezone=True),server_default=func.now(),nullable=False)
    updated_at = Column(DateTime(timezone=True),server_default=func.now(),onupdate=func.now(),nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)
    
    user = relationship("User", back_populates="professional")
    