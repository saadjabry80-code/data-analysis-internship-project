# TrendLens — YouTube Trending Video Analytics

TrendLens analyzes YouTube trending videos across countries: categories, title sentiment, regional differences, trending duration, publishing times and engagement. It turns raw datasets and live API snapshots into dashboards, statistical tests, automated insights and PDF/Excel reports.

| Layer | Stack |
|---|---|
| Frontend | Next.js 15 (App Router) · React 19 · TypeScript · Tailwind CSS · shadcn/ui-style owned components · Lucide · Plotly |
| Backend | Python 3.11+ · FastAPI · REST |
| Data | pandas · NumPy · SciPy · scikit-learn · Matplotlib/Seaborn (reports) |
| NLP | Hugging Face Transformers (`cardiffnlp/twitter-xlm-roberta-base-sentiment`, optional) · VADER baseline · built-in lexicon fallback · language detection |
| Database | PostgreSQL · SQLAlchemy 2 · Alembic (SQLite fallback for zero-setup local use) |
| Reports | ReportLab + Matplotlib (PDF) · openpyxl (Excel) · CSV |
| Tests | Pytest · Vitest + Testing Library · Playwright |

---

## 1. What is implemented

- **Overview dashboard.** It has 8 KPIs (videos, total views, average views, likes, comments, engagement, countries, observed trending duration). It also has the 8 required charts: trending over time, top categories, sentiment donut, world map, top-10 table, engagement by category, publishing heatmap and views histogram. Every component responds to the global filters: country, category, date range, sentiment, source, minimum views and minimum engagement.
- **Trending video explorer.** Thumbnails, all requested fields, search, sorting, pagination, a detail page with snapshot history, an "Open on YouTube" link, and side-by-side comparison of up to 4 videos.
- **Category analytics.** SQL aggregates (mean, total, likes, comments, engagement, counts), medians, a ranking with a metric switcher, a percentile performance matrix, reach vs. engagement, and a country × category heatmap. Categories come from the data plus YouTube's category mapping, never a hard-coded list.
- **Sentiment intelligence.** Language detection per title, with unsupported languages labelled `unsupported` instead of being forced through an English model. The page covers sentiment by category and country, keywords, phrases, tags, emotional language, a word cloud, positive vs. negative keywords, and keywords by category and region. Kruskal–Wallis and Mann–Whitney tests with effect sizes check whether sentiment is *associated* with views or engagement.
- **Regional comparison.** A world map with a metric selector, ranked bars, a multi-country comparison table that shows sample sizes and collection days, a country × category share heatmap, and regional sentiment.
- **Trending duration.** First and last observed date, observed days, snapshot count, span, continuity, maximum gap, left/right censoring, views gained, a distribution chart, a box plot by category, a by-country view, an appearance timeline and the longest-trending list. Observed duration is kept distinct from actual continuous duration throughout.
- **Time analytics.** Daily volume and views with 7-day rolling averages, a weekday chart normalized per collection day, a publishing heatmap in a selectable time zone, a trending calendar, a monthly summary, and category and sentiment share over time.
- **Data pipeline.** CSV, TSV and Excel uploads with encoding detection (UTF-8/BOM/cp1252/latin-1). It detects columns automatically and offers a manual mapping UI. It parses the Kaggle `yy.dd.mm` date format and counts written as `1,234`, `1.2M` or `3k`, plus ISO-8601 durations. Duplicate snapshots keep the row with the highest views. Every removed or modified row is counted with a reason in the cleaning log. Original uploads are stored read-only, and a cleaned CSV is available for download.
- **Data explorer.** A server-side query layer with whitelisted columns and sort keys and bound parameters, plus search, filters, pagination, column picker, CSV/Excel export, and the SQL examples the app actually runs.
- **Automated insights.** Each finding carries its sample size, date range, confidence and a caveat, and there is an executive summary. Text is generated only from computed numbers and never makes causal claims. A period-over-period comparison highlights emerging keywords.
- **Reports.** A PDF with the 11 required sections, charts and tables (methodology, limitations, sources), an Excel workbook (README, insights, categories, countries, durations, videos), and CSV exports.
- **Live YouTube API.** `videos.list?chart=mostPopular` with `regionCode` and optional `videoCategoryId`. Each fetch is stored as a timestamped snapshot. The client is quota-aware, retries with backoff, caches, rate-limits, logs requests and keeps a collection history. The key lives on the server only.
- **Security.** Environment-based config, upload type and size limits with chunked reads, safe filenames, path checks on downloads, parameterised SQL everywhere, CORS, per-IP rate limiting, protection against spreadsheet formula injection, and an optional `ADMIN_TOKEN` for write endpoints.
- **Data honesty.** Every record carries `source_type` (`upload`, `kaggle`, `api` or `demo`). Demo data is synthetic and is labelled in a banner, in sample notes, in insights and on the PDF cover.

## 2. Project structure

```
trendlens/
├── backend/
│   ├── app/
│   │   ├── main.py                 FastAPI app, middleware (logging, rate limit, headers)
│   │   ├── config.py               settings from environment
│   │   ├── api/routes.py, deps.py  REST endpoints and dependencies
│   │   ├── core/                   framework-free logic (unit-tested)
│   │   │   ├── cleaning.py         ingestion and cleaning pipeline
│   │   │   ├── schema_map.py       automatic column detection
│   │   │   ├── analytics.py        snapshot / video-country / video grains, all page analytics
│   │   │   ├── duration.py         observed trending duration and censoring
│   │   │   ├── sentiment.py        language detection, transformer/VADER/lexicon backends
│   │   │   ├── keywords.py         keywords, phrases, tags, emerging terms
│   │   │   ├── insights.py         automated storytelling
│   │   │   ├── report.py           PDF builder
│   │   │   ├── exports.py          CSV/Excel
│   │   │   ├── youtube_client.py   YouTube Data API v3 client
│   │   │   └── reference.py        category and country reference data
│   │   ├── services/               DB-backed orchestration (filters, SQL analytics, imports, reports)
│   │   └── db/                     SQLAlchemy models, portable adapter, SQLite schema, sessions
│   ├── alembic/versions/0001_initial.py
│   ├── tests/                      pytest suite and messy fixtures
│   ├── requirements*.txt, Dockerfile, .env.example
├── frontend/
│   ├── app/                        10 routes + /videos/[id]
│   ├── components/{ui,layout,charts,filters}, widgets.tsx
│   ├── lib/                        API client, hooks, formatting, types
│   ├── tests/                      Vitest component/unit tests
│   └── e2e/                        Playwright end-to-end tests
├── sample_data/                    SYNTHETIC demo CSVs + generator
├── docs/DEPLOYMENT.md
├── CHECKLIST.md
├── docker-compose.yml, render.yaml
```

## 3. Install

You need Python 3.11–3.13, Node.js 20+, and Docker (for the local PostgreSQL).

```bash
# Database
docker compose up -d db

# Backend
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
# optional, better multilingual sentiment (~1 GB download on first use):
# pip install -r requirements-ml.txt
cp .env.example .env
alembic upgrade head

# Frontend
cd ../frontend
npm install
cp .env.example .env.local
```

For no Docker and no Postgres, set `DATABASE_URL=sqlite:///./trendlens.db` in `backend/.env` and skip Alembic. The schema is created automatically.

## 4. Configure the YouTube API

1. In the [Google Cloud Console](https://console.cloud.google.com/), create a project and enable **YouTube Data API v3**.
2. Under **Credentials**, create an **API key**. Restrict it to the YouTube Data API.
3. Put it in `backend/.env` as `YOUTUBE_API_KEY=...` and restart the API.

The key is used only by the backend, never by the browser. Each 50-video page costs 1 quota unit; the default project quota is 10,000 units per day. Without a key, the Live tab explains what is missing and every other feature still works.

## 5. Run

```bash
# terminal 1
cd backend && uvicorn app.main:app --reload --port 8000     # API docs: http://localhost:8000/docs
# terminal 2
cd frontend && npm run dev                                   # http://localhost:3000
```

## 6. Import a dataset

- **Kaggle:** download "Trending YouTube Video Statistics" (e.g. `USvideos.csv`, `GBvideos.csv`). Go to **Settings → Import dataset** and drop the file in. The country is taken from the file name; columns are detected automatically. You can optionally add `US_category_id.json` for exact category names.
- **Any other CSV or Excel:** adjust the column mapping. Required fields are `video_id`, `title`, `views` and `trending_date`, plus a country (column or code).
- **Live:** go to **Settings → Live YouTube API**, choose a region (and optionally a category), then **Fetch snapshot**. Run it daily to build history.
- **Demo:** **Settings → Load demo data** imports the bundled synthetic files (tagged `demo`). To regenerate them, run `python sample_data/generate_demo_data.py --days 60`.

## 7. Test

```bash
cd backend && pytest -q                 # unit, service, SQL and API tests
cd frontend && npm test                 # Vitest component tests
cd frontend && npx playwright install chromium && npm run test:e2e   # needs the API running on :8000 with an empty DB
```

### Verification status (as built)

This project was built in a sandbox with no internet access for package installs. That determined what could be executed there:

| Area | Status in the build environment |
|---|---|
| Backend core and services (cleaning, SQL analytics on SQLite, sentiment, duration, insights, PDF/Excel, YouTube client with mocked HTTP) | **40 pytest tests executed and passing** (`pandas 3.0.5`, Python 3.13) |
| `tests/test_api.py` (FastAPI TestClient) | Written; **skipped** there because FastAPI and httpx could not be installed |
| FastAPI routes, SQLAlchemy/Alembic on PostgreSQL | Written; byte-compiled and import-checked, **not run against a live server or Postgres** |
| Frontend | All pages **bundled with esbuild**, styled with the real Tailwind config, and **driven in headless Chromium** against the real backend services, with `next/*`, Lucide and Plotly shimmed. 21 interaction checks passed with no runtime errors: filters, search, compare, detail, explorer sort/pagination/export, upload → map → import → log, PDF, mobile drawer, empty state and demo load. |
| `next build`, `tsc`, Vitest, Playwright specs in `e2e/` | Written; **not executed** (Next.js, the type packages and Vitest were unavailable). Run them after `npm install`. |

## 8. Limitations

- Trending data covers only videos that trended. Conclusions do not generalize to all uploads.
- Durations are *observed* from snapshots. True start and end times are unknown, and videos at the edges of the window are censored.
- Engagement = (likes + comments) / views × 100. It is a public-statistics proxy, not impression-based.
- A live API fetch captures the *current* most-popular chart. Repeated fetches on the same day overwrite that day's snapshot.
- The built-in sentiment lexicon is English-only and basic. Install `requirements-ml.txt` for the multilingual transformer, then run **Settings → Re-classify all titles**.
- Analytics load the filtered snapshots into memory (with caching). That is fine for Kaggle-scale data (hundreds of thousands of rows). Multi-million-row deployments should push more aggregation into SQL or materialized views.
- Rate limiting and caches are in-process. Use a gateway or Redis when running several API instances.
- Single-workspace auth only (optional `ADMIN_TOKEN`). There are no user accounts.
