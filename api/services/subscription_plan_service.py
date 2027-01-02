from collections import defaultdict
from datetime import datetime, timezone
import math
from typing import Optional, Sequence
import uuid
from uuid import UUID

from fastapi import status
from sqlalchemy import func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.core.handle_exceptions import AppException
from api.models.subscription_plan import SubscriptionPlan, SubscriptionPlanVariant
from api.schemas.subscription_plan import (
    ALLOWED_BILLING_INTERVALS,
    CURRENCY_REGEX,
    SubscriptionPlanCreate,
    SubscriptionPlanDeleteData,
    SubscriptionPlanListData,
    SubscriptionPlanResponse,
    SubscriptionPlanStatusData,
    SubscriptionPlanStatusUpdate,
    SubscriptionPlanUpdate,
    SubscriptionPlanVariantBase,
    SubscriptionPlanVariantResponse,
)


def _variant_combo(
    billing_interval: str,
    billing_interval_count: int,
    currency: str,
) -> tuple[str, int, str]:
    return (billing_interval, billing_interval_count, currency)


def _escape_ilike(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _validate_plan_business_rules(
    title: str,
    variants: Sequence[SubscriptionPlanVariantBase],
) -> None:
    if not title or not title.strip():
        raise AppException(
            message="Title is required and cannot be blank.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
        )
    if not variants:
        raise AppException(
            message="At least one billing variant is required.",
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            code="VALIDATION_ERROR",
        )

    seen_combos: set[tuple[str, int, str]] = set()
    for variant in variants:
        if variant.billing_interval not in ALLOWED_BILLING_INTERVALS:
            raise AppException(
                message="Billing interval must be one of: day, week, month, year.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="VALIDATION_ERROR",
            )
        if variant.billing_interval_count <= 0:
            raise AppException(
                message="Billing interval count must be greater than zero.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="VALIDATION_ERROR",
            )
        if not CURRENCY_REGEX.match(variant.currency):
            raise AppException(
                message="Currency must be a valid 3-letter uppercase code (e.g., INR, USD).",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="VALIDATION_ERROR",
            )
        if variant.original_price < 0 or variant.selling_price < 0:
            raise AppException(
                message="Prices must be non-negative.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="VALIDATION_ERROR",
            )
        if variant.selling_price > variant.original_price:
            raise AppException(
                message="Selling price cannot exceed original price.",
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                code="VALIDATION_ERROR",
            )

        combo = _variant_combo(
            variant.billing_interval,
            variant.billing_interval_count,
            variant.currency,
        )
        if combo in seen_combos:
            raise AppException(
                message=(
                    "Duplicate billing variant combination: "
                    f"{variant.billing_interval_count} {variant.billing_interval} ({variant.currency})."
                ),
                status_code=status.HTTP_409_CONFLICT,
                code="DUPLICATE_VARIANT",
            )
        seen_combos.add(combo)


def _serialize_plan(
    plan: SubscriptionPlan,
    variants: Sequence[SubscriptionPlanVariant],
) -> SubscriptionPlanResponse:
    return SubscriptionPlanResponse(
        id=plan.id,
        title=plan.title,
        subtitle=plan.subtitle,
        image_url=plan.image_url,
        benefits=list(plan.benefits or []),
        is_active=plan.is_active,
        sort_order=plan.sort_order,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
        variants=[
            SubscriptionPlanVariantResponse.model_validate(variant)
            for variant in variants
        ],
    )


def _fetch_plan_variants(
    db: Session,
    plan_id: UUID,
    only_active: bool = False,
) -> list[SubscriptionPlanVariant]:
    conditions = [
        SubscriptionPlanVariant.subscription_plan_id == plan_id,
        SubscriptionPlanVariant.deleted_at.is_(None),
    ]
    if only_active:
        conditions.append(SubscriptionPlanVariant.is_active.is_(True))

    stmt = (
        select(SubscriptionPlanVariant)
        .where(*conditions)
        .order_by(
            SubscriptionPlanVariant.sort_order.asc(),
            SubscriptionPlanVariant.created_at.asc(),
            SubscriptionPlanVariant.id.asc(),
        )
    )
    return list(db.scalars(stmt).all())


def create_subscription_plan(
    db: Session,
    payload: SubscriptionPlanCreate,
) -> SubscriptionPlanResponse:
    _validate_plan_business_rules(payload.title, payload.variants)

    now = datetime.now(timezone.utc)
    plan = SubscriptionPlan(
        id=uuid.uuid4(),
        title=payload.title,
        subtitle=payload.subtitle,
        image_url=payload.image_url,
        benefits=list(payload.benefits),
        is_active=payload.is_active,
        sort_order=payload.sort_order,
        created_at=now,
        updated_at=now,
    )

    variant_rows = [
        SubscriptionPlanVariant(
            id=uuid.uuid4(),
            subscription_plan_id=plan.id,
            billing_interval=variant.billing_interval,
            billing_interval_count=variant.billing_interval_count,
            currency=variant.currency,
            original_price=variant.original_price,
            selling_price=variant.selling_price,
            is_featured=variant.is_featured,
            is_active=variant.is_active,
            sort_order=variant.sort_order,
            created_at=now,
            updated_at=now,
        )
        for variant in payload.variants
    ]

    try:
        db.add(plan)
        db.flush()
        db.add_all(variant_rows)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppException(
            message="Could not create subscription plan due to duplicate or invalid variant data.",
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
        ) from exc
    except Exception:
        db.rollback()
        raise

    db.refresh(plan)
    variants = _fetch_plan_variants(db, plan.id, only_active=False)
    return _serialize_plan(plan, variants)


def list_subscription_plans(
    db: Session,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 10,
    is_active: Optional[bool] = None,
) -> SubscriptionPlanListData:
    filters = [SubscriptionPlan.deleted_at.is_(None)]

    if is_active is not None:
        filters.append(SubscriptionPlan.is_active.is_(is_active))

    if search is not None:
        cleaned_search = search.strip()
        if cleaned_search:
            pattern = f"%{_escape_ilike(cleaned_search)}%"
            filters.append(
                or_(
                    SubscriptionPlan.title.ilike(pattern, escape="\\"),
                    SubscriptionPlan.subtitle.ilike(pattern, escape="\\"),
                )
            )

    total_count = int(
        db.scalar(select(func.count(SubscriptionPlan.id)).where(*filters)) or 0
    )
    total_pages = math.ceil(total_count / limit) if total_count > 0 else 0

    plans = list(
        db.scalars(
            select(SubscriptionPlan)
            .where(*filters)
            .order_by(
                SubscriptionPlan.sort_order.asc(),
                SubscriptionPlan.created_at.desc(),
                SubscriptionPlan.id.asc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
        ).all()
    )

    variants_by_plan: dict[UUID, list[SubscriptionPlanVariant]] = defaultdict(list)
    if plans:
        plan_ids = [plan.id for plan in plans]
        active_variants = db.scalars(
            select(SubscriptionPlanVariant)
            .where(
                SubscriptionPlanVariant.subscription_plan_id.in_(plan_ids),
                SubscriptionPlanVariant.deleted_at.is_(None),
                SubscriptionPlanVariant.is_active.is_(True),
            )
            .order_by(
                SubscriptionPlanVariant.sort_order.asc(),
                SubscriptionPlanVariant.created_at.asc(),
                SubscriptionPlanVariant.id.asc(),
            )
        ).all()
        for variant in active_variants:
            variants_by_plan[variant.subscription_plan_id].append(variant)

    items = [
        _serialize_plan(plan, variants_by_plan.get(plan.id, []))
        for plan in plans
    ]

    return SubscriptionPlanListData(
        items=items,
        total_count=total_count,
        page=page,
        limit=limit,
        total_pages=total_pages,
    )


def get_subscription_plan_by_id(
    db: Session,
    plan_id: UUID,
) -> SubscriptionPlanResponse:
    plan = db.scalar(
        select(SubscriptionPlan).where(
            SubscriptionPlan.id == plan_id,
            SubscriptionPlan.deleted_at.is_(None),
        )
    )
    if not plan:
        raise AppException(
            message="Subscription plan not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
        )

    variants = _fetch_plan_variants(db, plan.id, only_active=False)
    return _serialize_plan(plan, variants)


def update_subscription_plan(
    db: Session,
    plan_id: UUID,
    payload: SubscriptionPlanUpdate,
) -> SubscriptionPlanResponse:
    _validate_plan_business_rules(payload.title, payload.variants)

    plan = db.scalar(
        select(SubscriptionPlan)
        .where(
            SubscriptionPlan.id == plan_id,
            SubscriptionPlan.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if not plan:
        raise AppException(
            message="Subscription plan not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
        )

    existing_variants = list(
        db.scalars(
            select(SubscriptionPlanVariant)
            .where(
                SubscriptionPlanVariant.subscription_plan_id == plan.id,
                SubscriptionPlanVariant.deleted_at.is_(None),
            )
            .with_for_update()
        ).all()
    )
    existing_by_id = {variant.id: variant for variant in existing_variants}

    submitted_ids: set[UUID] = set()
    for item in payload.variants:
        if item.id is not None:
            if item.id in submitted_ids:
                raise AppException(
                    message=f"Duplicate variant ID submitted: {item.id}.",
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    code="VALIDATION_ERROR",
                )
            if item.id not in existing_by_id:
                raise AppException(
                    message=(
                        f"Variant ID '{item.id}' does not belong to this "
                        "subscription plan or has been deleted."
                    ),
                    status_code=status.HTTP_400_BAD_REQUEST,
                    code="INVALID_VARIANT_ID",
                )
            submitted_ids.add(item.id)

    now = datetime.now(timezone.utc)
    omitted_variants = [
        variant for variant in existing_variants if variant.id not in submitted_ids
    ]
    variants_to_update = [item for item in payload.variants if item.id is not None]
    variants_to_create = [item for item in payload.variants if item.id is None]

    # Detect billing-combo swaps among existing variants being updated in-place
    existing_combos_by_id = {
        variant.id: _variant_combo(
            variant.billing_interval,
            variant.billing_interval_count,
            variant.currency,
        )
        for variant in existing_variants
        if variant.id in submitted_ids
    }
    target_combos = {
        _variant_combo(
            item.billing_interval,
            item.billing_interval_count,
            item.currency,
        )
        for item in variants_to_update
    }
    needs_temp_release = any(
        existing_combos_by_id[item.id]
        != _variant_combo(
            item.billing_interval,
            item.billing_interval_count,
            item.currency,
        )
        and _variant_combo(
            item.billing_interval,
            item.billing_interval_count,
            item.currency,
        )
        in existing_combos_by_id.values()
        for item in variants_to_update
        if item.id is not None
    )

    try:
        # 1. Soft-delete omitted variants first to release partial unique index slots.
        if omitted_variants:
            for variant in omitted_variants:
                variant.deleted_at = now
                variant.updated_at = now
            db.flush()

        # 2. Temporarily release active unique-index slots if two existing variants swap combos.
        if needs_temp_release and target_combos:
            for item in variants_to_update:
                if item.id is not None:
                    existing_by_id[item.id].deleted_at = now
            db.flush()

        # 3. Update retained variants in place.
        for item in variants_to_update:
            assert item.id is not None
            db_variant = existing_by_id[item.id]
            db_variant.billing_interval = item.billing_interval
            db_variant.billing_interval_count = item.billing_interval_count
            db_variant.currency = item.currency
            db_variant.original_price = item.original_price
            db_variant.selling_price = item.selling_price
            db_variant.is_featured = item.is_featured
            db_variant.is_active = item.is_active
            db_variant.sort_order = item.sort_order
            db_variant.deleted_at = None
            db_variant.updated_at = now

        if variants_to_update:
            db.flush()

        # 4. Insert newly added variants with backend-generated UUIDs.
        if variants_to_create:
            new_rows = [
                SubscriptionPlanVariant(
                    id=uuid.uuid4(),
                    subscription_plan_id=plan.id,
                    billing_interval=item.billing_interval,
                    billing_interval_count=item.billing_interval_count,
                    currency=item.currency,
                    original_price=item.original_price,
                    selling_price=item.selling_price,
                    is_featured=item.is_featured,
                    is_active=item.is_active,
                    sort_order=item.sort_order,
                    created_at=now,
                    updated_at=now,
                )
                for item in variants_to_create
            ]
            db.add_all(new_rows)

        # 5. Update plan attributes.
        plan.title = payload.title
        plan.subtitle = payload.subtitle
        plan.image_url = payload.image_url
        plan.benefits = list(payload.benefits)
        plan.is_active = payload.is_active
        plan.sort_order = payload.sort_order
        plan.updated_at = now

        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppException(
            message="Could not update subscription plan due to duplicate or invalid variant data.",
            status_code=status.HTTP_409_CONFLICT,
            code="CONFLICT",
        ) from exc
    except Exception:
        db.rollback()
        raise

    db.refresh(plan)
    variants = _fetch_plan_variants(db, plan.id, only_active=False)
    return _serialize_plan(plan, variants)


def update_subscription_plan_status(
    db: Session,
    plan_id: UUID,
    payload: SubscriptionPlanStatusUpdate,
) -> SubscriptionPlanStatusData:
    plan = db.scalar(
        select(SubscriptionPlan)
        .where(
            SubscriptionPlan.id == plan_id,
            SubscriptionPlan.deleted_at.is_(None),
        )
        .with_for_update()
    )
    if not plan:
        raise AppException(
            message="Subscription plan not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
        )

    now = datetime.now(timezone.utc)
    plan.is_active = payload.is_active
    plan.updated_at = now

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    db.refresh(plan)
    return SubscriptionPlanStatusData(
        id=plan.id,
        is_active=plan.is_active,
        updated_at=plan.updated_at,
    )


def delete_subscription_plan(
    db: Session,
    plan_id: UUID,
) -> SubscriptionPlanDeleteData:
    plan = db.scalar(
        select(SubscriptionPlan)
        .where(SubscriptionPlan.id == plan_id)
        .with_for_update()
    )
    if not plan:
        raise AppException(
            message="Subscription plan not found.",
            status_code=status.HTTP_404_NOT_FOUND,
            code="NOT_FOUND",
        )

    if plan.deleted_at is not None:
        raise AppException(
            message="Subscription plan has already been deleted.",
            status_code=status.HTTP_409_CONFLICT,
            code="ALREADY_DELETED",
        )

    now = datetime.now(timezone.utc)
    try:
        # Soft-delete only (never physically delete) so historical subscription
        # references and their commercial terms remain intact.
        plan.deleted_at = now
        plan.updated_at = now

        db.execute(
            update(SubscriptionPlanVariant)
            .where(
                SubscriptionPlanVariant.subscription_plan_id == plan.id,
                SubscriptionPlanVariant.deleted_at.is_(None),
            )
            .values(deleted_at=now, updated_at=now)
        )
        db.commit()
    except Exception:
        db.rollback()
        raise

    return SubscriptionPlanDeleteData(id=plan.id, deleted_at=now)
