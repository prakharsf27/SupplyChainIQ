# Gemini API Configuration Guide

1. Generate a free API key at [Google AI Studio](https://aistudio.google.com/).
2. Store it **strictly** in `backend/.env` locally (never in `.env.example`, Git, or Vercel):
   ```env
   GEMINI_API_KEY=<your-key>
   GEMINI_MODEL=gemini-3.5-flash-lite
   ```
3. On Render, add `GEMINI_API_KEY` and `GEMINI_MODEL` as encrypted environment variables.
4. Keep `COPILOT_MAX_HISTORY_MESSAGES=8` and `COPILOT_MAX_CONTEXT_CHARS=12000` to conserve free-tier quotas.
5. Note: On Dec 2026 testing, `gemini-2.5-flash` returned `404` for new users with Google recommending `gemini-3.5-flash-lite`.
