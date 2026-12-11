# Codex edition

This directory contains the Codex edition of the public sodam-ai/SoDam-RenderBoss repository.

Run `python -m unittest discover -s tests` from `codex/`. Run the Codex skill and plugin validators when available.
The marketplace file is `.agents/plugins/marketplace.json` at the repository root. Keep the marketplace and plugin names stable.
Batch changes inside `codex/plugins/architectural-render-guard/` so users need to approve the hook only once per update.

Work on a branch, review staged paths for secrets, and open a PR to `main`. Never push directly to `main` or use the API fallback.
Never commit API keys, `.env` files, generated images, previews, logs, or Python cache files.
Run the publishing script only on a reviewed working branch with the expected origin because it can update local caches and commit files.
