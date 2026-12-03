# CPNS Formasi Feed

Public-data synchronizer for the CAT CPNS formasi finder.

- Source: public BKN/SSCASN feed endpoint configured in `scripts/sync_formasi.py`.
- Schedule: GitHub Actions every hour at minute 17 (UTC).
- Output: compact public JSON at `data/formasi.json` plus `data/status.json`.
- No participant accounts, credentials, or CAT database are stored here.

## Important

This project consumes a public feed that is not documented with a stability guarantee by BKN. Workflow success and data freshness are shown in `data/status.json`. The workflow preserves the previous snapshot if source retrieval or parsing fails.

See `docs/SETUP.md` for deployment notes.
