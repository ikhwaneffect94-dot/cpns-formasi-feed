# Setup and integration

## Repository contents

- `.github/workflows/sync.yml`: scheduled workflow every four hours (UTC) and manual dispatch.
- `scripts/sync_formasi.py`: downloads the public BKN feed on GitHub-hosted runners, normalizes common fields, writes snapshots atomically.
- `data/formasi.json`: latest normalized public snapshot; created by the first successful workflow.
- `data/status.json`: health and last-sync metadata.

## First run

1. Open Actions in this repository.
2. Enable GitHub Actions if prompted.
3. Select "Sync BKN Formasi Feed".
4. Choose "Run workflow".
5. Wait for a green run. Then confirm `data/formasi.json` and `data/status.json` appear.

Scheduled workflows use UTC. The schedule is 17 minutes past every fourth hour to reduce contention at the top of the hour. GitHub scheduled workflows may be delayed during high load. A manually dispatched workflow is available for the initial import.

## Public JSON URLs

After the first successful run:

- `https://raw.githubusercontent.com/ikhwaneffect94-dot/cpns-formasi-feed/main/data/formasi.json`
- `https://raw.githubusercontent.com/ikhwaneffect94-dot/cpns-formasi-feed/main/data/status.json`

Use these as public, read-only sources in the CAT website. Do not put any GitHub token in PHP, JavaScript, or the public website. The repository contains public recruitment data only.

## Data limitations

The source URL is a public BKN recruitment feed discovered through the public formasi catalogue ecosystem. BKN does not provide a public stability/SLA guarantee for this endpoint in this integration. The script rejects unexpected payloads and preserves the previous snapshot on failure. Field aliases may need updating if upstream schema changes.

The normalized `raw` field preserves the upstream record for troubleshooting. If data volume becomes too large, remove `raw` after validating the CAT website only depends on normalized keys.

## Website integration

The website should fetch `data/formasi.json` from raw.githubusercontent.com with a short timeout and cache the last valid response locally. Show `fetched_at` and `count` to users. If the remote feed fails, keep showing the last cached snapshot and label its age; never display stale data as current.
