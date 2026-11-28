# Deployment

## Database: Supabase PostgreSQL
1. Create a Supabase project. Under **Project Settings → Database**, copy the *session pooler* connection string.
2. Change the scheme to `postgresql+psycopg://` and keep `sslmode=require` if it is present.
3. Run the migrations once from your machine: `DATABASE_URL=... alembic upgrade head` (inside `backend/`).

Render Postgres or any managed Postgres 14+ works the same way.

## API: Render
1. Push the repo to GitHub, then in Render go to **New → Blueprint** and select the repo. It uses `render.yaml`.
2. Set the secrets `DATABASE_URL`, `YOUTUBE_API_KEY` and `CORS_ORIGINS` (your Vercel URL). `ADMIN_TOKEN` is generated for you; copy it.
3. The start command runs `alembic upgrade head`, then Uvicorn. Health check: `/api/health`.
4. Uploaded originals, cleaned files and PDFs live on the attached disk (`STORAGE_DIR=/var/data/storage`).

The provided `backend/Dockerfile` also works on Fly.io, Railway, Cloud Run and similar hosts. Build it from the repo root: `docker build -f backend/Dockerfile .`

## Frontend: Vercel
1. Go to **New Project → Import** and select the repo, with **Root Directory** set to `frontend`.
2. Set the environment variable `NEXT_PUBLIC_API_URL=https://<your-api>.onrender.com`.
3. Deploy. Then open **Settings → Preferences** in the app and paste the `ADMIN_TOKEN` so imports, fetches and reports are allowed.

## Scheduled live collection (optional)
To build trending history from the API, call the collect endpoint daily. For example, use a Render Cron Job or GitHub Actions:

```bash
curl -X POST "$API/api/youtube/collect" -H "Content-Type: application/json" \
     -H "X-Admin-Token: $ADMIN_TOKEN" -d '{"region":"US","max_pages":4}'
```

With 4 pages per region, 10 regions use 40–50 units a day, well under the default 10,000-unit quota.

## Production checklist
- `ADMIN_TOKEN` set, and `CORS_ORIGINS` limited to your frontend origin.
- The API key restricted to the YouTube Data API in Google Cloud.
- Database backups enabled (Supabase does this by default).
- `MAX_UPLOAD_MB` sized for your plan's memory. A 100 MB CSV needs roughly 1–2 GB of RAM to clean.
