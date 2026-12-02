#!/usr/bin/env python3
"""Fetch and normalize public BKN/SSCASN formasi data.

The upstream endpoint is a public feed discovered from the BKN recruitment portal.
It is not a documented API with a stability/SLA guarantee; failures preserve the
last committed snapshot.
"""
from __future__ import annotations
import json, os, sys, tempfile, urllib.request, urllib.error, gzip, hashlib, datetime
from pathlib import Path
from typing import Any

URL = os.environ.get(
    "BKN_FORMASI_URL",
    "https://api-rekrutmen.bkn.go.id/portal/api/spf/01a1f6d0-b9de-7098-8ffc-ea929f5ad285",
)
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "formasi.json"
STATUS = DATA / "status.json"
MAX_BYTES = int(os.environ.get("MAX_FEED_BYTES", "120000000"))

def pick(d: dict, *keys: str, default=""):
    for k in keys:
        v = d.get(k)
        if v is not None and v != "":
            return v
    return default

def normalize(raw: Any) -> dict:
    if isinstance(raw, list):
        rows = raw
    elif isinstance(raw, dict):
        rows = pick(raw, "data", "result", "results", "items", default=[])
        if isinstance(rows, dict):
            rows = pick(rows, "data", "items", "results", default=[])
    else:
        rows = []
    if not isinstance(rows, list):
        raise ValueError("Struktur sumber tidak memuat array data yang dikenali")
    out = []
    for x in rows:
        if not isinstance(x, dict):
            continue
        # Preserve upstream fields for traceability while normalizing common
        # fields consumed by the PHP formasi finder.
        row = {
            "id": str(pick(x, "id", "kode", "formasi_id", "id_formasi")),
            "instansi": str(pick(x, "namaInstansi", "nama_instansi", "instansi", "unorNama", "nama_unor")),
            "jabatan": str(pick(x, "namaJabatan", "nama_jabatan", "jabatan", "jabatanNama")),
            "pendidikan": str(pick(x, "namaPendidikan", "pendidikan", "jenjangPendidikan", "jenjang_pendidikan")),
            "prodi": str(pick(x, "namaKualifikasiPendidikan", "program_studi", "prodi", "kualifikasiPendidikan", "jurusan")),
            "lokasi": str(pick(x, "lokasiFormasi", "lokasi", "namaLokasi", "penempatan", "unorNama")),
            "jenis_formasi": str(pick(x, "jenisFormasi", "jenis_formasi", "formasi")),
            "jumlah_formasi": pick(x, "jumlahFormasi", "jumlah_formasi", "kuota", "alokasi", default=0),
            "gaji_min": pick(x, "gajiMinimal", "gaji_min", "gajiMin", default=""),
            "gaji_max": pick(x, "gajiMaksimal", "gaji_max", "gajiMax", default=""),
            "persyaratan": str(pick(x, "persyaratan", "syarat", "keterangan", "deskripsi")),
            "raw": x,
        }
        if row["instansi"] or row["jabatan"] or row["prodi"]:
            out.append(row)
    if not out:
        raise ValueError("Feed terbaca tetapi tidak ada baris yang cocok dengan skema formasi")
    return {"source":"BKN/SSCASN public feed","fetched_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),"count":len(out),"records":out}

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
    state = {
        "ok": ok,
        "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "count": previous.get("count", 0),
        "sha256": previous.get("sha256", ""),
        **extra,
    }
    if ok and OUT.exists():
        payload = OUT.read_bytes()
        state["count"] = json.loads(payload).get("count", 0)
        state["sha256"] = hashlib.sha256(payload).hexdigest()
    write_json_atomic(STATUS, state)

def main():
    req = urllib.request.Request(URL, headers={
        "User-Agent":"CPNS-Formasi-Feed/1.0 (+public data catalogue)",
        "Accept":"application/json",
        "Accept-Encoding":"gzip",
    })
    try:
        with urllib.request.urlopen(req, timeout=90) as response:
            data = response.read(MAX_BYTES + 1)
            if len(data) > MAX_BYTES:
                raise ValueError(f"Feed melebihi batas aman {MAX_BYTES} byte")
            if response.headers.get("Content-Encoding","").lower() == "gzip":
                data = gzip.decompress(data)
        raw = json.loads(data.decode("utf-8-sig"))
        payload = normalize(raw)
        write_json_atomic(OUT, payload)
        set_status(True, message="Sinkronisasi berhasil", source_url=URL)
        print(f"OK: {payload['count']} records")
    except Exception as e:
        set_status(False, message=str(e), source_url=URL, snapshot_preserved=OUT.exists())
        print(f"ERROR: {e}", file=sys.stderr)
        # Fail workflow so the red/green indicator reflects the actual source.
        raise

if __name__ == "__main__":
    main()
