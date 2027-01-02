from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from api.core.database import get_db
from api.core.handle_exceptions import success_response
from api.core.permissions import require_roles
from api.models.user import User
from api.schemas.subscription_plan import (
    DEFAULT_LIMIT,
    DEFAULT_PAGE,
    MAX_LIMIT,
    SubscriptionPlanCreate,
    SubscriptionPlanDeleteEnvelope,
    SubscriptionPlanDetailEnvelope,
    SubscriptionPlanListEnvelope,
    SubscriptionPlanStatusEnvelope,
    SubscriptionPlanStatusUpdate,
    SubscriptionPlanUpdate,
)
from api.services import subscription_plan_service

router = APIRouter(
    prefix="/admin/subscription-plans",
    tags=["Admin - Subscription Plans"],
)


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=SubscriptionPlanDetailEnvelope,
    summary="Create a subscription plan with billing variants",
)
def create_subscription_plan(
    payload: SubscriptionPlanCreate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN")),
):
    plan = subscription_plan_service.create_subscription_plan(db, payload)
    return success_response(
        data=plan,
        message="Subscription plan created successfully",
    )


@router.get(
    "",
    response_model=SubscriptionPlanListEnvelope,
    summary="List subscription plans with search, filtering, and pagination",
)
def list_subscription_plans(
    search: Optional[str] = Query(
        default=None,
        description="Search plans by title or subtitle (case-insensitive).",
    ),
    page: int = Query(
        default=DEFAULT_PAGE,
        ge=1,
        description="Page number (1-indexed).",
    ),
    limit: int = Query(
        default=DEFAULT_LIMIT,
        ge=1,
        le=MAX_LIMIT,
        description=f"Number of plans per page (1-{MAX_LIMIT}).",
    ),
    is_active: Optional[bool] = Query(
        default=None,
        description="Filter plans by active status (true/false).",
    ),
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN")),
):
    result = subscription_plan_service.list_subscription_plans(
        db=db,
        search=search,
        page=page,
        limit=limit,
        is_active=is_active,
    )
    return success_response(
        data=result,
        message="Subscription plans retrieved successfully",
    )


@router.get(
    "/{id}",
    response_model=SubscriptionPlanDetailEnvelope,
    summary="Get subscription plan details with all non-deleted variants",
)
def get_subscription_plan(
    id: UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN")),
):
    plan = subscription_plan_service.get_subscription_plan_by_id(db, id)
    return success_response(
        data=plan,
        message="Subscription plan retrieved successfully",
    )


@router.put(
    "/{id}",
    response_model=SubscriptionPlanDetailEnvelope,
    summary="Update a subscription plan and its complete variant collection",
)
def update_subscription_plan(
    id: UUID,
    payload: SubscriptionPlanUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN")),
):
    plan = subscription_plan_service.update_subscription_plan(db, id, payload)
    return success_response(
        data=plan,
        message="Subscription plan updated successfully",
    )


@router.patch(
    "/{id}/status",
    response_model=SubscriptionPlanStatusEnvelope,
    summary="Activate or deactivate a subscription plan",
)
def update_subscription_plan_status(
    id: UUID,
    payload: SubscriptionPlanStatusUpdate,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN")),
):
    result = subscription_plan_service.update_subscription_plan_status(db, id, payload)
    action_msg = (
        "Subscription plan activated successfully"
        if result.is_active
        else "Subscription plan deactivated successfully"
    )
    return success_response(
        data=result,
        message=action_msg,
    )


@router.delete(
    "/{id}",
    response_model=SubscriptionPlanDeleteEnvelope,
    summary="Soft-delete a subscription plan and its active variants",
)
def delete_subscription_plan(
    id: UUID,
    db: Session = Depends(get_db),
    current_admin: User = Depends(require_roles("ADMIN")),
):
    result = subscription_plan_service.delete_subscription_plan(db, id)
    return success_response(
        data=result,
        message="Subscription plan deleted successfully",
    )
