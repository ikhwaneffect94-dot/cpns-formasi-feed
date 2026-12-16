# CPNS Formasi Feed

Public-data synchronizer for the CAT CPNS formasi finder.

- Source: public BKN/SSCASN feed endpoint configured in `scripts/sync_formasi.py`.
- Schedule: GitHub Actions every hour at minute 17 (UTC).
- Output: compact public JSON at `data/formasi.json` plus `data/status.json`.
- No participant accounts, credentials, or CAT database are stored here.

## Important

This project consumes a public feed that is not documented with a stability guarantee by BKN. Workflow success and data freshness are shown in `data/status.json`. The workflow preserves the previous snapshot if source retrieval or parsing fails.

See `docs/SETUP.md` for deployment notes.


## Statistik pelamar dan submit BKN

- Pemeriksaan publikasi dilakukan dua kali sehari melalui GitHub Actions: 07:15 dan 19:15 WIB.
- Pemeriksaan mencari beberapa variasi query RSS dan memeriksa laporan dari daftar domain penerbit yang diizinkan.
- Snapshot hanya berubah apabila tanggal rekap, minimal 20 baris instansi, angka pelamar/submit, dan total agregat lolos validasi.
- Jika BKN belum menerbitkan rekap baru, angka lama tetap dipakai dan waktu pemeriksaan terakhir diperbarui di `data/instansi_stats_status.json`. Jadi tanggal snapshot publikasi dapat tetap lebih lama daripada waktu pemeriksaan otomatis.


## Statistik pelamar BKN — pemindaian otomatis 12 jam

- Pemeriksaan dilakukan pukul 07:15 dan 19:15 WIB (08:15 dan 20:15 WITA).
- Pemindai mendukung tabel HTML dan artikel berbentuk heading per instansi dengan label Pelamar/Submit.
- Snapshot hanya diterima bila seluruh 23 instansi berhasil dibaca; data lama tetap digunakan jika validasi gagal.
- Website mengambil snapshot dari GitHub dan memeriksa pembaruan cache setiap 15 menit setelah patch V51 dipasang.
