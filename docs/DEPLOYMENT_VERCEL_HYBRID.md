# Hybrid Cloud Deployment Guide (Vercel + Railway/Render + Neon)

This guide walks through deploying **ClueCraft AI** using:
- **Database:** Managed **Neon** PostgreSQL 16 (with SSL)
- **Backend:** **Railway** (or **Render**) running `backend/Dockerfile`
- **Frontend:** **Vercel** running `frontend/` (Next.js App Router)

---

## Step 1: Create a Neon PostgreSQL Database

1. Sign in to [Neon](https://neon.tech) and create a new project (PostgreSQL 16).
2. Copy the **Connection String** (e.g. `postgresql://neondb_owner:...@ep-...neon.tech/neondb?sslmode=require`).
3. ClueCraft AI's `backend/app/db/session.py` automatically:
   - Normalizes `postgres://` / `postgresql://` to `postgresql+asyncpg://`.
   - Strips `sslmode=require` from the query string and passes `connect_args={"ssl": "require"}` for `asyncpg`.

---

## Step 2: Deploy `backend/` to Railway (or Render)

1. Create a new service in **Railway** pointing to this repository with **Root Directory** set to `backend`.
2. Railway will automatically detect `backend/railway.toml` and `backend/Dockerfile`, and poll `/api/health`.
3. Set the following **Environment Variables**:
   - `DATABASE_URL`: Your Neon connection string
   - `JWT_SECRET_KEY`: A strong random secret
   - `CORS_ORIGINS`: `http://localhost:3000` (update after Step 3 with your Vercel URL)
   - `CORS_ORIGIN_REGEX`: `https://.*\.vercel\.app`
   - `AUTO_SEED`: `true` for the first deploy (change to `false` afterward for faster restarts)
   - LLM Key: `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, or `GOOGLE_API_KEY`
4. *(Optional)* Import additional generated question packs against Neon from your local machine:
   ```bash
   cd backend
   DATABASE_URL="<your-neon-url>" python3 scripts/import_questions.py --file data/generated/amc_g7_comb.json
   ```

---

## Step 3: Deploy `frontend/` to Vercel

1. Import this repository in [Vercel](https://vercel.com).
2. Set **Root Directory** to `frontend`.
3. Add the **Environment Variable**:
   - `NEXT_PUBLIC_API_URL`: `https://<your-railway-backend-domain>/api`
4. Deploy. `frontend/vercel.json` automatically applies security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).

---

## Step 4: Finalize Backend CORS

Once Vercel gives you your production domain (e.g. `https://cluecraft-ai.vercel.app`), update `CORS_ORIGINS` on Railway/Render to include it:
```text
CORS_ORIGINS=https://cluecraft-ai.vercel.app
```
