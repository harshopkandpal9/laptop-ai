# PLAN.md — Acer AI Laptop Shopping Assistant (laptop-ai)

> AI helper: read this file before every task. Build ONLY the step I ask for.
> Do not change other files unless needed. After each step, tell me how to test it.

## 1. What we are building
An AI website that helps people in India pick, compare and buy **Acer laptops only** (v1).
A user types "Best Acer laptop for gaming under ₹70,000", sees 3 smart picks with reasons and the
cheapest store, opens one, asks "Will it run Cyberpunk 2077?", gets an honest answer with proof,
then buys through the best link (affiliate link = how we earn money).

Not a normal e-commerce shop. Design references:
- Cosmos.so → look and feel (minimal, premium, lots of space)
- ChatGPT → chat experience (sidebar history, New Conversation button)
- BuyHatke → price comparison and price history

## 2. Tech stack
| Part | Tool |
|---|---|
| Frontend (what users see) | Next.js (App Router) + TypeScript + Tailwind CSS + Framer Motion + Recharts |
| Backend (the brain) | FastAPI (Python) |
| Database (storage) | PostgreSQL + pgvector |
| AI | LLM API with tool calling (answers only from our database) |
| Save points | Git + GitHub (github.com/harshopkandpal9/laptop-ai) |

## 3. Folder structure
```
acer/
├── laptop-ai/          ← Next.js frontend (already created)
│   ├── app/
│   │   ├── page.tsx            home page: big AI search bar
│   │   ├── chat/page.tsx       chat with laptop cards
│   │   └── laptop/[id]/page.tsx  laptop details page
│   └── components/             LaptopCard, ChatBox, CompareTable, PriceChart
├── backend/            ← FastAPI (to create in Step 2)
│   ├── main.py                 API routes
│   ├── tools.py                search_laptops, get_laptop, get_prices ...
│   ├── db.py                   database connection
│   └── seed_laptops.json       starting Acer laptop data
└── PLAN.md
```

## 4. Database tables
- **laptops**: id, name, model_number, series (Aspire/Swift/Nitro/Predator/Extensa), image_url
- **specs**: laptop_id, cpu, gpu, vram, ram, ram_upgradable, storage, display, battery_wh, weight, ports, warranty
- **prices**: laptop_id, store, price, url, in_stock, updated_at
- **price_history**: laptop_id, store, price, date
- **benchmarks**: laptop_id, game, settings, resolution, fps, source_url, verified (yes/no)
- **reviews_youtube**: laptop_id, channel, video_url, timestamp, fact, type
- **reddit_issues**: laptop_id, issue, post_url, mentions
- **users, conversations, messages, saved_laptops** (added in Step 7)

Every fact keeps: source URL, date collected, and a label: verified / estimated / user-reported.

## 5. Where the data comes from
- Specs: Acer India official website (main truth).
- Prices: Amazon, Flipkart, Croma, Reliance Digital, Vijay Sales, Acer Store.
- Reviews: YouTube (Gyan Therapy, Valent Tech — check spelling) with video link + timestamp.
- Real problems: Reddit (r/GamingLaptops, r/IndianGaming, r/Acer), short quotes + links only.
- Benchmarks: Notebookcheck and YouTube FPS tests.

## 6. AI rules (very important)
- The AI may only use data from our database tools. Never invent prices, specs, FPS or reviews.
- If data is missing, say "I don't have reliable data for that."
- Label answers: Verified / Estimated / Not available. Show source links.
- Remember the chat, so the user never repeats the laptop name.
- Answer layout changes with the question: picks → cards, compare → table,
  price → store list, price history → graph, gaming → FPS breakdown, general → text.

## 7. Build order (one step at a time — test + git commit after each)
- [x] **Step 0 — Setup:** Node.js, Git, Next.js project, first commit, pushed to GitHub.
- [ ] **Step 1 — Home page:** big centered search bar, clean Cosmos-style look (no AI yet).
- [ ] **Step 2 — Data + backend:** FastAPI + 10 real Acer laptops in a JSON file;
      one API: "get laptops under ₹X". Test it in the browser.
- [ ] **Step 3 — Laptop cards:** home search → calls backend → shows cards (image, name, price, CPU, GPU, RAM).
- [ ] **Step 4 — AI chat:** chat answers "best laptop under ₹X for Y" with top 3 picks + reasons, using tools only.
- [ ] **Step 5 — Details page:** full specs + "Ask AI About This Laptop" button.
- [ ] **Step 6 — Prices:** store comparison + "last updated" time; later price history graph + Buy now / Wait.
- [ ] **Step 7 — Database + login:** move to PostgreSQL, chat history, rename/delete chats, saved laptops.
- [ ] **Step 8 — YouTube + Reddit data:** reviews, known problems, gaming FPS answers with proof.
- [ ] **Step 9 — Compare mode:** side-by-side table, winner highlighted in each row.
- [ ] **Step 10 — Polish:** animations (Framer Motion), mobile view, admin page, affiliate links, click tracking.

## 8. Prompt to use for each step
```
Read PLAN.md. Build only Step N: <step name>.
Use the existing files. Don't change other files unless needed.
Explain what each new file does in simple words, and tell me how to test it.
```

## 9. My routine after each step
1. Run it (npm run dev → localhost:3000) and click everything.
2. Try strange inputs and fix bugs.
3. git add .
4. git commit -m "step N done"
5. git push
6. Tick the box in Section 7.
