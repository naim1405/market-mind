# MarketMindAI — F-Commerce Order, Margin & Courier Copilot

## 1. Project Introduction

**What it is:**  
MarketMindAI is an AI-powered operations and sales copilot built specifically for Bangladeshi **F-commerce** (Facebook & Instagram) shops handling high volumes of customer DMs and courier deliveries.

**Who it is for (roles):**
- **Shop owner**: owners and moderators of small-to-mid-sized online shops in Bangladesh. They register, connect their Facebook pages, and run the shop from the Market Mind dashboard. Today they handle product questions, bargaining, stock, order entry and courier booking by hand across Messenger, Excel and courier portals.
- **Customer**: people buying from a shop's Facebook page. They only ever talk to the shop on Messenger (and in post comments); they never log in to Market Mind.
- **Platform admin**: the Market Mind team. Manages shops, subscriptions and support from an admin console.

**The problem it solves:**  
F-commerce sellers lose hours every day replying to *"Price please?"*, negotiating discounts manually, double-checking stock so they don't oversell, calculating Inside/Outside Dhaka delivery charges, booking parcels one by one, and answering *"Where is my parcel?"* messages. Moderators also accidentally give discounts below cost when bargaining quickly, and cash-on-delivery orders refused at the door cost them two delivery fees.

**What our product does:**  
MarketMindAI automates the core F-commerce workflow in one place:
- Replies to customers on Messenger, identifies products, checks real-time stock, and handles **margin-safe bargaining** against hidden merchant floor prices.
- Confirms orders, deducts stock, calculates zone-based delivery totals, books courier parcels with tracking IDs, and answers parcel status queries.
- Answers delivery, return, sizing, and care questions accurately from the shop's policy knowledge base, and hands the chat to the shop owner's Meta inbox when it can't help.
- Gives the shop owner a dashboard (and an **MCP-powered operations interface**) to set up the assistant, handle handoffs, manage orders, stock and courier dispatch.

**Business model (Sellability):**  
Monthly B2B SaaS subscription (e.g., ৳1,500–৳3,000/month per Facebook page depending on order volume), managed by the platform admin, replacing manual Excel tracking and repetitive moderator work while protecting profit margins.

> **Evaluation targets:** **A. Project Idea & Originality (10 marks)** & **E. Sellable Project (8 marks)**

---

## 2. Feature List & Evaluation Mapping

### Feature 1: Accounts, Roles & Page Connection
- Shop-owner registration and login with email and password (`/api/v1/auth/register`, `/login`), secure password hashing, short-lived JWT access tokens and rotating httpOnly refresh cookies.
- Shop owners connect their Facebook pages after logging in; the OAuth state is signed and bound to the browser, and the callback never issues tokens.
- Two database-backed account roles: **`platform_admin`** and **`shop_owner`**. Customers are not accounts; they are identified per page by their Messenger ID.
- Shop data (catalog, pricing/margin settings, orders, knowledge) is restricted to the owner of that page; subscription and shop management is restricted to `platform_admin`. Invalid credentials return one uniform error without leaking details.
- **Targets:**
  - **B10** — Authentication & Authorization (7 marks)
  - **B5** — Error Handling & Status Codes (3 marks)
  - **E** — Realistic roles (part of 8 marks)

---

### Feature 2: Product Catalog & Hidden Margin Guardrails
- Full CRUD API for shop products with search and filtering (by keyword, category, and in-stock availability).
- Realistic Bangladeshi F-commerce product fields: SKU, product name, category, public `selling_price`, merchant-only `min_floor_price`, `max_discount_pct`, and live `stock_qty`.
- Pre-populated with realistic sample products (not `test1`/`test2`), managed through database migrations and a seed script.
- **Targets:**
  - **B3** — Database, Migrations & Seeding (5 marks)
  - **B4** — Domain API with full CRUD & filtering (4 marks)
  - **B10** — Owner-only domain writes (part of 7 marks)
  - **E** — Realistic data fields & ready-to-show demo (part of 8 marks)

---

### Feature 3: Multi-Turn AI Assistant (Customer & Shop-Owner Modes)
- LLM agent with multi-turn conversation history and direct tool calling.
- **Customer mode (Messenger):** Helps customers check stock, negotiate prices, confirm orders, ask shop policies, and track parcels. Runs from the Messenger webhook; customers never use the web app.
- **Shop-owner mode (dashboard):**
  - *Test the assistant*: an in-app chat where the owner talks to their assistant as a customer would (dry run: nothing reaches Messenger, no real orders), with a "why it answered that" view.
  - *Owner tools*: operational questions (e.g., *"How is stock?"*, *"Any pending dispatches?"*) answered with seller-only tools.
- Guided by a strict system prompt defining the agent's boundaries—keeping responses helpful, concise, and bound to verified store data (never guessing stock or leaking hidden floor prices).
- **Targets:**
  - **B6** — LLM Chat with integration layer, system prompt & multi-turn (6 marks)
  - **A** — Differentiates from a generic "shopping chatbot" via seller margin & courier ops focus (10 marks)

---

### Feature 4: Smart Product Lookup & Margin-Safe Bargaining (DB Tools)
- **Inventory & Price Tool:** Identifies the product mentioned in a customer message and fetches real-time stock and selling price from PostgreSQL.
- **Bargain Evaluation Tool:** When a customer proposes a price or asks for a discount, compares the offer against the product's hidden `min_floor_price` and `max_discount_pct` in the database, returning an accept, smart counter-offer, or polite decline—without exposing the floor price.
- **Targets:**
  - **B7** — Tool Calling with real DB-backed tools (7 marks)
  - **A** — Unique domain twist for F-commerce (10 marks)
  - **E** — Saves money & prevents under-margin sales (part of 8 marks)

---

### Feature 5: Order Confirmation, Courier Booking & Parcel Tracking (DB Tools)
- **Order & Parcel Booking Tool:** Confirms an order at the agreed price, checks and deducts stock, applies the page's Inside Dhaka / Sub Dhaka / Outside Dhaka delivery charges, creates an order + parcel record, and returns a tracking ID (built around a clean courier adapter pattern).
- **Parcel Tracking Tool:** Extracts a tracking ID from a customer message and returns live parcel status (`booked`, `in_transit`, `delivered`, `returned`), courier name, and order summary.
- **Targets:**
  - **B7** — Tool Calling with real DB-backed tools (7 marks)
  - **B3** — Multi-table relational workflow (`users`, `products`, `orders`, `parcels`) (5 marks)
  - **E** — Directly replaces manual Excel + courier portal entry (part of 8 marks)

---

### Feature 6: Shop Policy, Delivery & Sizing Knowledge Base (RAG)
- Shop owners write shop info, FAQs and policies (delivery, returns, payment, privacy) in the dashboard; entries are chunked and embedded into `pgvector`.
- Hybrid retrieval (vector similarity + Postgres full-text, merged by reciprocal rank fusion) so exact words like sizes match as well as meaning.
- Answers customer policy questions strictly from retrieved chunks.
- Honest fallback: when nothing relevant is found, the assistant says it will check with the shop and hands the chat to the owner (Feature 10) instead of guessing.
- **Targets:**
  - **B8** — RAG with `pgvector`, ingest pipeline, grounded answers & honest fallback (8 marks)

---

### Feature 7: Seller Operations MCP Server
- Exposes store operations to external AI clients (e.g., Claude Desktop, Cursor, MCP Inspector) over both **HTTP (`/mcp`)** and **`stdio`**, reusing the app's core services and database:
  - **Tools (2+):** Book/dispatch parcel for a confirmed order, check low-stock SKUs below a threshold, look up parcel status.
  - **Resource (1):** Live feed of confirmed orders awaiting courier dispatch.
  - **Prompt (1):** Daily shop ops & low-stock briefing prompt for the shop owner.
- **Targets:**
  - **B9** — MCP Server (8 marks)

---

### Feature 8: Clean Web Frontend
- A dashboard for shop owners covering the full journey:
  - **Onboarding:** register, connect a Facebook page, setup checklist (products, shop info & policies, delivery charges, test the assistant), go live.
  - **Daily use:** overview ("needs you" first, then today's numbers), orders, products, knowledge, handoffs, settings (assistant on/off, pages, delivery charges, account).
  - **Test the assistant:** the in-app AI chat that demos customer conversations, bargaining, ordering and policy Q&A end to end.
- A separate admin area for platform admins (Feature 11).
- **Targets:**
  - **C5** — UI Frontend (4 marks)
  - **C1 & C3** — Overview & Live Demo readiness (part of 15-mark Video section)
  - **E** — Ready to show end-to-end (part of 8 marks)

---

### Feature 9: Clean Architecture, Error Handling, Docker & Documentation
- Clean modular, layered backend structure with dependency injection, strict environment validation (refuses startup on missing secrets), and standardized HTTP error responses (no leaked tracebacks or raw DB errors).
- One-command **Docker Compose** setup launching the backend, PostgreSQL (`pgvector`), and embedding service.
- Clear README with setup commands, sample requests, live Swagger link (`/docs`), demo video link, and tidy commit history.
- **Targets:**
  - **B1** — Project Setup (3 marks)
  - **B2** — Layered Module Structure (4 marks)
  - **B5** — Error Handling & Status Codes (3 marks)
  - **B11** — Docker & Docker Compose (5 marks)
  - **D** — README & Git Hygiene (7 marks)
  - **C2 & C4** — Clear DataFlow & Code Walkthrough (part of 15-mark Video section)

---

### Feature 10: Handoffs to the Shop Owner's Meta Inbox
- The assistant hands a chat to the shop owner when a customer insists on a price below the floor, asks something the knowledge base can't answer, wants a person, or gives an unclear address.
- Uses Messenger's Handover Protocol: the chat moves to Meta's Page Inbox (where Meta already shows the customer's details), the assistant stays quiet, and the owner replies there.
- The dashboard lists handoffs with the reason, recent messages and what the assistant was doing (cart, offers), with "Reply in Meta inbox" and "Give back to AI". Chats return to the assistant automatically after a timeout.
- Message history is shown read-only, in context (handoffs, order detail, customer), never as a second inbox.
- **Targets:**
  - **A** — Realistic human-in-the-loop design (part of 10 marks)
  - **E** — Fits how shops already work in Meta Business Suite (part of 8 marks)

---

### Feature 11: Platform Admin Console
- For the Market Mind team: list shop owners and their pages, usage (chats, orders), plans and subscription status (trial, active, past due, cancelled).
- Record payments (manual bKash / bank first), suspend or resume a shop (the assistant stops replying while suspended), keep support notes per shop owner.
- Shop owners see their own plan and payment history in the dashboard.
- **Targets:**
  - **B10** — Role-based access for `platform_admin` (part of 7 marks)
  - **E** — Real SaaS operations behind the business model (part of 8 marks)

---

## 3. Planned Standout Features

Beyond the core product, these target the problems Bangladeshi f-commerce shops lose the most money and time on. Wireframes exist for each; the implementation plan is in [todo.md](todo.md).

| # | Feature | What it does | Why it matters |
| :--- | :--- | :--- | :--- |
| **S1** | Return-risk check & advance payment | When an order is quoted, checks the customer's phone against the shop's own history and courier delivery records. For high-risk customers the assistant asks for the delivery charge in advance (bKash / Nagad). | Refused cash-on-delivery parcels are the biggest loss for f-commerce shops. |
| **S2** | One-click courier booking | Select orders → book with Steadfast, Pathao or RedX in one go; tracking IDs saved, statuses synced automatically, and the assistant answers "where is my parcel" with live status. | Replaces booking parcels one by one in courier portals. |
| **S3** | Learn from handoffs | Questions the assistant couldn't answer are grouped into suggestions ("asked 6 times this week"); one click opens a prefilled answer that goes straight into the knowledge base. | The assistant gets visibly better every week. |
| **S4** | Reply to post comments | Answers "price?" / "inbox" comments with a private Messenger reply (product already known from the post) plus a short public reply; live-sale mode for busy posts. | Most f-commerce sales start in comments, especially during live sales. |
| **S5** | Find products from photos | Customers send a screenshot of a post; the assistant matches it to the shop's product photos, or offers 2–3 options when unsure. | Customers rarely know product names; they send pictures. |
| **S6** | Follow up on unconfirmed orders | One polite reminder for quotes the customer didn't confirm, sent inside Messenger's 24-hour window; recovered sales shown on the dashboard. | Directly recovers lost orders, with a visible ৳ number. |
| **S7** | Missed-demand insights | Weekly view of what customers asked for and couldn't get (out of stock, sizes not carried, products not sold), each with one fixing action. | Turns chat logs into restocking decisions. |

> Meta's limits on private replies and the 24-hour messaging window, and which couriers expose delivery history, need to be confirmed before building S1, S4 and S6.

---

## 4. Quick Rubric Coverage Summary (100 Marks)

| Rubric Area | Marks | Covered By |
| :--- | :---: | :--- |
| **A.** Project idea & originality | 10 | Margin-guard bargaining, Meta-inbox handoffs, return-risk checks: an F-commerce copilot, not a generic chatbot |
| **B1–B5.** Setup, Structure, DB, CRUD API, Errors | 19 | Modular FastAPI + Postgres/Alembic + Product/Order/Parcel APIs |
| **B6–B7.** Multi-turn LLM Chat + DB Tools | 13 | Messenger assistant + in-app test chat; Stock, Bargain, Order/Parcel & Tracking tools |
| **B8.** RAG (`pgvector`) | 8 | Hybrid search over shop policies + honest fallback via handoff |
| **B9.** MCP Server (`/mcp` + `stdio`) | 8 | Seller ops tools, pending-dispatch resource, daily brief prompt |
| **B10–B11.** Auth & Docker | 12 | JWT + refresh rotation + `platform_admin`/`shop_owner` roles + page ownership checks + full Compose stack |
| **C1–C5.** Video & UI Frontend | 15 | Shop-owner dashboard (onboarding → daily use) + clear demo & walkthrough |
| **D.** README & Git hygiene | 7 | Clean incremental commits + full setup/demo README |
| **E.** Sellable project | 8 | Clear BD F-commerce buyer, SaaS subscriptions run from the admin console, realistic data & workflow |
| **Total** | **100** | **100% Covered** |
