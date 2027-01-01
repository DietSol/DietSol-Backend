


from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from uuid import UUID
from api.core.database import get_db
from api.models.user import User
from api.models.professional import Professional
from api.schemas.professional import ProfessionalCreate, ProfessionalStatusUpdate,ProfessionalUpdate
from api.core.security import hash_password
from api.dependencies import get_current_user,generate_referral_code
from api.core.permissions import require_roles

router = APIRouter(prefix="/admin", tags=["Admin - Professionals"])

@router.get("/professionals")
def get_professionals(
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN"))
):
    professionals = (
        db.query(Professional)
        .join(User, Professional.user_id == User.id)
        .filter(
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None),
            Professional.deleted_at.is_(None)
        )
        .all()
    )

    return [
        {
            "user_id": professional.user_id,
            "full_name": professional.user.full_name,
            "email": professional.user.email,
            "phone_number": professional.user.phone_number,
            "designation": professional.designation,
            "qualification": professional.qualification,
            "specialization": professional.specialization,
            "experience_years": professional.experience_years,
            "license_number": professional.license_number,
            "is_active": professional.user.is_active,
            "referral_code": professional.user.referral_code,
        }
        for professional in professionals
    ]

@router.post("/professionals", status_code=status.HTTP_201_CREATED)
def create_professional(data: ProfessionalCreate,db: Session = Depends(get_db),current_admin: User = Depends(get_current_user)):
    # 1. Check admin permission
    if current_admin.role != "ADMIN":
        raise HTTPException(
            status_code=403,
            detail="Not authorized to create professionals"
        )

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

    # 3. Generate referral code for professionals only
    referral_code = None

    if data.designation in ["PROFESSIONAL","DOCTOR"] :
        referral_code = generate_referral_code(db)

    # 4. Create user record
    new_user = User(
        org_id=current_admin.org_id,
        full_name=data.full_name,
        email=email,
        password_hash=hash_password(data.password),
        phone_number=data.phone_number,
        location=data.location,
        role=data.designation,
        referral_code=referral_code
    )

    try:
        db.add(new_user)
        db.flush()

        # 5. Create professional details record
        new_professional = Professional(
            user_id=new_user.id,
            designation=data.designation,
            qualification=data.qualification,
            specialization=data.specialization,
            experience_years=data.experience_years,
            license_number=data.license_number
        )

        db.add(new_professional)

        # 6. Save both records together
        db.commit()
        db.refresh(new_user)
        db.refresh(new_professional)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email or license number already exists"
        )

    return {
        "message": "Professional created successfully",
        "user": {
            "id": str(new_user.id),
            "full_name": new_user.full_name,
            "email": new_user.email,
            "role": new_user.role
        },
        "professional": {
            "designation": new_professional.designation,
            "qualification": new_professional.qualification,
            "specialization": new_professional.specialization,
            "experience_years": new_professional.experience_years,
            "license_number": new_professional.license_number
        },
        "referral_code": new_user.referral_code
    }


@router.get("/professionals/{user_id}")
def get_professional_by_id(
    user_id: UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN"))
):
    professional = (
        db.query(Professional)
        .join(User, Professional.user_id == User.id)
        .filter(
            Professional.user_id == user_id,
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None),
            Professional.deleted_at.is_(None)
        )
        .first()
    )

    if not professional:
        raise HTTPException(
            status_code=404,
            detail="Professional not found"
        )

    return {
        "user_id": professional.user_id,
        "full_name": professional.user.full_name,
        "email": professional.user.email,
        "phone_number": professional.user.phone_number,
        "location": professional.user.location,
        "designation": professional.designation,
        "qualification": professional.qualification,
        "specialization": professional.specialization,
        "experience_years": professional.experience_years,
        "license_number": professional.license_number,
        "is_active": professional.user.is_active,
        "created_at": professional.created_at
    }




@router.put("/professionals/{user_id}")
def update_professional(
    user_id: UUID,
    data: ProfessionalUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN"))
):
    professional = (
        db.query(Professional)
        .join(User, Professional.user_id == User.id)
        .filter(
            Professional.user_id == user_id,
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None),
            Professional.deleted_at.is_(None)
        )
        .first()
    )

    if not professional:
        raise HTTPException(status_code=404, detail="Professional not found")

    user_fields = [
        "full_name", "email", "phone_number", "location"
    ]

    professional_fields = [
        "designation", "qualification", "specialization",
        "experience_years", "license_number"
    ]

    update_data = data.model_dump(exclude_unset=True)

    if "email" in update_data:
        existing_user = (
            db.query(User)
            .filter(
                User.email == update_data["email"],
                User.id != user_id
            )
            .first()
        )
        if existing_user:
            raise HTTPException(status_code=400, detail="Email already exists")

    if "license_number" in update_data and update_data["license_number"]:
        existing_license = (
            db.query(Professional)
            .filter(
                Professional.license_number == update_data["license_number"],
                Professional.user_id != user_id
            )
            .first()
        )
        if existing_license:
            raise HTTPException(status_code=400, detail="License number already exists")

    for field in user_fields:
        if field in update_data:
            setattr(professional.user, field, update_data[field])

    for field in professional_fields:
        if field in update_data:
            setattr(professional, field, update_data[field])

    try:
        db.commit()
        db.refresh(professional)
        db.refresh(professional.user)
    except Exception:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to update professional")

    return {"message": "Professional updated successfully"}


@router.patch("/professionals/{user_id}/status")
def update_professional_status(
    user_id: UUID,
    data: ProfessionalStatusUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN"))
):
    professional = (
        db.query(Professional)
        .join(User, Professional.user_id == User.id)
        .filter(
            Professional.user_id == user_id,
            User.org_id == current_admin.org_id,
            User.deleted_at.is_(None),
            Professional.deleted_at.is_(None)
        )
        .first()
    )

    if not professional:
        raise HTTPException(
            status_code=404,
            detail="Professional not found"
        )

    professional.user.is_active = data.is_active

    try:
        db.commit()
        db.refresh(professional.user)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update professional status"
        )

    return {
        "message": (
            "Professional activated successfully"
            if data.is_active
            else "Professional deactivated successfully"
        ),
        "user_id": str(user_id),
        "is_active": professional.user.is_active
    }


