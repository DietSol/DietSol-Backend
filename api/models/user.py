
import uuid
from sqlalchemy import (Column,String,Text,Boolean,ForeignKey,DateTime,func,)
from sqlalchemy.dialects.postgresql import UUID,JSONB
from sqlalchemy.orm import relationship
from api.core.database import Base

class Organizations(Base):
    __tablename__ = "organizations"

    id = Column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4)
    name = Column(String(255), nullable=False)

class User(Base):
    __tablename__ = "users"

    id = Column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4)
    org_id = Column(UUID(as_uuid=True),ForeignKey("organizations.id"),nullable=False)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), unique=True, nullable=True)
    password_hash = Column(Text, nullable=True)
    google_subject = Column(Text, unique=True, nullable=True)
    role = Column(String(20), nullable=False)
    phone_number = Column(String(20), nullable=True)
    location = Column(Text, nullable=True)
    referral_code = Column(String(30), unique=True, nullable=True)
    referred_by_code=Column(String(30), unique=True, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_email_verified = Column(Boolean, default=False, nullable=False)
    permissions = Column(JSONB, nullable=True, default=dict)
    created_by = Column(UUID(as_uuid=True),ForeignKey("users.id"),nullable=True)
    last_login_at = Column(DateTime(timezone=True), nullable=True)
    password_reset_token_hash = Column(Text,nullable=True)
    password_reset_expires_at = Column(DateTime(timezone=True),nullable=True)
    created_at = Column(DateTime(timezone=True),server_default=func.now(),nullable=False)
    updated_at = Column(DateTime(timezone=True),server_default=func.now(),onupdate=func.now(),nullable=False)
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    professional = relationship("Professional", back_populates="user",uselist=False)