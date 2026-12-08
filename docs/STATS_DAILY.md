# Daily BKN applicant ranking monitor

- Workflow: .github/workflows/sync_stats.yml
- Schedule: daily at 23:30 UTC (06:30 WIB).
- Snapshot: data/instansi_stats.json
- Check status: data/instansi_stats_status.json

The public SSCASN formasi feed provides vacancies and qualification fields, but not a documented live per-agency applicant/submission count API. This daily job checks public news RSS for a newer report citing BKN, follows only an allowlist of publisher domains, and accepts a new snapshot only when:
1. The page contains a dated report timestamp in WIB.
2. The table has at least 20 recognizable agency rows.
3. Applicant and submitted counts are numeric, and submitted is not greater than applicants.
4. The sum of the agency table matches both grand totals printed in the article.
5. The report date is newer than the current snapshot.

If any condition fails or BKN has not issued a new public recap, the previous snapshot is retained and the status file records the daily check. This is not real-time data. The PHP page checks the GitHub snapshot hourly and caches it locally, falling back to the previous local snapshot if GitHub is unavailable.
