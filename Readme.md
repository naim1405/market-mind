# MarketMindAI

**An AI sales assistant and operations copilot for Bangladeshi Facebook shops (F-commerce).**

| | |
|---|---|
| **Git repo** | https://github.com/naim1405/market-mind |
| **Demo video (Google Drive)** | https://drive.google.com/file/d/1SzMBW39MjXgP3Nb84mS5taAQ7rdbG57k/view?usp=sharing |
| **Live API (Swagger)** | Offline: the server was shut down after grading. Run it locally with Docker (see [Setup](#setup)); Swagger is at `http://localhost:8000/docs`. |

---

## What it does

Thousands of Bangladeshi shops sell only through a Facebook page. The owner answers *"Price koto?"* in Messenger all day, keeps stock in a notebook or Excel, haggles on discounts, works out Inside/Outside Dhaka delivery charges and books parcels one by one.

MarketMindAI takes that work off the owner:

- **Answers customers on Messenger**, in their own language (English, Bangla or Banglish). It finds products in the live catalogue, sends product photos, quotes prices with the right delivery charge, and confirms orders.
- **Bargains without losing money.** The owner sets a hidden floor price per product. The assistant accepts offers above it and counters offers below it, and never reveals the floor.
- **Answers policy questions from the shop's own knowledge (RAG):** delivery, returns, sizing, payment. When the answer isn't there, it says so instead of guessing.
- **Gives the owner a dashboard** for products, orders, delivery charges, shop knowledge, courier booking and a daily overview.
- **Works from the owner's AI app over MCP** (Claude Desktop, Cursor and others): check low stock, see today's orders, update a status or book a courier by chatting.

## Who it is for

| Role | Who | How they use it |
|---|---|---|
| **Shop owner** (`shop_owner`) | Small and mid-sized F-commerce sellers and their page moderators | Log in to the dashboard, connect Facebook pages, manage products, orders and knowledge. They are the admin of their own shop's data. |
| **Customer** | People buying from the shop's Facebook page | Message the page on Messenger. They never log in. |
| **Platform admin** (`platform_admin`) | The MarketMindAI team | Manage shops and subscriptions |

**About "domain writes are admin only":** every write to shop data (products, orders, knowledge, delivery) needs a logged-in `shop_owner` who owns that page. A shop owner is the admin of their own shop. Customers can't write anything, and one owner can't read or change another owner's shop.

## Business model

- **Monthly subscription per Facebook page.** _TODO: set plan names and prices (BDT)._
- **One-time setup fee** for loading the catalogue and policies for the shop (optional).
- A **free trial** lets the owner test the assistant on their own page before going live.

**Why a shop would pay:** today the owner, or a paid moderator, replies to every message by hand, often until midnight. Slow replies lose sales, and unchecked discounts lose margin. MarketMindAI replies instantly at any hour, never sells below the floor price, keeps stock and orders in one place instead of a notebook, and books couriers in bulk.

---

## Tech stack

- **Backend:** Python 3.12, FastAPI, Pydantic, `uv`
- **Database:** PostgreSQL 17 + `pgvector`, async SQLAlchemy, Alembic
- **AI:** LangChain chat model (Google Gemini by default) with database-backed tool calling. RAG uses hybrid vector and keyword search. Embeddings come from a local EmbeddingGemma (TEI) container, or the Google embedding API.
- **Background jobs:** taskiq + Redis (Messenger replies, knowledge indexing, webhook subscription)
- **MCP:** official `mcp` Python SDK, streamable HTTP at `/mcp` and stdio
- **Auth:** JWT access and refresh tokens, Argon2 password hashing, roles stored in the database
- **Frontend:** Next.js + shadcn/ui, typed API client generated from OpenAPI
- **Deploy:** Docker and Docker Compose, Render

## Project structure

```
backend/
  app/
    api/v1/            # mounts every module router under /api/v1
    core/              # settings (pydantic-settings), security, custom errors + global handlers
    db/                # async session, all_models, seed.py
    integrations/
      llm/             # chat model, system prompt, agent loop, customer tools
      embeddings/      # local TEI client or Google embedder
      courier/         # courier client interface + mock courier
    mcp/               # MCP server: tools, resources, prompts, stdio entry (__main__)
    modules/<feature>/ # controllers, services, repositories, schemas, models, dependencies
    workers/           # taskiq broker + tasks
  alembic/             # migrations
  tests/
frontend/              # Next.js dashboard
```

Every feature module follows the same layers. The **controller** handles only HTTP. The **service** holds the logic. The **repository** runs the queries. Each layer is injected with `Depends`.

---

## Setup

### 1. Clone

```bash
git clone https://github.com/naim1405/market-mind.git
```

```bash
cd market-mind/backend
```

### 2. Configure `.env`

```bash
cp .env.example .env
```

Fill in at least these:

| Setting | What |
|---|---|
| `DB_PASSWORD` | Any password; Docker creates the database with it |
| `JWT_SECRET`, `JWT_REFRESH_SECRET` | Random strings of at least 32 characters, e.g. from `openssl rand -hex 32` |
| `AI_API_KEY` | Google AI Studio API key (`AI_PROVIDER`/`AI_MODEL` pick the model) |
| `META_APP_ID`, `META_APP_SECRET`, `META_APP_CONFIG_ID`, `META_WEBHOOK_TOKEN` | Facebook app settings. Required, but placeholder values are fine for the demo page. Real values are needed only to connect a real page. |
| `CLOUDINARY_*` | Product image upload. Required, but placeholder values are fine if you don't upload images. |

The app refuses to start if a required secret is missing, or if a JWT secret is shorter than 32 characters.

### 3. Run with Docker

```bash
docker compose up --build
```

This starts:

- **api**, on http://localhost:8000. It runs `alembic upgrade head` on start, then serves the app.
- **worker**, which runs the taskiq jobs.
- **db**, PostgreSQL with `pgvector`. The `vector` extension is created on first start.
- **redis**
- **embedder**, a local EmbeddingGemma text-embeddings server.

Swagger is at **http://localhost:8000/docs**.

### 4. Migrations

The api container applies them on every start. To run them by hand:

```bash
docker compose exec api alembic upgrade head
```

### 5. Seed demo data

```bash
docker compose exec api python -m app.db.seed
```

The seed creates a demo shop owner and a demo clothing shop page:

- products with floor prices
- delivery charges
- shop knowledge (shop info, delivery, returns, privacy, FAQs)
- customers, chats and orders

It's safe to re-run. Log in with `SEED_DEMO_EMAIL` / `SEED_DEMO_PASSWORD` from `.env`.

### 6. Ingest knowledge (RAG)

A knowledge entry is ingested whenever it's created or updated. The text is split into chunks, each chunk is embedded, and the chunks are stored in the `knowledge_chunks` table (a `vector(768)` column). There are two ways to ingest:

- **Seed:** step 5 ingests the demo shop's policies.
- **API:** `POST /api/v1/pages/{page_id}/knowledge/` (see the example below). The dashboard's "Shop info & policies" screen uses the same endpoint.

If `EMBEDDINGS_URL` is empty, the Google embedding API is used instead of the local container, for small servers. Don't mix the two models in one database; their vectors aren't comparable.

### Run without Docker (development)

You need PostgreSQL with `pgvector` and Redis running locally.

```bash
uv sync
```

```bash
uv run alembic upgrade head
```

```bash
uv run python -m app.db.seed
```

```bash
uv run fastapi dev app/main.py
```

```bash
uv run taskiq worker app.workers.broker:broker app.workers.tasks
```

Frontend:

```bash
cd ../frontend && cp .env.example .env.local && npm install && npm run dev
```

The dashboard opens at http://localhost:3000.

### Tests

```bash
uv run pytest
```

---

## API

All endpoints are under `/api/v1`. Everything except register and login needs `Authorization: Bearer <access_token>`.

| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me`, `POST /auth/refresh`, `POST /auth/logout`, `GET /auth/facebook` (connect pages) |
| Pages | `GET /me/pages/`, `PATCH /pages/{page_id}` (go live), `GET /pages/{page_id}/setup`, `GET /pages/{page_id}/overview` |
| Products | `POST` / `GET /pages/{page_id}/products/` (filters: `keyword`, `category`, `in_stock`, `max_stock`), `GET` / `PATCH` / `DELETE /pages/{page_id}/products/{product_id}`, CSV import |
| Orders | `POST` / `GET /pages/{page_id}/orders/` (filters: `q`, `status`, `customer_id`), `GET` / `PATCH .../orders/{order_id}`, `POST .../orders/bulk-status`, `POST .../orders/book` (courier), `POST .../orders/sync-courier` |
| Knowledge (RAG) | `POST` / `GET /pages/{page_id}/knowledge/`, `GET .../knowledge/search?q=`, `GET` / `PATCH` / `DELETE .../knowledge/{entry_id}` |
| Delivery | `GET` / `PUT /pages/{page_id}/delivery/` |
| Chat | `POST /pages/{page_id}/test-chat` (multi-turn chat with the assistant) |
| MCP tokens | `POST` / `GET /pages/{page_id}/mcp-tokens/`, `DELETE .../mcp-tokens/{token_id}` |
| Messenger | `GET` / `POST /facebook/webhook/` (called by Meta) |

The examples below use `http://localhost:8000`. Set two shell variables from the responses: `TOKEN` from login, and `PAGE` from `GET /me/pages/`.

### Register and login

```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email": "owner@example.com", "password": "a-strong-password", "name": "Rahim"}'
```

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "demo@example.com", "password": "demo-password"}'
# → {"access_token": "eyJ...", "token_type": "bearer"}
```

A wrong email and a wrong password return the same `401`. Access tokens expire after `ACCESS_TOKEN_MINUTES`.

```bash
curl http://localhost:8000/api/v1/auth/me -H "Authorization: Bearer $TOKEN"
```

```bash
curl http://localhost:8000/api/v1/me/pages/ -H "Authorization: Bearer $TOKEN"
```

### CRUD: products

```bash
# create → 201 (a duplicate SKU on the same page → 409)
curl -X POST http://localhost:8000/api/v1/pages/$PAGE/products/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"sku": "PJ-EID-01", "name": "Eid Premium Panjabi", "category": "Panjabi",
       "description": "Cotton silk, sizes M to XXL", "selling_price": 2450,
       "min_floor_price": 2100, "stock_qty": 20}'
```

```bash
# list with search and filters
curl "http://localhost:8000/api/v1/pages/$PAGE/products/?keyword=panjabi&in_stock=true" \
  -H "Authorization: Bearer $TOKEN"
```

```bash
# get one, update, delete
curl http://localhost:8000/api/v1/pages/$PAGE/products/$PRODUCT -H "Authorization: Bearer $TOKEN"
```

```bash
curl -X PATCH http://localhost:8000/api/v1/pages/$PAGE/products/$PRODUCT \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"stock_qty": 15}'
```

```bash
curl -X DELETE http://localhost:8000/api/v1/pages/$PAGE/products/$PRODUCT -H "Authorization: Bearer $TOKEN"
```

### Knowledge (RAG ingest and search)

```bash
curl -X POST http://localhost:8000/api/v1/pages/$PAGE/knowledge/ \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"type": "return_policy", "title": "Return policy",
       "content": "Exchange within 3 days if the tag is intact. No cash refunds."}'
```

```bash
curl "http://localhost:8000/api/v1/pages/$PAGE/knowledge/search?q=can I return a kurti" \
  -H "Authorization: Bearer $TOKEN"
```

`type` is one of `shop_info`, `shipping_policy`, `return_policy`, `privacy_policy` or `faq`. A page has at most one of each policy.

### Chat (multi-turn, with tools and RAG)

`test-chat` runs the same assistant customers reach on Messenger. Send the earlier turns in `messages`, oldest first, with role `user` (customer) or `model` (assistant). Nothing is saved: the conversation runs in a transaction that's rolled back. The response holds the reply, plus each tool call the model made.

```bash
curl -X POST http://localhost:8000/api/v1/pages/$PAGE/test-chat \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"messages": [
        {"role": "user", "content": "Eid panjabi ache? dam koto?"},
        {"role": "model", "content": "Eid Premium Panjabi: ৳2,450\nSize M theke XXL porjonto ache."},
        {"role": "user", "content": "2000 e deben? Ar return policy ki?"}
      ]}'
```

```json
{
  "reply": "...",
  "steps": [
    {"tool": "evaluate_offer", "args": {"...": "..."}, "result": {"...": "..."}},
    {"tool": "search_knowledge_base", "args": {"query": "return policy"}, "result": ["..."]}
  ]
}
```

The model's tools, all backed by the database:

| Tool | Does |
|---|---|
| `search_page_products` | Finds products in the catalogue |
| `get_product_details` | Full details for one product |
| `send_product_photos` | Sends a product's photos |
| `evaluate_offer` | Checks an offer against the floor price |
| `quote_order` | Prices an order with delivery |
| `confirm_order` | Places the order |
| `get_my_orders` | The customer's orders and tracking |
| `search_knowledge_base` | RAG over the shop's knowledge |

---

## MCP server

The MCP server gives the shop owner their shop in any MCP client. It uses the same services and database as the API.

| Type | Items |
|---|---|
| **Tools** | `owner_search_products`, `list_low_stock_products`, `list_orders`, `get_order`, `get_sales_summary`, `get_customer_conversation`, `update_order_status`, `update_product`, `book_with_courier`, `check_courier_status` |
| **Resources** | `products://low-stock`, `reports://sales-summary`, `orders://{order_id}` |
| **Prompts** | `daily_briefing`, `restock_plan` |

Get a token from **Settings → Connect an AI app (MCP)** in the dashboard, or from `POST /api/v1/pages/{page_id}/mcp-tokens/`. Each token is tied to one page.

**HTTP:** `http://localhost:8000/mcp/` with `Authorization: Bearer mm_...`

```json
{
  "mcpServers": {
    "market-mind": {
      "url": "http://localhost:8000/mcp/",
      "headers": { "Authorization": "Bearer mm_..." }
    }
  }
}
```

**stdio:** run from `backend/`.

```json
{
  "mcpServers": {
    "market-mind": {
      "command": "uv",
      "args": ["run", "--directory", "/path/to/market-mind/backend", "python", "-m", "app.mcp"],
      "env": { "MARKET_MIND_TOKEN": "mm_..." }
    }
  }
}
```

To try it without a client:

```bash
npx @modelcontextprotocol/inspector
```

---

## How the data flows

1. **API:** client → controller (`/api/v1`) → `Depends` (DB session, current user, role and page ownership) → service → repository → Postgres → Pydantic response.
2. **Chat + tools:** Messenger webhook (or `test-chat`) → worker task → `WebhookService` → `app/integrations/llm/agent.py`. The model decides whether to call a tool. The tool runs a service, which runs a repository. The result goes back to the model, which writes the answer, and the answer is sent on Messenger.
3. **RAG:** a knowledge entry is chunked, embedded and stored in pgvector. A question is embedded, and similar chunks are fetched by vector plus keyword search with rank fusion. The model answers from those chunks, or says the shop hasn't shared that information.
4. **MCP:** client → `/mcp` or stdio → token check (the page) → tool, resource or prompt → the same services → database.
5. **Auth:**
   - Register hashes the password with Argon2.
   - Login issues a JWT access token with an expiry, plus a refresh cookie.
   - Each request decodes the token, loads the user, and reads the role from the database.
   - Page ownership is checked for every `/pages/{page_id}` route.

## Errors

Custom errors (`NotFoundError`, `ConflictError`, unauthorized, forbidden) go through global handlers and come back as `{"detail": ...}` with the right status code:

| Status | When |
|---|---|
| 201 | Created |
| 404 | Missing |
| 409 | Duplicate |
| 401 | Bad or expired token |
| 403 | Wrong role, or another owner's page |
| 422 | Bad input |

No stack traces or raw database errors reach the client.
