# MarketMindAI: Implementation Todo

Roles used throughout:
- **Platform admin**: the Market Mind team. Manages shops, subscriptions and support.
- **Shop owner**: registers, connects Facebook pages, runs the shop from the dashboard.
- **Customer**: buys from a shop's Facebook page over Messenger. Never logs in.

Wireframes for every screen below live on the design canvas (not in the repo).
Items are in suggested build order. `[x]` = done.

---

## 0. Foundations

### Backend
- [x] Email + password register / login, refresh-token rotation, logout
- [x] Facebook page connect for a logged-in shop owner (no tokens from the callback)
- [x] Products, orders, customers, messages, knowledge CRUD
- [x] RAG: chunking, embeddings, hybrid search, `search_knowledge_base` agent tool
- [x] Alembic migrations: `users.password_hash`, drop `knowledge_entries.always_include`
- [x] `users.role` column: `platform_admin` | `shop_owner` (customers stay in `customers`)
- [x] Role checks: dashboard endpoints need `shop_owner` + page ownership; `PlatformAdminDep` ready for admin endpoints
- [ ] A way to create the first platform admin (CLI command or set `users.role` by hand)
- [x] Mock `kiq` in the test `client` fixture so tests don't need Redis

### Frontend
- [x] Next.js + shadcn app, typed API client (openapi-fetch), token refresh
- [x] Login, register, protected dashboard layout
- [x] App shell: sidebar, page switcher, last-used page, placeholder screens for each section
- [x] Assistant on/off indicator in the sidebar
- [x] Shared empty, loading and error states for lists (`components/list-states.tsx`)

---

## 1. Onboarding: connect a page

### Backend
- [x] `GET /auth/facebook` → dialog URL + signed state cookie; callback links pages
- [x] Move webhook subscription in the callback to a taskiq task
- [x] Exchange the login token for a long-lived user token, so page tokens never expire
- [ ] Disconnect page endpoint (unsubscribe webhook, keep or delete data: decide)
- [ ] Detect expired Facebook page tokens and expose `needs_reconnect` on pages

### Frontend
- [x] First-run screen: permissions explained, "Continue with Facebook", cancelled notice (`?facebook=denied`)
- [x] Disabled (not hidden) nav until a page is connected

---

## 2. Setup checklist and go live

### Backend
- [x] Per-page setup progress (products > 0, required knowledge topics, delivery charges set, tested): `GET /pages/{id}/setup`; required topics are shop info, shipping and return policy; "tested" reads `pages.tested_at`, which the test-chat endpoint should set
- [x] Per-page `assistant_enabled` flag; webhook skips replying when off (`PATCH /pages/{id}`, refuses to go live until setup is ready)
- [x] Per-page delivery charges + delivery times (replace hardcoded `DELIVERY_CHARGES`): `delivery_rates` table, `GET/PUT /pages/{id}/delivery`
- [x] Optional free-delivery threshold (`pages.free_delivery_min_total`)
- [x] Test-chat endpoint: `POST /pages/{id}/test-chat`, dry run in a rolled-back savepoint, returns the reply plus the tool steps, sets `pages.tested_at`; needs the required setup steps done
- [x] Product image upload + storage (signed direct upload to Cloudinary)
- [x] Product CSV import: `GET /products/import-template`, `POST /products/import?dry_run=`; upsert by SKU (blank cells keep the old value), all or nothing, images optional (`|`-separated urls)

### Frontend
- [x] Setup checklist replacing the overview until live; "Go live" disabled until required steps are done
- [x] Add/edit product form with the live "assistant can go down to ৳X" preview
- [x] Shop info & policies: topic list mapped to knowledge types, editor, "Try a question" (uses `/knowledge/search`)
- [x] Delivery charges form with order-total preview
- [x] Test-the-assistant screen with "why it answered that" panel
- [x] Go-live screen: recap, one switch (handoff rules wait for section 7; it says "reply from your Meta inbox" for now)
- [x] Products list + CSV import screen; assistant on/off switch in Settings

---

## 3. Daily overview

### Backend
- [x] `GET /pages/{id}/overview`: today's orders, sales and chats answered, plus unbooked orders and low stock ("today" in Asia/Dhaka)
- [ ] Handoffs in the overview: count today and open handoffs in "needs you" (after section 7)

### Frontend
- [x] Overview: "Needs you" first, numbers second (each links to its list), latest orders

---

## 4. Orders

### Backend
- [x] Search orders by name, phone or order number (`?q=`), several statuses at once (`?status=a&status=b`)
- [x] Bulk status update: `POST /orders/bulk-status`, per-order results, booking stays one at a time (needs a tracking id)
- [ ] Link an order to its conversation (customer + time window)

### Frontend
- [x] Orders list with work-based tabs (To book · On the way · Delivered · Returned/cancelled)
- [x] Orders search (all statuses), bulk select with per-order results, load more
- [x] Order detail: progress tracker, status actions (booking asks for the tracking id), items with agreed price, address, "Copy for courier"
- [ ] Order detail: the conversation behind the order (placeholder card for now)

---

## 5. Products

### Backend
- [x] Low-stock and out-of-stock filters (`?in_stock=true&max_stock=5`, `?in_stock=false`); keyword also matches SKU
- [x] Quick stock update: the existing PATCH takes `{"stock_qty": n}` alone (tested)

### Frontend
- [x] Products list with inline stock edit, out-of-stock filter, floor price shown to the owner
- [x] Low-stock filter, search by name or SKU, "AI can go to" price, load more

---

## 7. Handoffs to the Meta inbox

### Backend
- [ ] Messenger Handover Protocol: `pass_thread_control` to Page Inbox with reason, `take_thread_control` to give back
- [ ] Handoffs table: reason, status (with owner / back with AI / expired), timestamps
- [ ] Agent tool or rules that trigger a handoff (below floor price, no answer, wants a person, bad address)
- [ ] Subscribe to standby events + message echoes; store owner replies sent from Meta
- [ ] Auto-return to the assistant after a timeout (per-page setting)
- [ ] Handoffs list / detail API with the cart and offer context

### Frontend
- [ ] Handoffs list with tabs, reason, last messages, "Reply in Meta inbox ↗", "Give back to AI"
- [ ] Handoff detail: read-only history with handoff marker, "what the assistant was doing" panel

---

## 8. Settings

### Backend
- [ ] Handoff timeout setting
- [ ] Account update + change password

### Frontend
- [x] Settings: assistant switch, delivery charges, pages list + connect another
- [ ] Settings: reconnect / disconnect a page, account (placeholders until the backend exists)

---

## F1. Return-risk check and advance payment

### Backend
- [ ] Risk service: own order history by phone + courier delivery-history lookups (check which couriers allow it)
- [ ] Run the check when the agent quotes an order; store risk level + reasons on the order
- [ ] Per-page rule: ask for the delivery charge in advance below X% delivery rate or after a refusal
- [ ] Agent behaviour: request advance (bKash / Nagad) for high-risk orders; order status "waiting for advance"
- [ ] Endpoint to mark an advance as received / confirm without advance

### Frontend
- [ ] Risk badge column in the orders list
- [ ] Risk panel on order detail with sources, the assistant's advance request, and actions
- [ ] Rule editor in Settings

## F2. One-click courier booking

### Backend
- [x] Courier client interface (`app/integrations/courier/client.py`) + a mock courier; swap in `dependencies.get_courier_client()`
- [ ] Real couriers: Steadfast, Pathao, RedX clients next to `mock.py`
- [ ] Per-page courier choice and credentials (stored encrypted), with the first real courier
- [x] No parcels table: tracking id, courier and COD (`total_amount`) live on the order
- [x] Bulk booking endpoint with per-order success / failure (`POST /pages/{id}/orders/book`)
- [x] Status sync on request (`POST /pages/{id}/orders/sync-courier`) → order status, walks through a skipped "in transit"
- [ ] Scheduled sync (taskiq) or courier webhooks
- [ ] Agent tracking tool uses live courier status (owner's AI side: call the shipping service's sync first)

### Frontend
- [x] Booking side panel over the orders list: COD total, rider note, per-order results; failed stay selected
- [x] "Check courier status" on the On the way tab; order detail books through the courier
- [ ] Courier choice and connections in Settings

## F3. Learn from handoffs

### Backend
- [ ] Store each unanswered question from "no answer" handoffs
- [ ] Group similar questions by embedding similarity into suggestions with counts
- [ ] Suggestions API: list, dismiss, resolve (link to the knowledge entry created)
- [ ] Optional: notify customers still inside the 24-hour window once answered

### Frontend
- [ ] "Suggested" tab in Knowledge with example phrasings and counts
- [ ] Prefilled answer editor (FAQ or append to a policy)

## F4. Reply to post comments

### Backend
- [ ] Subscribe to the page `feed` webhook for comments
- [ ] Private reply to the commenter + optional short public reply (check Meta's private-reply limits)
- [ ] Link posts to products; live-sale mode per post
- [ ] Classify comments (price / size / inbox vs complaint); leave complaints for the owner

### Frontend
- [ ] Comments page: on/off, posts with linked products and reply counts, reply rules, live-sale mode

## F5. Find products from photos

### Backend
- [ ] Image embeddings for product photos (needs image upload from section 2)
- [ ] Handle image attachments in the webhook; agent tool to match an image to products
- [ ] Confidence threshold: one match vs 2–3 options
- [ ] Coverage + weekly match stats

### Frontend
- [ ] Photo matching page: example outcomes, products missing photos, weekly stats

## F6. Follow up on unconfirmed orders

### Backend
- [ ] Quotes table (created by the quote tool) with confirmed / expired state
- [ ] Scheduled taskiq job: one reminder per quote after N hours, only inside the 24-hour window
- [ ] Attribute orders placed after a reminder as "recovered"

### Frontend
- [ ] Follow-ups page: on/off, delay setting, recent quotes with results, recovered sales

## F8. Missed-demand insights

### Backend
- [ ] Log failed product searches, out-of-stock asks and unsupported sizes/services
- [ ] Weekly aggregation endpoint; top questions; bargaining stats

### Frontend
- [ ] Insights page: missed-demand table with one fixing action per row, top questions, bargaining summary

---

## Platform admin console

### Backend
- [ ] Plans and subscriptions per shop owner (trial, active, past due, cancelled)
- [ ] Payment records (manual bKash / bank first; gateway later)
- [ ] Suspend / resume a shop (assistant stops replying when suspended)
- [ ] Admin endpoints: list shop owners and pages, usage (chats, orders), subscription status
- [ ] Support notes per shop owner

### Frontend
- [ ] Separate admin area (`/admin`), visible only to platform admins
- [ ] Shops list with plan, status, usage; shop detail with subscription history and notes
- [ ] Shop-owner billing page: current plan, next payment, payment history

---

## Later
- [ ] MCP server (seller ops tools, pending-dispatch resource, daily briefing prompt)
- [ ] Two open tabs can log each other out (refresh-token rotation race)
- [ ] Rate limit login
- [ ] Docker Compose for backend, Postgres, Redis, embeddings, frontend
