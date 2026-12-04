# First deployment on Render (goals P6 and P7)

What you need first: the Neon connection string (direct, not pooled, ending `?sslmode=require`) and a Render account connected to GitHub with access to `Shimu-I/ad-banao`. No card, no domain.

1. Render dashboard: **New** → **Blueprint**. Choose the repository `Shimu-I/ad-banao` and the branch the team deploys from (`step-01-repo-setup`). Render reads `render.yaml` and shows one web service, `adbanao`.
2. It asks for the values marked `sync: false`:
   - `DATABASE_URL`: paste the Neon string.
   - `FRONTEND_ORIGIN`: you do not know the address yet. Type `https://adbanao.onrender.com` (if the name `adbanao` is taken, Render adds letters; you correct this in step 5).
   - `GEMINI_API_KEY`, `GROQ_API_KEY`: leave empty for now. Sign-up and the pages work without them; only AI text needs them.
3. Click **Apply**. Render builds the Docker image (a few minutes) and starts it. The container runs the database migrations on Neon first, then starts.
4. Open the service's address. You should see the AdBanao home page. Check `/health` (`{"status":"ok","environment":"production"}`) and `/health/db`.
5. If the address differs from what you typed in step 2, open the service → **Environment** → set `FRONTEND_ORIGIN` to the real address → save (Render restarts it).
6. Try: sign up, sign in, create a brand, upload a logo, sign out.
7. The first visit after 15 minutes idle takes about a minute (the free plan sleeps).

Admin accounts online: `ADMIN_EMAILS` is ignored in production. Create one with `python -m app.cli make-admin` (see `docs/22-admin.md`) from your own PC against the Neon string (`DATABASE_URL=<Neon string> APP_ENV=production python -m app.cli make-admin you@example.com`), because Render free has no shell. Not tried yet.

Automatic deploy: `render.yaml` sets `autoDeployTrigger: checksPass`, so a merge to the deploy branch goes live after its CI checks pass.
