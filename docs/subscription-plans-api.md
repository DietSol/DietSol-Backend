# DIETSOL — Subscription Plans Admin API Documentation

---

## Base URL & Authentication

- **Base Path:** `/admin/subscription-plans`
- **Authentication:** Required on all endpoints via JWT Bearer token obtained from `POST /auth/login`.
- **Authorization:** Restricted to users with role `ADMIN`.

```http
Authorization: Bearer <access_token>
Content-Type: application/json
```

---

## Response Envelope Format

All endpoints in this module return a standardized JSON envelope.

### Success Envelope
```json
{
  "success": true,
  "message": "Request successful",
  "data": {}
}
```

### Error Envelope
```json
{
  "success": false,
  "message": "Human-readable error summary",
  "error": {
    "code": "ERROR_CODE",
    "details": null
  },
  "request_id": null
}
```

> **Note on monetary fields:** `original_price` and `selling_price` are validated as `Decimal` with up to 2 decimal places (`NUMERIC(12,2)`) and serialized as fixed 2-decimal strings (e.g. `"2999.00"`) in JSON responses to prevent floating-point rounding bugs. Requests accept either numbers (`2999` / `2999.50`) or decimal strings (`"2999.00"`).

---

## Endpoints Overview

| Method | Endpoint | Purpose | Success Code |
|---|---|---|---|
| `POST` | `/admin/subscription-plans` | Create plan with variants | `201 Created` |
| `GET` | `/admin/subscription-plans` | List plans with search, status filter & pagination | `200 OK` |
| `GET` | `/admin/subscription-plans/{id}` | Get full plan details with all non-deleted variants | `200 OK` |
| `PUT` | `/admin/subscription-plans/{id}` | Replace/update plan and its complete variant list | `200 OK` |
| `PATCH` | `/admin/subscription-plans/{id}/status` | Activate or deactivate a plan | `200 OK` |
| `DELETE` | `/admin/subscription-plans/{id}` | Soft-delete a plan and its non-deleted variants | `200 OK` |

> There are **no** separate endpoints to create, edit, or delete variants individually. Variants are always managed together with their parent plan via `POST` and `PUT`.

---

## 1. Create Subscription Plan

`POST /admin/subscription-plans`

Creates a subscription plan and all submitted billing variants in a single database transaction. If any variant fails validation or persistence, the entire operation is rolled back. Variant UUIDs are generated on the backend.

### Request Body

| Field | Type | Required | Constraints |
|---|---|---|---|
| `title` | `string` | Yes | Trimmed; non-blank; max 150 chars |
| `subtitle` | `string \| null` | No | Trimmed; blank becomes `null`; max 255 chars |
| `image_url` | `string \| null` | No | Trimmed; blank becomes `null` |
| `benefits` | `string[]` | No | Default `[]`; each item trimmed, non-blank, max 255 chars |
| `is_active` | `boolean` | No | Default `true` |
| `sort_order` | `integer` | No | Default `0`; `>= 0` |
| `variants` | `VariantCreate[]` | Yes | At least 1 variant; unique `(billing_interval, billing_interval_count, currency)` within the plan |

#### `VariantCreate` Object

| Field | Type | Required | Constraints |
|---|---|---|---|
| `billing_interval` | `string` | Yes | One of: `"day"`, `"week"`, `"month"`, `"year"` |
| `billing_interval_count` | `integer` | No | Default `1`; must be `> 0` |
| `currency` | `string` | No | Default `"INR"`; exactly 3 uppercase letters (`^[A-Z]{3}$`, e.g. `"INR"`, `"USD"`, `"EUR"`) |
| `original_price` | `number \| string` | Yes | `>= 0`, max 2 decimal places |
| `selling_price` | `number \| string` | Yes | `>= 0`, max 2 decimal places, `<= original_price` |
| `is_featured` | `boolean` | No | Default `false` |
| `is_active` | `boolean` | No | Default `true` |
| `sort_order` | `integer` | No | Default `0`; `>= 0` |

### Request Example
```json
{
  "title": "Weight Management Pro",
  "subtitle": "Personalized dietitian coaching and weekly reviews",
  "image_url": "https://cdn.dietsol.com/plans/weight-pro.png",
  "benefits": [
    "Weekly 1-on-1 dietitian consultation",
    "Customized meal plans",
    "Chat support"
  ],
  "is_active": true,
  "sort_order": 1,
  "variants": [
    {
      "billing_interval": "month",
      "billing_interval_count": 1,
      "currency": "INR",
      "original_price": "2499.00",
      "selling_price": "1999.00",
      "is_featured": false,
      "is_active": true,
      "sort_order": 1
    },
    {
      "billing_interval": "month",
      "billing_interval_count": 3,
      "currency": "INR",
      "original_price": "6999.00",
      "selling_price": "4999.00",
      "is_featured": true,
      "is_active": true,
      "sort_order": 2
    }
  ]
}
```

### Success Response (`201 Created`)
```json
{
  "success": true,
  "message": "Subscription plan created successfully",
  "data": {
    "id": "8f2e59f2-0b47-4a7e-9c83-94d8c6525a11",
    "title": "Weight Management Pro",
    "subtitle": "Personalized dietitian coaching and weekly reviews",
    "image_url": "https://cdn.dietsol.com/plans/weight-pro.png",
    "benefits": [
      "Weekly 1-on-1 dietitian consultation",
      "Customized meal plans",
      "Chat support"
    ],
    "is_active": true,
    "sort_order": 1,
    "created_at": "2027-01-02T06:30:00Z",
    "updated_at": "2027-01-02T06:30:00Z",
    "variants": [
      {
        "id": "3c1b2994-90b9-4e92-a3e8-1d4406f86111",
        "subscription_plan_id": "8f2e59f2-0b47-4a7e-9c83-94d8c6525a11",
        "billing_interval": "month",
        "billing_interval_count": 1,
        "currency": "INR",
        "original_price": "2499.00",
        "selling_price": "1999.00",
        "is_featured": false,
        "is_active": true,
        "sort_order": 1,
        "created_at": "2027-01-02T06:30:00Z",
        "updated_at": "2027-01-02T06:30:00Z"
      },
      {
        "id": "5f9c02d7-4f88-46c0-87e1-c21c97bf2222",
        "subscription_plan_id": "8f2e59f2-0b47-4a7e-9c83-94d8c6525a11",
        "billing_interval": "month",
        "billing_interval_count": 3,
        "currency": "INR",
        "original_price": "6999.00",
        "selling_price": "4999.00",
        "is_featured": true,
        "is_active": true,
        "sort_order": 2,
        "created_at": "2027-01-02T06:30:00Z",
        "updated_at": "2027-01-02T06:30:00Z"
      }
    ]
  }
}
```

---

## 2. List Subscription Plans

`GET /admin/subscription-plans`

Returns a paginated list of non-deleted subscription plans along with their **active** non-deleted variants.

### Query Parameters

| Parameter | Type | Default | Description |
|---|---|---|---|
| `search` | `string` | `null` | Case-insensitive partial match against `title` or `subtitle` |
| `page` | `integer` | `1` | 1-indexed page number (`>= 1`) |
| `limit` | `integer` | `10` | Page size (`1` to `100`) |
| `is_active` | `boolean` | `null` | Optional filter: `true` (active only) or `false` (inactive only) |

### Pagination & Sorting Behavior
- Soft-deleted plans (`deleted_at IS NOT NULL`) are always excluded.
- Plans are sorted by `sort_order ASC`, then `created_at DESC`, then `id ASC`.
- Variants inside each listed plan include only **active, non-deleted** variants (`is_active = true` and `deleted_at IS NULL`), sorted by `sort_order ASC`, then `created_at ASC`.
- `total_pages` is `ceil(total_count / limit)` (or `0` when `total_count` is `0`).
- Requesting a `page` past `total_pages` returns `items: []` with the accurate `total_count` and `total_pages`.

### Example Request
```http
GET /admin/subscription-plans?search=weight&is_active=true&page=1&limit=10
```

### Success Response (`200 OK`)
```json
{
  "success": true,
  "message": "Subscription plans retrieved successfully",
  "data": {
    "items": [
      {
        "id": "8f2e59f2-0b47-4a7e-9c83-94d8c6525a11",
        "title": "Weight Management Pro",
        "subtitle": "Personalized dietitian coaching and weekly reviews",
        "image_url": "https://cdn.dietsol.com/plans/weight-pro.png",
        "benefits": [
          "Weekly 1-on-1 dietitian consultation",
          "Customized meal plans",
          "Chat support"
        ],
        "is_active": true,
        "sort_order": 1,
        "created_at": "2027-01-02T06:30:00Z",
        "updated_at": "2027-01-02T06:30:00Z",
        "variants": [
          {
            "id": "3c1b2994-90b9-4e92-a3e8-1d4406f86111",
            "subscription_plan_id": "8f2e59f2-0b47-4a7e-9c83-94d8c6525a11",
            "billing_interval": "month",
            "billing_interval_count": 1,
            "currency": "INR",
            "original_price": "2499.00",
            "selling_price": "1999.00",
            "is_featured": false,
            "is_active": true,
            "sort_order": 1,
            "created_at": "2027-01-02T06:30:00Z",
            "updated_at": "2027-01-02T06:30:00Z"
          }
        ]
      }
    ],
    "total_count": 1,
    "page": 1,
    "limit": 10,
    "total_pages": 1
  }
}
```

---

## 3. Get Subscription Plan by ID

`GET /admin/subscription-plans/{id}`

Returns full details for a single non-deleted subscription plan, including **all non-deleted variants** (both `is_active: true` and `is_active: false`) so the edit screen can load the complete variant set.

### Path Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `id` | `UUID` | Yes | Subscription plan UUID |

### Success Response (`200 OK`)
Same structure as `POST /admin/subscription-plans` (`SubscriptionPlanDetailEnvelope`), with `"message": "Subscription plan retrieved successfully"`.

### Not Found / Deleted Response (`404 Not Found`)
```json
{
  "success": false,
  "message": "Subscription plan not found.",
  "error": {
    "code": "NOT_FOUND",
    "details": null
  },
  "request_id": null
}
```

---

## 4. Update Subscription Plan (Full Replace with Variants)

`PUT /admin/subscription-plans/{id}`

Updates plan details and its complete intended variant collection inside a single atomic transaction. Partial updates are not supported.

### Variant Handling Rules
1. **Update existing variant:** Include its `id` (UUID belonging to this non-deleted plan).
2. **Create new variant:** Omit `id` or pass `"id": null`. A new UUID is generated on the backend.
3. **Remove (soft-delete) variant:** Omit that existing variant from the `variants` array. Its `deleted_at` and `updated_at` timestamps are set automatically, freeing its billing combination for future active variants.
4. **Invalid variant IDs:** Passing a variant `id` that belongs to another plan, does not exist, or was previously soft-deleted fails with `400 Bad Request` (`INVALID_VARIANT_ID`).
5. **No duplicates:** Duplicate variant `id` values or duplicate `(billing_interval, billing_interval_count, currency)` combinations fail validation and roll back the entire update.
6. **Deleted plan protection:** Soft-deleted plans cannot be edited (`404 Not Found`).

### Request Example
```json
{
  "title": "Weight Management Pro+",
  "subtitle": "Updated coaching bundle",
  "image_url": "https://cdn.dietsol.com/plans/weight-pro-v2.png",
  "benefits": [
    "Weekly 1-on-1 dietitian consultation",
    "Customized meal plans",
    "24x7 chat support"
  ],
  "is_active": true,
  "sort_order": 1,
  "variants": [
    {
      "id": "3c1b2994-90b9-4e92-a3e8-1d4406f86111",
      "billing_interval": "month",
      "billing_interval_count": 1,
      "currency": "INR",
      "original_price": "2699.00",
      "selling_price": "2199.00",
      "is_featured": false,
      "is_active": true,
      "sort_order": 1
    },
    {
      "billing_interval": "year",
      "billing_interval_count": 1,
      "currency": "INR",
      "original_price": "24999.00",
      "selling_price": "17999.00",
      "is_featured": true,
      "is_active": true,
      "sort_order": 2
    }
  ]
}
```
*(In the example above, `3c1b2994-...` is updated in-place, the new yearly variant is created with a backend-generated UUID, and any previously existing variant omitted from the array is soft-deleted.)*

### Success Response (`200 OK`)
Returns the updated `SubscriptionPlanDetailEnvelope` with `"message": "Subscription plan updated successfully"` and all remaining non-deleted variants.

---

## 5. Activate / Deactivate Subscription Plan

`PATCH /admin/subscription-plans/{id}/status`

Toggles `is_active` on a non-deleted subscription plan. Does **not** modify the `is_active` status of its variants.

### Request Body
```json
{
  "is_active": false
}
```

### Success Response (`200 OK`)
```json
{
  "success": true,
  "message": "Subscription plan deactivated successfully",
  "data": {
    "id": "8f2e59f2-0b47-4a7e-9c83-94d8c6525a11",
    "is_active": false,
    "updated_at": "2027-01-02T06:45:00Z"
  }
}
```
*(When `is_active` is `true`, `message` is `"Subscription plan activated successfully"`.)*

---

## 6. Soft-Delete Subscription Plan

`DELETE /admin/subscription-plans/{id}`

Soft-deletes the subscription plan and all of its non-deleted variants in a single transaction.

### Soft-Delete Behavior
- Records are **never physically deleted** from `subscription_plans` or `subscription_plan_variants`.
- Sets `deleted_at` and `updated_at` on the plan and on all of its non-deleted variants.
- Preserves all database rows and pricing terms for any historical customer subscriptions referencing the plan or its variants.
- Soft-deleted plans and variants no longer appear in `GET` list/detail responses and cannot be edited or activated.
- Attempting to delete an already-deleted plan returns `409 Conflict` (`ALREADY_DELETED`).

### Success Response (`200 OK`)
```json
{
  "success": true,
  "message": "Subscription plan deleted successfully",
  "data": {
    "id": "8f2e59f2-0b47-4a7e-9c83-94d8c6525a11",
    "deleted_at": "2027-01-02T06:50:00Z"
  }
}
```

---

## Common Error Status Codes & Validation Messages

| Status Code | Error `code` | When It Occurs |
|---|---|---|
| `400 Bad Request` | `INVALID_VARIANT_ID` | A variant `id` in `PUT` does not belong to the plan or is already soft-deleted |
| `401 Unauthorized` | `UNAUTHORIZED` | Missing, invalid, or expired Bearer token |
| `403 Forbidden` | `FORBIDDEN` | Authenticated user does not have `ADMIN` role |
| `404 Not Found` | `NOT_FOUND` | Plan does not exist or has been soft-deleted (on `GET`, `PUT`, `PATCH`, or missing on `DELETE`) |
| `409 Conflict` | `ALREADY_DELETED` | Calling `DELETE` on a plan that is already soft-deleted |
| `409 Conflict` | `CONFLICT` / `DUPLICATE_VARIANT` | Duplicate billing combination conflict |
| `422 Unprocessable Entity` | `VALIDATION_ERROR` | Request body or query parameter validation failed |
| `500 Internal Server Error` | `DATABASE_ERROR` / `INTERNAL_SERVER_ERROR` | Unexpected server/database error (details hidden) |

### Validation Error Example (`422 Unprocessable Entity`)
```json
{
  "success": false,
  "message": "Validation failed. Please check the submitted fields.",
  "error": {
    "code": "VALIDATION_ERROR",
    "details": [
      {
        "field": "title",
        "message": "Title is required and cannot be blank."
      },
      {
        "field": "variants.0",
        "message": "Selling price cannot exceed original price."
      }
    ]
  },
  "request_id": null
}
```
