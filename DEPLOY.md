# Deploying MOIMINGLE: Supabase + Railway

## 1. Supabase database
1. Supabase dashboard > your project > **Connect** (top of the page) > choose **Session pooler**.
2. Copy the string. It looks like:
   `postgresql://postgres.PROJECTREF:[YOUR-PASSWORD]@aws-0-REGION.pooler.supabase.com:5432/postgres`
3. Replace `[YOUR-PASSWORD]` with your database password (Project Settings > Database > reset password).
   Use letters and numbers only, so no URL-encoding problems.
4. Use the **Session pooler** (port 5432). The direct connection is IPv6-only on the free plan.

## 2. Put the project on GitHub
1. Install GitHub Desktop and sign in. File > Add local repository > choose the moimingle folder (create repository if asked).
2. Check that `.env`, `venv` and `db.sqlite3` do NOT appear in the changes list (the .gitignore hides them).
3. Commit, then Publish repository. Make it **Private**.

## 3. Railway
1. railway.com > New Project > Deploy from GitHub repo > pick moimingle.
2. Open the service > **Variables** > add:
   - `DEBUG` = `0`
   - `SECRET_KEY` = (run generate_secret.bat and paste)
   - `DATABASE_URL` = (the session pooler string from step 1)
   - `SUPABASE_URL`, `SUPABASE_SERVICE_KEY`, `SUPABASE_BUCKET` = same values as your local .env
3. Service > **Settings > Networking > Generate Domain**.
4. Wait for the deploy to turn green, open the domain, and register with your admin email. You become admin automatically.
5. Custom domain later: add it in Railway and add `ALLOWED_HOSTS` = `yourdomain.com`.

## Notes
- Keep one replica. Live chat uses an in-memory channel layer, so scaling to several instances needs Redis (ask for it when you grow).
- Every deploy runs collectstatic and migrate automatically (start.sh).
- Row Level Security is switched on for all tables automatically, so Supabase's public Data API cannot read your data.
