# Smart Restock Inventory Alert System (E1) — Full Build Plan

## 1. Unique Differentiators (what makes this stand out from a generic "threshold + alert" app)

Most submissions will just do: check stock < threshold → fire alert. To stand out, layer in:

1. **Demand-aware reorder point (not just static minimum)**
  Instead of a fixed min-stock number, calculate a dynamic reorder point using recent consumption velocity + lead time:  `Reorder Point = (Avg Daily Usage × Lead Time Days) + Safety Stock`  This directly satisfies the "enhance with demand rate, lead time, safety stock" hint in the guidance doc — and almost nobody will bother implementing it properly.
2. **Reorder Quantity Recommendation Engine**
  Don't just say "reorder" — recommend *how much*. Use a simple EOQ-style or velocity-based formula:  `Suggested Qty = (Avg Daily Usage × Target Coverage Days) − Current Stock`  Show the reasoning ("Based on 12 units/day usage and 5-day lead time, reorder 60 units to cover 10 days").
3. **Stockout Risk Score / Days-Until-Stockout Prediction**
  For each item, compute days remaining at current burn rate. Sort dashboard by urgency (red = stockout in <2 days) instead of a flat alert list. This turns a reactive alert system into a prioritized action list — a genuinely differentiating UX choice.
4. **Anomaly Detection on Consumption**
  Flag sudden spikes/drops in usage (e.g., 3x normal daily consumption) — could indicate a data entry error, theft, or a demand surge worth reordering ahead of. Simple z-score or rolling-average deviation check is enough; frame it as "AI-powered anomaly detection."
5. **Natural Language Query Agent ("Ask your inventory")**
  Given your RAG/agent background, this is your strongest differentiator and cheapest to build well: a chat box where the user types "Which items will run out this week?" or "Show me items that had unusual sales spikes" and an LLM (Azure OpenAI) translates it to a query against your inventory DB and returns a structured answer. This single feature can carry the "AI/ML" evaluation criterion almost entirely.
6. **Vendor/Supplier Intelligence Layer**
  Attach a supplier + average lead time to each product. Reorder recommendations become supplier-aware ("Order from Supplier B — 2 day lead time vs Supplier A's 5 days"). Adds realism without much extra work since it's just another field in your product master.
7. **Alert Fatigue Control**
  Real systems don't alert on every threshold breach — they debounce/deduplicate. Add alert cooldown logic (don't re-alert same item within X hours) and severity tiers (Critical / Warning / Info). This is a small implementation detail that signals product maturity to evaluators.
8. **Explainable Alerts**
  Each alert should say *why* — "Stock at 8, threshold is 20, consuming ~4/day, will stock out in 2 days." Turns a generic notification into something a small business owner can act on immediately.

If time allows, pick 3–4 of these rather than all 8 — depth on fewer features beats a shallow pass on all of them.

---



## 2. Scope Mapped to Required Objectives


| #   | Objective (from use case)                                                 | How it's covered                                                                                                                             |
| --- | ------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- |
| 1   | Item-wise current inventory + reorder thresholds                          | Product master table + configurable static threshold AND dynamic reorder point (differentiator #1)                                           |
| 2   | Simulate stock consumption, sales, receipts, adjustments                  | Background job (APScheduler/cron) generates synthetic transactions on a timer; also allow manual "simulate a sale" trigger for demo purposes |
| 3   | Compare live stock against minimum threshold                              | Real-time recompute on every transaction; also compute days-until-stockout (differentiator #3)                                               |
| 4   | Trigger email/SMS/WhatsApp-style alerts                                   | In-app alert feed (mandatory) + optional SMTP email integration (Gmail) as a stretch goal                                                    |
| 5   | Dashboard: inventory status, active alerts, reorder recommendations       | React dashboard: KPI cards, stock table, live alert panel, reorder recommendation cards                                                      |
| 6   | Output: low-stock alert log, item-wise stock view, reorder action summary | Persisted alert history table (SQLite), exportable stock view, reorder summary page/report                                                   |


---



## 3. Recommended Tech Stack

Given your existing comfort with this exact stack from DocBot AI, reuse it — faster build, less risk:

- **Backend:** Python + FastAPI (you already know this cold)
- **Database:** SQLite + SQLAlchemy (same pattern as your `ChatSession`/`Message` tables — use `Product`, `Transaction`, `Alert`, `Supplier` tables)
- **Background jobs / simulation engine:** APScheduler (simplest for a scheduled job that ticks every N seconds and generates synthetic transactions)
- **Frontend:** React + Vite (again, reuse your DocBot frontend patterns)
- **Charts:** Recharts (stock trend lines, burn-rate charts, category breakdowns)
- **AI/LLM layer (free resources only — no Azure OpenAI):**
  - **Primary: [Groq API](https://console.groq.com)** (free tier) — very fast, OpenAI-compatible SDK (just change `base_url` + model name in your existing `openai` client code), supports Llama 3.1/3.3 and Mixtral. Generous free rate limits, ideal for a live demo.
  - **Alternative: [Google Gemini API](https://ai.google.dev)** (free tier) — Gemini 2.0 Flash, good at structured JSON output for parsing NL queries into filters.
  - **Optional offline fallback: [Ollama](https://ollama.com)** — run Llama 3.2/Phi-3/Mistral locally, zero cost, zero rate limits, works without internet (useful safety net if demo wifi is unreliable). Framing this as a "resilient, no vendor lock-in AI layer" also doubles as a talking point for evaluators.
  - Used for:
    - NL query agent (differentiator #5)
    - Optional: generating human-readable alert explanations
- **Alerts:**
  - In-app (mandatory, required either way)
  - Email via SMTP/Gmail (stretch — easy with Python `smtplib`, low effort/high visual payoff for demo)
- **Data generation:** Python + Faker (or GenAI-generated seed data as the guidance suggests) for product master + realistic historical transaction data with seasonal/random variance

You don't need a cloud DB or new infra — SQLite is completely fine for this scope and matches "WM Solution with Coding" expectations (they're not expecting production-scale deployment, per the guidance doc).

---



## 4. Data Simulation Approach

- Generate a product master (50–100 SKUs) with category, unit cost, supplier, lead time, current stock, and threshold.
- Generate historical transactions (30–60 days back) with a background job or one-time seed script — vary daily usage per item (some fast movers, some slow) so your demand-rate calculations look realistic.
- Add a live "simulation ticker" (every 10–30 sec in demo mode) that randomly generates new sales/receipts/adjustments so the dashboard visibly updates in real time during a demo — this is what will make judges say "oh, it's actually live."
- Include a manual "Force Stockout" or "Simulate Bulk Sale" button in the UI for demo control — you don't want to rely purely on random timing when presenting live.

---



## 5. Build Order (Suggested Milestones)

1. Data models + seed data generation
2. Core FastAPI endpoints (CRUD for products, transactions, threshold logic)
3. Simulation engine (background job)
4. Alert engine (threshold breach detection + dedupe/cooldown)
5. Dashboard UI (stock table, KPIs, alert feed)
6. Reorder recommendation engine (differentiators #1–3)
7. NL query agent (differentiator #5) — do this once core is stable, it's additive
8. Polish: anomaly detection, explainable alerts, email integration
9. UI/UX pass (see below)

---



## 6. UI/UX: Tools to Polish Cursor-Built UI

Cursor is great for logic/wiring but mediocre at visual taste by default. Best workflow: generate a strong component/design foundation elsewhere, then have Cursor implement against it.

**For generating a polished UI shell/component set (before or alongside Cursor):**

- **[v0.dev](https://v0.dev)** (Vercel) — best for generating clean React + Tailwind dashboard components (cards, tables, charts) you can drop straight into your Vite app. Great for the KPI cards, alert feed, and stock table specifically.
- **[21st.dev](https://21st.dev)** — a library of ready-made shadcn/Tailwind React components (dashboards, tables, stat cards) you can copy directly. Much faster than building from scratch, and it looks professional out of the box.
- **[Magic Patterns](https://magicpatterns.com)** — good for quickly prototyping full dashboard layouts from a prompt, exports React/Tailwind code.

**For design polish/reference:**

- **[Mobbin](https://mobbin.com)** — real dashboard/SaaS UI screenshots for inspiration on layout patterns (alert panels, inventory tables, etc.)
- **[TweakCN](https://tweakcn.com)** — visual theme editor for shadcn/Tailwind; lets you tune colors/radius/spacing without hand-writing CSS, then export tokens straight into your project.
- **[Realtime Colors](https://realtimecolors.com)** — quick way to pick a coherent color palette (important for your alert severity tiers — red/amber/green needs to look intentional, not default Bootstrap colors).

**Recommended flow:** Use v0 or 21st.dev to generate/borrow 3–4 key components (dashboard shell, stat cards, alert list, data table) → drop the code into your Vite project → use Cursor to wire them to your FastAPI endpoints and add your business logic. This gets you a "designed" look without spending your limited time hand-tuning CSS.

---



## 7. What to Prioritize If Time-Constrained

If you're tight on time, prioritize in this order:

1. Core objectives 1–6 (must-have, evaluators check these first)
2. Reorder quantity recommendation (explicitly called out as expected in the guidance doc)
3. NL query agent (biggest AI/ML impact for lowest effort, given your existing Azure OpenAI experience)
4. Days-until-stockout + severity-sorted dashboard (cheap, high visual impact in a demo)
5. Everything else as stretch goals

