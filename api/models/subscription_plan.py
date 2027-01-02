import uuid

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from api.core.database import Base


class SubscriptionPlan(Base):
    __tablename__ = "subscription_plans"
    __table_args__ = (
        Index(
            "ix_subscription_plans_active_sort",
            "sort_order",
            "created_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(150), nullable=False)
    subtitle = Column(String(255), nullable=True)
    image_url = Column(Text, nullable=True)
    benefits = Column(
        JSONB,
        nullable=False,
        default=list,
        server_default=text("'[]'::jsonb"),
    )
    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    sort_order = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    variants = relationship(
        "SubscriptionPlanVariant",
        back_populates="subscription_plan",
        order_by="SubscriptionPlanVariant.sort_order, SubscriptionPlanVariant.created_at",
    )


class SubscriptionPlanVariant(Base):
    __tablename__ = "subscription_plan_variants"
    __table_args__ = (
        CheckConstraint(
            "billing_interval IN ('day', 'week', 'month', 'year')",
            name="chk_subscription_plan_variants_billing_interval",
        ),
        CheckConstraint(
            "billing_interval_count > 0",
            name="chk_subscription_plan_variants_billing_interval_count",
        ),
        CheckConstraint(
            "original_price >= 0 AND selling_price >= 0",
            name="chk_subscription_plan_variants_prices_non_negative",
        ),
        CheckConstraint(
            "selling_price <= original_price",
            name="chk_subscription_plan_variants_selling_lte_original",
        ),
        CheckConstraint(
            "currency ~ '^[A-Z]{3}$'",
            name="chk_subscription_plan_variants_currency_format",
        ),
        Index(
            "uq_subscription_plan_variants_active_combo",
            "subscription_plan_id",
            "billing_interval",
            "billing_interval_count",
            "currency",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
        Index(
            "ix_subscription_plan_variants_plan_active",
            "subscription_plan_id",
            "sort_order",
            "created_at",
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    subscription_plan_id = Column(
        UUID(as_uuid=True),
        ForeignKey("subscription_plans.id"),
        nullable=False,
    )
    billing_interval = Column(String(20), nullable=False)
    billing_interval_count = Column(
        Integer,
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    currency = Column(
        String(3),
        nullable=False,
        default="INR",
        server_default=text("'INR'"),
    )
    original_price = Column(Numeric(12, 2), nullable=False)
    selling_price = Column(Numeric(12, 2), nullable=False)
    is_featured = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    is_active = Column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    sort_order = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    deleted_at = Column(DateTime(timezone=True), nullable=True)

    subscription_plan = relationship(
        "SubscriptionPlan",
        back_populates="variants",
    )
