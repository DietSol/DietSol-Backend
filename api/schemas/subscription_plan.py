from datetime import datetime
from decimal import Decimal, InvalidOperation
import re
from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# Module constants
ALLOWED_BILLING_INTERVALS: tuple[str, ...] = ("day", "week", "month", "year")
BillingInterval = Literal["day", "week", "month", "year"]
DEFAULT_CURRENCY = "INR"
DEFAULT_PAGE = 1
DEFAULT_LIMIT = 10
MAX_LIMIT = 100
MAX_TITLE_LENGTH = 150
MAX_SUBTITLE_LENGTH = 255
MAX_BENEFIT_LENGTH = 255
MAX_PRICE = Decimal("9999999999.99")
PRICE_QUANT = Decimal("0.01")
CURRENCY_REGEX = re.compile(r"^[A-Z]{3}$")


def _validate_price_decimal(value: Decimal, field_label: str) -> Decimal:
    if not value.is_finite():
        raise ValueError(f"{field_label} must be a valid decimal number.")
    if value < Decimal("0"):
        raise ValueError(f"{field_label} must be greater than or equal to 0.")
    if value > MAX_PRICE:
        raise ValueError(f"{field_label} exceeds the maximum allowed amount.")
    try:
        quantized = value.quantize(PRICE_QUANT)
    except InvalidOperation as exc:
        raise ValueError(f"{field_label} must be a valid decimal number.") from exc
    if value != quantized:
        raise ValueError(f"{field_label} can have at most 2 decimal places.")
    return quantized


def _clean_optional_text(
    value: Optional[str],
    field_label: str,
    max_length: Optional[int] = None,
) -> Optional[str]:
    if value is None:
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    if max_length is not None and len(cleaned) > max_length:
        raise ValueError(f"{field_label} must not exceed {max_length} characters.")
    return cleaned


def _validate_benefits_list(benefits: list[str]) -> list[str]:
    cleaned: list[str] = []
    for item in benefits:
        if not isinstance(item, str):
            raise ValueError("Each benefit must be a string.")
        trimmed = item.strip()
        if not trimmed:
            raise ValueError("Benefits cannot contain blank items.")
        if len(trimmed) > MAX_BENEFIT_LENGTH:
            raise ValueError(
                f"Each benefit must not exceed {MAX_BENEFIT_LENGTH} characters."
            )
        cleaned.append(trimmed)
    return cleaned


def _check_duplicate_variant_combos(
    variants: list["SubscriptionPlanVariantBase"],
) -> None:
    seen: set[tuple[str, int, str]] = set()
    for variant in variants:
        combo = (
            variant.billing_interval,
            variant.billing_interval_count,
            variant.currency,
        )
        if combo in seen:
            raise ValueError(
                "Duplicate billing variant combination: "
                f"{variant.billing_interval_count} {variant.billing_interval} ({variant.currency})."
            )
        seen.add(combo)


class SubscriptionPlanVariantBase(BaseModel):
    billing_interval: BillingInterval = Field(
        ...,
        description="Billing cycle unit: day, week, month, or year.",
    )
    billing_interval_count: int = Field(
        default=1,
        gt=0,
        description="Number of billing intervals per cycle (must be greater than 0).",
    )
    currency: str = Field(
        default=DEFAULT_CURRENCY,
        description="3-letter uppercase ISO currency code (e.g. INR, USD).",
    )
    original_price: Decimal = Field(
        ...,
        description="Original list price (non-negative, up to 2 decimal places).",
    )
    selling_price: Decimal = Field(
        ...,
        description="Selling price (non-negative, must not exceed original_price).",
    )
    is_featured: bool = False
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0)

    @field_validator("billing_interval", mode="before")
    @classmethod
    def validate_billing_interval(cls, value: object) -> object:
        if isinstance(value, str):
            cleaned = value.strip()
            if cleaned not in ALLOWED_BILLING_INTERVALS:
                raise ValueError(
                    "Billing interval must be one of: day, week, month, year."
                )
            return cleaned
        return value

    @field_validator("currency", mode="before")
    @classmethod
    def validate_currency(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError(
                "Currency must be a valid 3-letter uppercase code (e.g., INR, USD)."
            )
        cleaned = value.strip()
        if not CURRENCY_REGEX.match(cleaned):
            raise ValueError(
                "Currency must be a valid 3-letter uppercase code (e.g., INR, USD)."
            )
        return cleaned

    @field_validator("original_price")
    @classmethod
    def validate_original_price(cls, value: Decimal) -> Decimal:
        return _validate_price_decimal(value, "Original price")

    @field_validator("selling_price")
    @classmethod
    def validate_selling_price(cls, value: Decimal) -> Decimal:
        return _validate_price_decimal(value, "Selling price")

    @model_validator(mode="after")
    def validate_price_relationship(self) -> "SubscriptionPlanVariantBase":
        if self.selling_price > self.original_price:
            raise ValueError("Selling price cannot exceed original price.")
        return self


class SubscriptionPlanVariantCreate(SubscriptionPlanVariantBase):
    """Variant payload for creating a subscription plan (UUID generated on backend)."""


class SubscriptionPlanVariantUpdate(SubscriptionPlanVariantBase):
    """Variant payload for updating a subscription plan (supply id to update, omit to create)."""

    id: Optional[UUID] = Field(
        default=None,
        description="Existing variant UUID to update. Omit or pass null to create a new variant.",
    )


class SubscriptionPlanBase(BaseModel):
    title: str = Field(..., description="Subscription plan title (1-150 characters).")
    subtitle: Optional[str] = Field(
        default=None,
        description="Optional plan subtitle (max 255 characters).",
    )
    image_url: Optional[str] = Field(
        default=None,
        description="Optional image URL for the plan.",
    )
    benefits: list[str] = Field(
        default_factory=list,
        description="Ordered list of plan benefit strings.",
    )
    is_active: bool = True
    sort_order: int = Field(default=0, ge=0)

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: object) -> str:
        if not isinstance(value, str):
            raise ValueError("Title is required and cannot be blank.")
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Title is required and cannot be blank.")
        if len(cleaned) > MAX_TITLE_LENGTH:
            raise ValueError(f"Title must not exceed {MAX_TITLE_LENGTH} characters.")
        return cleaned

    @field_validator("subtitle", mode="before")
    @classmethod
    def validate_subtitle(cls, value: object) -> Optional[str]:
        if value is not None and not isinstance(value, str):
            raise ValueError("Subtitle must be a string.")
        return _clean_optional_text(value, "Subtitle", MAX_SUBTITLE_LENGTH)

    @field_validator("image_url", mode="before")
    @classmethod
    def validate_image_url(cls, value: object) -> Optional[str]:
        if value is not None and not isinstance(value, str):
            raise ValueError("Image URL must be a string.")
        return _clean_optional_text(value, "Image URL")

    @field_validator("benefits")
    @classmethod
    def validate_benefits(cls, value: list[str]) -> list[str]:
        return _validate_benefits_list(value)


class SubscriptionPlanCreate(SubscriptionPlanBase):
    variants: list[SubscriptionPlanVariantCreate] = Field(
        ...,
        description="One or more billing variants to create with the plan.",
    )

    @model_validator(mode="after")
    def validate_variants(self) -> "SubscriptionPlanCreate":
        if not self.variants:
            raise ValueError("At least one billing variant is required.")
        _check_duplicate_variant_combos(self.variants)
        return self


class SubscriptionPlanUpdate(SubscriptionPlanBase):
    variants: list[SubscriptionPlanVariantUpdate] = Field(
        ...,
        description="Complete intended variant collection for the plan (at least one required).",
    )

    @model_validator(mode="after")
    def validate_variants(self) -> "SubscriptionPlanUpdate":
        if not self.variants:
            raise ValueError("At least one billing variant is required.")
        seen_ids: set[UUID] = set()
        for variant in self.variants:
            if variant.id is not None:
                if variant.id in seen_ids:
                    raise ValueError(
                        f"Duplicate variant ID submitted in update request: {variant.id}."
                    )
                seen_ids.add(variant.id)
        _check_duplicate_variant_combos(self.variants)
        return self


class SubscriptionPlanStatusUpdate(BaseModel):
    is_active: bool = Field(
        ...,
        description="Target active status for the subscription plan.",
    )


class SubscriptionPlanVariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    subscription_plan_id: UUID
    billing_interval: BillingInterval
    billing_interval_count: int
    currency: str
    original_price: Decimal
    selling_price: Decimal
    is_featured: bool
    is_active: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime


class SubscriptionPlanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    subtitle: Optional[str]
    image_url: Optional[str]
    benefits: list[str]
    is_active: bool
    sort_order: int
    created_at: datetime
    updated_at: datetime
    variants: list[SubscriptionPlanVariantResponse]


class SubscriptionPlanListData(BaseModel):
    items: list[SubscriptionPlanResponse]
    total_count: int
    page: int
    limit: int
    total_pages: int


class SubscriptionPlanStatusData(BaseModel):
    id: UUID
    is_active: bool
    updated_at: datetime


class SubscriptionPlanDeleteData(BaseModel):
    id: UUID
    deleted_at: datetime


class SubscriptionPlanDetailEnvelope(BaseModel):
    success: bool = True
    message: str
    data: SubscriptionPlanResponse


class SubscriptionPlanListEnvelope(BaseModel):
    success: bool = True
    message: str
    data: SubscriptionPlanListData


class SubscriptionPlanStatusEnvelope(BaseModel):
    success: bool = True
    message: str
    data: SubscriptionPlanStatusData


class SubscriptionPlanDeleteEnvelope(BaseModel):
    success: bool = True
    message: str
    data: SubscriptionPlanDeleteData
