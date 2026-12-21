# SupplyChainIQ Project Engineering Rules

- Follow the phased roadmap strictly (`docs/architecture/implementation_plan.md`).
- Never fabricate metrics, predictions, or mock analytics responses in production code.
- Never commit `.env`, API tokens, AWS credentials, or raw Olist CSV files (`data/raw/`).
- Inventory Optimization must always be explicitly labeled as a simulation.
- Olist sellers must be referred to as marketplace sellers, not manufacturers or verified suppliers.
- Never allow the AI Copilot to execute raw/unrestricted SQL; use allowlisted typed analytics services only.
- Enforce chronological train/validation/test splits and exclude post-delivery features from delay prediction.
- Pin dependency versions in `backend/requirements.txt` and `frontend/package.json`.
- Always run backend and frontend tests and verify builds before marking a phase complete.
