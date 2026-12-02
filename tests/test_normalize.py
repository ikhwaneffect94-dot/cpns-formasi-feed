import json
from scripts.sync_formasi import normalize

def test_normalize_common_aliases():
    payload = normalize({"data":[
        {"id":1,"namaInstansi":"Instansi A","namaJabatan":"Pranata Komputer","namaPendidikan":"S-1","namaKualifikasiPendidikan":"Teknik Informatika","lokasiFormasi":"Banjarmasin","jumlahFormasi":3}
    ]})
    assert payload["count"] == 1
    row = payload["records"][0]
    assert row["instansi"] == "Instansi A"
    assert row["jabatan"] == "Pranata Komputer"
    assert row["prodi"] == "Teknik Informatika"
    assert row["jumlah_formasi"] == 3
