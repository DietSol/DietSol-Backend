from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from uuid import UUID
from api.core.database import get_db
from api.models.user import User
from api.schemas.staff import StaffCreate,StaffUpdate,StaffStatusUpdate
from api.core.security import hash_password
from api.dependencies import get_current_user
from api.core.permissions import require_roles

router = APIRouter(prefix="/admin", tags=["Admin - Staff"])


@router.post("/staff", status_code=status.HTTP_201_CREATED)
def create_staff(
    data: StaffCreate,
    db: Session = Depends(get_db),
    current_admin=Depends(require_roles("ADMIN"))
):

    # 2. Check duplicate email
    email = str(data.email).lower()

    existing_user = db.scalar(
        select(User).where(User.email == email)
    )

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    # 3. Create staff user
    new_staff = User(
        org_id=current_admin.org_id,
        full_name=data.full_name,
        email=email,
        password_hash=hash_password(data.password),
        phone_number=data.phone_number,
        location=data.location,
        role="STAFF",
        permissions=data.permissions,
        is_active=True
    )

    try:
        db.add(new_staff)
        db.commit()
        db.refresh(new_staff)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Staff account could not be created due to a data conflict"
        )

    return {
        "message": "Staff created successfully",
        "staff": {
            "id": str(new_staff.id),
            "full_name": new_staff.full_name,
            "email": new_staff.email,
            "role": new_staff.role,
            "permissions": new_staff.permissions
        }
    }

@router.get("/staff")
def get_all_staff(db: Session = Depends(get_db),current_admin=Depends(require_roles("ADMIN"))):
    
    staff_list = db.scalars(
        select(User).where(
            User.role == "STAFF",
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None)
        )
    ).all()

    return {
        "message": "Staff list retrieved successfully",
        "total": len(staff_list),
        "staff": [
            {
                "id": str(staff.id),
                "full_name": staff.full_name,
                "email": staff.email,
                "phone_number": staff.phone_number,
                "location": staff.location,
                "is_active": staff.is_active,
                "permissions": staff.permissions,
                "created_at": staff.created_at
            }
            for staff in staff_list
        ]
    }



@router.get("/staff/{staff_id}")
def get_staff_by_id(
    staff_id: UUID,
    db: Session = Depends(get_db),
    current_admin=Depends(require_roles("ADMIN"))
):
    staff = db.scalar(
        select(User).where(
            User.id == staff_id,
            User.role == "STAFF",
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None)
        )
    )

    if not staff:
        raise HTTPException(
            status_code=404,
            detail="Staff not found"
        )

    return {
        "message": "Staff details retrieved successfully",
        "staff": {
            "id": str(staff.id),
            "full_name": staff.full_name,
            "email": staff.email,
            "phone_number": staff.phone_number,
            "location": staff.location,
            "role": staff.role,
            "is_active": staff.is_active,
            "permissions": staff.permissions,
            "created_at": staff.created_at,
            "updated_at": staff.updated_at
        }
    }

@router.put("/staff/{staff_id}")
def update_staff(
    staff_id: UUID,
    data: StaffUpdate,
    db: Session = Depends(get_db),
    current_admin=Depends(require_roles("ADMIN"))
):
    # Find staff in admin's organization
    staff = db.scalar(
        select(User).where(
            User.id == staff_id,
            User.role == "STAFF",
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None)
        )
    )

    if not staff:
        raise HTTPException(
            status_code=404,
            detail="Staff not found"
        )

    # Check duplicate email
    existing_email = db.scalar(
        select(User).where(
            User.email == data.email,
            User.id != staff_id,
            User.deleted_at.is_(None)
        )
    )

    if existing_email:
        raise HTTPException(
            status_code=400,
            detail="Email already registered"
        )

    # Update staff details
    staff.full_name = data.full_name
    staff.email = data.email
    staff.phone_number = data.phone_number
    staff.location = data.location
    staff.permissions = data.permissions

    try:
        db.commit()
        db.refresh(staff)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Unable to update staff"
        )

    return {
        "message": "Staff updated successfully",
        "staff": {
            "id": str(staff.id),
            "full_name": staff.full_name,
            "email": staff.email,
            "phone_number": staff.phone_number,
            "location": staff.location,
            "role": staff.role,
            "is_active": staff.is_active,
            "permissions": staff.permissions
        }
    }

@router.patch("/staff/{staff_id}/status")
def update_staff_status(
    staff_id: UUID,
    data: StaffStatusUpdate,
    db: Session = Depends(get_db),
    current_admin=Depends(require_roles("ADMIN"))
):
    # Find staff in admin's organization
    staff = db.scalar(
        select(User).where(
            User.id == staff_id,
            User.role == "STAFF",
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None)
        )
    )

    if not staff:
        raise HTTPException(
            status_code=404,
            detail="Staff not found"
        )

    staff.is_active = data.is_active

    db.commit()
    db.refresh(staff)

    return {
        "message": (
            "Staff activated successfully"
            if staff.is_active
            else "Staff deactivated successfully"
        ),
        "staff_id": str(staff.id),
        "is_active": staff.is_active
    }