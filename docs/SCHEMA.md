# Normalized Formasi Feed Schema

This document describes the JSON snapshots published for the CAT CPNS formasi finder.

## Public endpoints

- Formasi records: https://raw.githubusercontent.com/ikhwaneffect94-dot/cpns-formasi-feed/main/data/formasi.json
- Feed health: https://raw.githubusercontent.com/ikhwaneffect94-dot/cpns-formasi-feed/main/data/status.json

The endpoint is public and read-only. Do not place a GitHub token in the client website.

## Snapshot structure

```json
{
  "source": "BKN/SSCASN public feed",
  "fetched_at": "ISO-8601 UTC timestamp",
  "updated_at": "ISO-8601 UTC timestamp",
  "records_count": 21429,
  "records": []
}
```

Each record contains these normalized fields:

| Field | Type | Meaning |
|---|---|---|
| `id` | string | Source record identifier |
| `instansi` | string | Agency name |
| `jabatan` | string | Position name |
| `lokasi` | string | Placement / work-unit location |
| `pendidikan` | string | Accepted education qualifications; multiple values are separated by ` | ` |
| `prodi` | string | Study-program field, currently not supplied as a distinct populated field in the source |
| `kuota` | integer or null | Number of positions, mapped from source field `jumlah` |
| `jenis` | string | Procurement type, e.g. CPNS |
| `jenis_formasi` | string | Formasi category |
| `gaji_min` | integer or null | Minimum income, mapped from `penghasilan_min` |
| `gaji_max` | integer or null | Maximum income, mapped from `penghasilan_max` |
| `syarat` | string | Requirements, mapped from `persyaratan` |
| `jumlah_pelamar` | integer or null | Applicant count, not present in the current source response |
| `url` | string | Detail URL, not present in the current source response |
| `search_blob` | string | Combined searchable text generated from the normalized fields |

## Missing values

- Missing numeric values are `null`, not `0`. A numeric zero is only retained when the source explicitly returns zero.
- Empty strings mean no non-empty source value was found for that field.
- Do not infer applicant counts, detail URLs, requirements, or study programs when the source does not provide them.
- `pendidikan` may contain several accepted qualifications in one string. Split on ` | ` only for display/filtering; preserve the original string for provenance.

## Feed health structure

`data/status.json` reports `ok`, `updated_at`, `count`, `size_bytes`, `sha256`, `source_url`, and `data_quality`. The `data_quality` object includes sampled source field names, normalized field coverage, and total quota when quota values are available.

The synchronizer writes a new snapshot atomically. When the upstream request or payload validation fails, the last valid `data/formasi.json` is preserved and the status is marked unsuccessful.

## Observed dataset on 2 December 2026

The successful snapshot contained 21,429 records and 132,498 total positions. Quota was available for all 21,429 records. Minimum and maximum income were available for 21,427 records. Applicant counts, detail URLs, separate study-program values, and non-empty requirements were not populated in the current upstream response. These are observations from this snapshot, not guarantees about future BKN feed responses.
