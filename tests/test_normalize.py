import unittest

from scripts.sync_formasi import find_rows, normalize_row, number


class NormalizeTests(unittest.TestCase):
    def test_common_aliases(self):
        row = normalize_row({
            "id": "row-001",
            "namaInstansi": "Instansi A",
            "namaJabatan": "Pranata Komputer",
            "namaPendidikan": "S-1",
            "namaKualifikasiPendidikan": "Teknik Informatika",
            "lokasiFormasi": "Banjarmasin",
            "jumlahFormasi": 3,
            "jenisPengadaan": "CPNS",
            "jumlah": 12,
            "penghasilan_min": "Rp 5.000.000",
            "penghasilan_max": "Rp 8.000.000",
            "persyaratan": "Wajib melampirkan sertifikat",
        })
        self.assertEqual(row["id"], "row-001")
        self.assertEqual(row["instansi"], "Instansi A")
        self.assertEqual(row["jabatan"], "Pranata Komputer")
        self.assertEqual(row["lokasi"], "Banjarmasin")
        self.assertEqual(row["pendidikan"], "S-1")
        self.assertEqual(row["prodi"], "Teknik Informatika")
        self.assertEqual(row["kuota"], 12)
        self.assertEqual(row["jenis"], "CPNS")
        self.assertEqual(row["kuota"], 12)
        self.assertEqual(row["gaji_min"], 5000000)
        self.assertEqual(row["gaji_max"], 8000000)
        self.assertEqual(row["syarat"], "Wajib melampirkan sertifikat")

    def test_missing_numeric_fields_are_unknown_not_zero(self):
        row = normalize_row({
            "id": "row-002",
            "namaInstansi": "Instansi B",
            "namaJabatan": "Analis",
            "namaPendidikan": "S-1",
        })
        self.assertIsNone(row["kuota"])
        self.assertIsNone(row["gaji_min"])
        self.assertIsNone(row["gaji_max"])
        self.assertIsNone(row["jumlah_pelamar"])

    def test_explicit_zero_is_preserved(self):
        self.assertEqual(number("0"), 0)
        row = normalize_row({"namaInstansi": "Instansi C", "jumlahFormasi": 0})
        self.assertEqual(row["kuota"], 0)

    def test_find_rows_in_nested_response(self):
        rows = [{"id": "one", "namaInstansi": "Instansi"}]
        self.assertEqual(find_rows({"result": {"data": rows}}), rows)


if __name__ == "__main__":
    unittest.main()
