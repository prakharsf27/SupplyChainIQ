# Vercel Frontend Setup Guide

1. Push your repository to GitHub (confirm `.env`, `backend/.env`, `data/raw/*` are **not** committed).
2. Sign in to [Vercel](https://vercel.com/) → **Add New → Project** → import your repo.
3. Configure build settings:
   - **Root Directory:** `frontend`
   - **Framework Preset:** `Vite`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Add Environment Variable:
   - `VITE_API_BASE_URL` = `https://<your-render-service>.onrender.com/api/v1`
5. Click **Deploy**.
6. [`frontend/vercel.json`](../../frontend/vercel.json) automatically handles SPA route rewrites (`/forecasts`, `/delivery-risk`, `/copilot`, etc.) and security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
7. Copy the deployed Vercel URL (e.g. `https://supplychainiq.vercel.app`) and add it to `CORS_ORIGINS` in Render!
