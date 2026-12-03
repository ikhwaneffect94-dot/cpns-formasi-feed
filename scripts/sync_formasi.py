#!/usr/bin/env python3
"""Fetch and normalize public BKN/SSCASN formasi data into a compact snapshot."""
from __future__ import annotations
import json, os, re, sys, tempfile, datetime, hashlib, urllib.request, gzip
from pathlib import Path
from typing import Any

URL = os.environ.get("BKN_FORMASI_URL", "https://api-rekrutmen.bkn.go.id/portal/api/spf/01a1f6d0-b9de-7098-8ffc-ea929f5ad285")
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "formasi.json"
STATUS = DATA / "status.json"
MAX_BYTES = int(os.environ.get("MAX_FEED_BYTES", "120000000"))

def norm_key(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(value).lower())

def scalar_values(value: Any):
    if value is None: return []
    if isinstance(value, (str, int, float, bool)):
        s = str(value).strip()
        return [s] if s else []
    if isinstance(value, list):
        out = []
        for item in value: out.extend(scalar_values(item))
        return out
    return []

def flatten(value: Any, out: dict):
    if not isinstance(value, dict): return
    for key, item in value.items():
        k = norm_key(key)
        vals = scalar_values(item)
        if vals: out.setdefault(k, []).extend(vals)
        if isinstance(item, dict): flatten(item, out)
        elif isinstance(item, list):
            for child in item:
                if isinstance(child, dict): flatten(child, out)

def pick(flat: dict, *aliases: str) -> str:
    for alias in aliases:
        vals = [str(v).strip() for v in flat.get(norm_key(alias), []) if str(v).strip()]
        if vals: return " | ".join(dict.fromkeys(vals))
    for key, vals0 in flat.items():
        for alias in aliases:
            needle = norm_key(alias)
            if len(needle) > 4 and needle in key:
                vals = [str(v).strip() for v in vals0 if str(v).strip()]
                if vals: return " | ".join(dict.fromkeys(vals))
    return ""

def number(value: str) -> int | None:
    digits = re.sub(r"[^0-9]", "", str(value or ""))
    return int(digits) if digits else None

def find_rows(root: Any, depth: int = 0):
    if depth > 5: return None
    if isinstance(root, list):
        if root and isinstance(root[0], dict): return root
        for item in root:
            found = find_rows(item, depth + 1)
            if found is not None: return found
    elif isinstance(root, dict):
        for key in ("data", "result", "results", "items"):
            if key in root:
                found = find_rows(root[key], depth + 1)
                if found is not None: return found
    return None

def normalize_row(row: dict) -> dict:
    flat = {}
    flatten(row, flat)
    instansi = pick(flat, "ins_nm", "nama_instansi", "instansi_nm", "instansi", "namaInstansi")
    jabatan = pick(flat, "jabatan_nm", "nama_jabatan", "jabatan", "formasi_jabatan", "namaJabatan")
    lokasi = pick(flat, "lokasi_nm", "lokasi_formasi", "lokasi_penempatan", "nama_lokasi", "lokasi")
    pendidikan = pick(flat, "pendidikan_nm", "kualifikasi_pendidikan", "persyaratan_pendidikan", "pendidikan", "nama_pendidikan", "jenjang_pendidikan")
    prodi = pick(flat, "prodi_nm", "program_studi_nm", "program_studi", "nama_prodi", "jurusan_nm", "jurusan", "prodi", "namaKualifikasiPendidikan")
    kuota = number(pick(flat, "jumlah", "jumlah_formasi", "jumlah_kebutuhan", "kuota", "jumlah_formasi_total", "lowongan"))
    # Prefer the row's own identifier. Recursive flattening can collect unrelated
    # nested IDs (for example organization and location IDs) into one value.
    ident = ""
    for alias in ("formasi_id", "id_formasi", "lowongan_id", "uuid", "id"):
        for key, value in row.items():
            if norm_key(key) == norm_key(alias):
                vals = scalar_values(value)
                if vals:
                    ident = vals[0]
                    break
        if ident:
            break
    if not ident:
        ident = pick(flat, "formasi_id", "id_formasi", "lowongan_id", "uuid", "id")
    jenis = pick(flat, "jp_nama", "jenis_pengadaan", "jenis_pengadaan_nm", "pengadaan_nm", "jenis")
    jenis_formasi = pick(flat, "jenis_formasi", "formasi_nm", "jalur_formasi", "formasi_nama")
    gaji_min = number(pick(flat, "penghasilan_min", "gaji_min", "gaji_minimal", "rentang_gaji_min"))
    gaji_max = number(pick(flat, "penghasilan_max", "gaji_max", "gaji_maksimal", "rentang_gaji_max"))
    syarat = pick(flat, "persyaratan", "persyaratan_khusus", "syarat_khusus", "keterangan", "syarat")
    # Counts are optional in the public BKN feed; only expose row-level values when present.\n    pelamar_txt = pick(flat, "jumlah_ms", "jumlah_pelamar", "jumlah_pelamar_ms", "pelamar_ms", "jumlah_peserta", "jumlah_pelamar_formasi", "total_pelamar", "total_pendaftar", "jumlah_pendaftar", "jumlah_pendaftar_formasi", "jumlah_peminat", "peminat", "pelamar", "pendaftar", "applicant_count", "applicants", "jumlahPelamar")
    pelamar = number(pelamar_txt) if pelamar_txt else None
    url = pick(flat, "url_detail", "detail_url", "link_formasi")
    search_blob = " ".join((instansi, jabatan, lokasi, pendidikan, prodi, jenis, jenis_formasi, syarat)).strip()
    # Do not retain each complete upstream row; that caused an 88 MB JSON snapshot.
    return {"id":ident,"instansi":instansi,"jabatan":jabatan,"lokasi":lokasi,
            "pendidikan":pendidikan,"prodi":prodi,"kuota":kuota,"jenis":jenis,
            "jenis_formasi":jenis_formasi,"gaji_min":gaji_min,"gaji_max":gaji_max,
            "syarat":syarat,"jumlah_pelamar":pelamar,"url":url,"search_blob":search_blob}

def write_json_atomic(path: Path, obj: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        json.dump(obj, f, ensure_ascii=False, separators=(",", ":"))
        temp = Path(f.name)
    temp.replace(path)

def set_status(ok: bool, **extra):
    previous = {}
    if STATUS.exists():
        try: previous = json.loads(STATUS.read_text(encoding="utf-8"))
        except Exception: pass
    state = {"ok":ok,"updated_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "count":previous.get("count",0),"size_bytes":OUT.stat().st_size if OUT.exists() else 0,
             "sha256":previous.get("sha256",""),**extra}
    if ok and OUT.exists():
        payload=OUT.read_bytes()
        state["count"]=json.loads(payload).get("records_count",0)
        state["size_bytes"]=len(payload)
        state["sha256"]=hashlib.sha256(payload).hexdigest()
    write_json_atomic(STATUS,state)

def collect_source_fields(rows: list[dict], limit: int = 250) -> list[str]:
    """Collect a bounded sample of upstream field names for schema diagnostics."""
    found = set()

    def visit(value: Any, depth: int = 0):
        if depth > 8 or len(found) >= limit:
            return
        if isinstance(value, dict):
            for key, item in value.items():
                found.add(str(key))
                if len(found) >= limit:
                    return
                if isinstance(item, (dict, list)):
                    visit(item, depth + 1)
        elif isinstance(value, list):
            for item in value[:100]:
                if isinstance(item, (dict, list)):
                    visit(item, depth + 1)

    for row in rows[:100]:
        visit(row)
        if len(found) >= limit:
            break
    return sorted(found)[:limit]


def field_coverage(records: list[dict]) -> dict:
    """Count fields actually populated; zero is a value, None means unavailable."""
    keys = ("prodi", "kuota", "gaji_min", "gaji_max", "syarat", "jumlah_pelamar", "url")
    return {
        key: sum(1 for row in records if row.get(key) is not None and row.get(key) != "")
        for key in keys
    }


def main():
    req=urllib.request.Request(URL,headers={"User-Agent":"CPNS-Formasi-Feed/1.1 (+public data catalogue)","Accept":"application/json","Accept-Encoding":"gzip"})
    try:
        with urllib.request.urlopen(req,timeout=90) as response:
            data=response.read(MAX_BYTES+1)
            if len(data)>MAX_BYTES: raise ValueError(f"Feed melebihi batas aman {MAX_BYTES} byte")
            if response.headers.get("Content-Encoding","").lower()=="gzip": data=gzip.decompress(data)
        raw=json.loads(data.decode("utf-8-sig"))
        rows=find_rows(raw)
        if not rows or len(rows)<5: raise ValueError("Struktur sumber tidak memuat minimal lima baris data yang dikenali")
        records=[]; seen=set()
        for item in rows:
            if not isinstance(item,dict): continue
            row=normalize_row(item)
            if not (row["instansi"] or row["jabatan"] or row["pendidikan"]): continue
            key=norm_key(row["id"] or "|".join((row["instansi"],row["jabatan"],row["lokasi"],row["pendidikan"],row["prodi"])))
            if key and key not in seen: seen.add(key); records.append(row)
        if len(records)<5: raise ValueError("Data terbaca tetapi kolom instansi/jabatan/pendidikan tidak dikenali")
        stamp=datetime.datetime.now(datetime.timezone.utc).isoformat()
        payload={"source":"BKN/SSCASN public feed","fetched_at":stamp,"updated_at":stamp,"records_count":len(records),"records":records}
        write_json_atomic(OUT,payload)
        coverage = field_coverage(records)
        quality = {
            "source_fields": collect_source_fields(rows),
            "normalized_field_coverage": coverage,
            "total_quota": sum(row["kuota"] for row in records if row["kuota"] is not None)
                if coverage["kuota"] else None,
        }
        if not coverage["kuota"]:
            quality["warnings"] = [
                "Kolom kuota belum ditemukan di payload sumber; nilai disimpan null, bukan 0."
            ]
        set_status(True,message="Sinkronisasi berhasil",source_url=URL,data_quality=quality)
        print(f"OK: {len(records)} records; {OUT.stat().st_size} bytes; quota coverage {coverage['kuota']}/{len(records)}")
    except Exception as e:
        set_status(False,message=str(e),source_url=URL,snapshot_preserved=OUT.exists())
        print(f"ERROR: {e}",file=sys.stderr)
        raise

if __name__=="__main__": main()
