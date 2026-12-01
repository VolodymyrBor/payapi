# PayApi

The payment part of an online shop: a SQL schema for payments, added as migrations on top of the base shop schema, and an HTTP endpoint, `POST /api/payments`, that starts the payment for a cart.

Built with Python 3.15, Flask, SQLAlchemy 2 and PostgreSQL 18. The payment provider and the cart total service are mocked.

## Install

### 1. uv

The project is managed by [uv](https://docs.astral.sh/uv/), which also installs Python. Install it as the [official installation guide](https://docs.astral.sh/uv/getting-started/installation/) describes.

### 2. Python

The project needs Python 3.15 or newer.

```bash
uv python install 3.15
```

### 3. Packages

```bash
uv sync
```

This creates `.venv` with the app's packages and the dev group: pytest, ruff, pyrefly.

### 4. Configuration

The app reads its settings **only** from `.config.yaml` at the repository root. Environment variables and `.env` are deliberately not used. Both config files are git-ignored, so create them from the examples:

```bash
cp example.config.yaml .config.yaml                # running locally and the tests
cp example.config.docker.yaml .config.docker.yaml  # docker compose (database host `postgres`)
```

`injection_profiles: [mocked]` in the examples replaces the cart total service and the payment provider with their in-app mocks, since neither is part of this repository. Remove `mocked` to call the real services at `cart_total_service.base_url` and `payment_provider_service.base_url`.

## Run

### In Docker

```bash
docker compose up --build
```

This starts three services:

1. `postgres`: PostgreSQL 18, at `localhost:5432` (database, user and password `payapi`).
2. `migrations`: runs `alembic upgrade head` once PostgreSQL is healthy, then exits.
3. `payapi`: gunicorn serving the app at <http://localhost:8000>, started only if the migrations succeeded.

`.config.docker.yaml` must exist first; it is mounted into the containers as their `.config.yaml`.

### Locally

Start only the database in Docker, migrate it, then run the Flask development server:

```bash
docker compose up -d postgres
uv run alembic upgrade head
uv run runserver.py              # http://localhost:8000, host and port from .config.yaml
```

Gunicorn doesn't run on Windows, so locally the app runs on the Flask development server. The production server runs in Docker.

Check that it's up:

```bash
curl http://localhost:8000/api/health
# {"project": "PayApi", "status": "ok", "version": "0.1.0"}
```

## Migrations

Alembic, with its settings in `[tool.alembic]` of `pyproject.toml` and its scripts in `migrations/versions/`. The database URL comes from `.config.yaml`.

| Revision | What it does                                                                                       |
|----------|----------------------------------------------------------------------------------------------------|
| `0001`   | Runs the given base schema, `quick-start-sql-schema.sql`, as it is, with its sample data            |
| `0002`   | Adds `payments`, one live payment per cart, and one active cart per user                            |
| `0003`   | Adds `payment_items`: the snapshot of the cart a payment pays for                                   |
| `0004`   | Adds `payments.idempotency_key`, unique per cart                                                    |

```bash
uv run alembic upgrade head                                 # apply all migrations
uv run alembic downgrade -1                                 # revert the last one
uv run alembic current                                      # the database's revision
uv run alembic check                                        # fails if the ORM models and the migrations differ
uv run alembic revision --autogenerate -m "<message>"       # new migration from model changes; review it
```

## Tests and checks

The tests are split by the `postgres` mark:

- Tests **without** the mark need no database. They cover the plumbing: configuration, dependency injection, logging, HTTP clients, error answers, request validation.
- Tests **with** the mark connect to the PostgreSQL server from `.config.yaml`. They cover the tables, the payment flow and the endpoint. They run on their own database, `payapi_test` (the configured name + `_test`), which the test session creates again and migrates, so the app's data is never touched.

```bash
uv run pytest -m "not postgres"                              # 1. tests without PostgreSQL, nothing to start

docker compose up -d postgres
uv run pytest -m postgres                                    # 2. only the tests with PostgreSQL
uv run pytest                                                # 3. all tests

uv run pytest tests/api/test_payments.py                     # the endpoint
uv run pytest tests/modules/test_payment_concurrency.py::test_parallel_requests_charge_the_cart_once
uv run pytest --cov                                          # all tests with line and branch coverage, required 100%
```

A test is marked with `@pytest.mark.postgres` (or `pytestmark = pytest.mark.postgres` for a whole file). Tests that use the `shop` fixture are marked automatically. A test without the mark that connects to the database fails, with a message asking for the mark.

The tests always load the `mocked` profile, whatever `.config.yaml` says. Tests that commit create their own user, cart and card, and delete them afterwards, so one test never sees the rows of another.

```bash
uv run ruff check .              # lint (rules in pyproject.toml, line length 120)
uv run ruff check . --fix
uv run pyrefly check             # type check
```

## The endpoint

`POST /api/payments` pays for a user's cart with one of the user's cards.

### Request

```bash
curl -i -X POST http://localhost:8000/api/payments \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: 6f1d2c4e-8a3b-4f7e-9c2d-1b5a7e9f3c80' \
  -d '{
        "user_id": "11111111-1111-1111-1111-111111111111",
        "cart_id": "c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1",
        "payment_method_id": "11111111-2222-3333-4444-555555555555"
      }'
```

These ids are from the sample data: Alice, her active cart (1 × Blue Kettle 45.00 + 2 × Ceramic Mug 12.50 = 70.00 USD), and her default Visa card.

| Field / header      | Required | Meaning                                                                                       |
|---------------------|----------|-----------------------------------------------------------------------------------------------|
| `user_id`           | yes      | The user who pays (a stand-in for authentication)                                             |
| `cart_id`           | yes      | The cart the user confirmed. It must still be the user's `active` cart                        |
| `payment_method_id` | no       | The card to charge. When it is left out, the user's default card is used                      |
| `Idempotency-Key`   | no       | Makes the request safe to repeat: a repeat gets the payment the key started. At most 255 characters. It can also be sent as `idempotency_key` in the body; if both are sent, they must be the same |

### Response

**201 Created**: the card was charged and the cart is now `checked_out`.

**200 OK**: the same body, for a request repeated with the `Idempotency-Key` of a payment that is charged. Nothing was created or charged by the repeat.

```json
{
  "id": "b2937f03-b624-4362-91a0-f600b81b00ba",
  "cart_id": "c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1",
  "payment_method_id": "11111111-2222-3333-4444-555555555555",
  "amount": "70.00",
  "currency": "USD",
  "status": "succeeded",
  "idempotency_key": "6f1d2c4e-8a3b-4f7e-9c2d-1b5a7e9f3c80",
  "provider_payment_id": "mock_ch_b2937f03b624436291a0f600b81b00ba",
  "failure_reason": null,
  "created_at": "2026-11-30T19:16:04.545644Z",
  "updated_at": "2026-11-30T19:16:04.561449Z"
}
```

The amount is a string, so no precision is lost.

**402 Payment Required**: the card was declined. The body is the `failed` payment, and the cart stays `active`, so the user can pay with another card.

```json
{
  "id": "9c879535-a60c-4179-9df5-3db4c081c9fd",
  "cart_id": "c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1",
  "payment_method_id": "9097e283-b0b3-424b-8c9f-caeb9ad894f7",
  "amount": "70.00",
  "currency": "USD",
  "status": "failed",
  "idempotency_key": null,
  "provider_payment_id": "mock_ch_9c879535a60c41799df53db4c081c9fd",
  "failure_reason": "card_declined",
  "created_at": "2026-11-30T19:16:04.513952Z",
  "updated_at": "2026-11-30T19:16:04.535208Z"
}
```

**Errors** are answered as `{"detail": "<message>"}`:

| Status | When                                                                                                                  |
|--------|-----------------------------------------------------------------------------------------------------------------------|
| 400    | The body or the `Idempotency-Key` header is invalid (see below)                                                        |
| 404    | The cart or the card is not found, or is another user's                                                                |
| 409    | The cart is not active; it already has a pending or succeeded payment; or it changed while the total was calculated |
| 422    | The cart has no items; its total is not positive; the user has no default card; or the idempotency key was used with another card |
| 502    | The cart total service or the payment provider is unavailable. If the provider didn't answer, the payment stays `pending`: repeat the request with the same `Idempotency-Key` to charge it again |

```json
{"detail": "The cart is checked_out, not active"}
```

Errors of Flask itself (an unknown path, a wrong method, a body that is not JSON, an unexpected error) are answered as `{"detail": "<message>"}` too.

An `Idempotency-Key` header that is too long, or that differs from `idempotency_key` in the body, is answered **400** with `{"detail": "<message>"}`.

An invalid body is answered with **400** and the fields that failed validation:

```json
{
  "validation_error": {
    "body_params": [
      {"loc": ["user_id"], "msg": "Input should be a valid UUID, invalid character: found `n` at 0", "type": "uuid_parsing", "input": "not-a-uuid", "...": "..."},
      {"loc": ["cart_id"], "msg": "Field required", "type": "missing", "...": "..."}
    ]
  }
}
```

## External services

Both are reached over HTTP with `httpx`. Timeouts, network errors and `429`/`502`/`503`/`504` answers are retried with exponential backoff, as configured per endpoint in `.config.yaml`. Their APIs are assumed, since the brief doesn't describe them.

### Cart total service

The existing service that calculates how much to pay for a cart. Its `POST` only calculates, so it is safe to retry.

**Request** from PayApi:

```http
POST http://localhost:8001/carts/total
Content-Type: application/json

{"cart_id": "c1c1c1c1-c1c1-c1c1-c1c1-c1c1c1c1c1c1"}
```

**Response**:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"amount": "70.00", "currency": "USD"}
```

Any error answer, or an answer that doesn't match this shape, fails the payment with 502, and no payment is recorded.

**Mock** (`mocked` profile): sums `quantity × unit_price` of the cart items in the app, in the currency of the first item's product.

### Payment provider

Charges a card by its provider token. The payment's id is sent as the `Idempotency-Key`, so a retried charge can't charge the card twice. The card token is never logged.

**Request** from PayApi:

```http
POST http://localhost:8002/charges
Content-Type: application/json
Idempotency-Key: b2937f03-b624-4362-91a0-f600b81b00ba

{"token": "tok_test_alice_visa", "amount": "70.00", "currency": "USD"}
```

**Response**, charged:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id": "ch_3PqR8s2eZvKYlo2C", "status": "succeeded", "failure_reason": null}
```

**Response**, declined. A decline is a normal answer, not an error:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id": "ch_3PqR9a2eZvKYlo2D", "status": "declined", "failure_reason": "insufficient_funds"}
```

`id` is saved as the payment's `provider_payment_id`. An error answer or no answer means the outcome is unknown, so the payment stays `pending` and the endpoint answers 502.

**Mock** (`mocked` profile): the outcome is picked by the card token, so it can be chosen in tests and demos. The charge id is `mock_ch_<payment id>`, so charging the same payment again gives the same charge.

| Token contains | Outcome                                          |
|----------------|--------------------------------------------------|
| `declined`     | Declined with `card_declined`                    |
| `unavailable`  | No answer: `PaymentProviderError`, 502           |
| anything else  | Charged, e.g. the sample `tok_test_alice_visa`   |

## Assumptions

The brief leaves these open:

- **The client names the cart.** The request carries the `cart_id` the user confirmed, and only that cart is paid, and only while it is still the user's `active` cart. If the active cart changed meanwhile, the new cart is never charged by mistake.
- **One active cart per user.** The base schema describes this but doesn't enforce it, so migration `0002` adds a partial unique index on `carts (user_id) WHERE status = 'active'`.
- **Authentication is out of scope.** `user_id` in the body stands in for the authenticated user. The cart and the card must belong to that user. Someone else's cart or card is answered 404, like a missing one, so the response doesn't reveal that it exists.
- **A cart is charged at most once.** A partial unique index allows one `pending` or `succeeded` payment per cart, so parallel or repeated requests can't charge twice, even across processes. A `failed` payment doesn't count, so the user can retry after a decline.
- **The payment pays for a snapshot of the cart.** When the payment starts, the cart items are copied to `payment_items`, and that copy is the record of what was bought. The cart is never locked. If it changes while the total is calculated, the request is answered 409. So is a total that isn't the sum of `quantity × unit_price` of the copied items, which also catches a cart that changed and changed back meanwhile. This assumes the cart total service adds nothing to that sum (taxes, shipping, discounts). The cart endpoints, which are not part of this task, should refuse changes to a cart that is not `active`.
- **The pending payment is committed before the charge**, so a charge always has a record. If the provider doesn't answer, the payment stays `pending`. A request repeated with the same `Idempotency-Key` charges it again: the provider charges a payment id once, so the card is never charged twice. If that charge succeeds, the cart is checked out even if it was abandoned meanwhile, since it is paid. A pending payment that started without a key, or that the client never repeats, needs reconciling with the provider (webhooks or a periodic job), which is out of scope.
- **A declined card is answered 402 with the `failed` payment**, so the client gets both the outcome and the record.
- **Stock and orders are out of scope.** The payment doesn't change `stock_quantity`. Its items play the part of an order's lines.
- **The external APIs are assumed**: `POST /carts/total` and `POST /charges`, as shown above. Both are mocked by default.
