# Katalog cover game (SteamGridDB)

Repo ini membuat `catalog.json` berisi **tautan** cover tiap game. Aplikasi (Winlator) mengunduh JSON ini,
mencocokkan game di perangkat, lalu mengambil gambarnya sendiri. API key tidak pernah ada di aplikasi.

## Pasang (sekali saja)
1. Buat repo **publik** di GitHub, upload semua isi folder ini.
2. Ambil API key gratis di https://www.steamgriddb.com/profile/preferences/api
3. Di repo: **Settings > Secrets and variables > Actions > New repository secret**, nama `SGDB_API_KEY`, isi key tadi.
4. Tab **Actions** > "Build cover catalog" > **Run workflow**. Hasilnya otomatis di-commit sebagai `catalog.json`.
5. Di aplikasi, ubah `CATALOG_URL` di `CoverCatalog.java`:
   `https://raw.githubusercontent.com/USERNAME/NAMA_REPO/main/catalog.json`

## Menambah game
Edit `games.txt` (satu game per baris, lihat petunjuk di dalamnya), commit. Actions jalan sendiri dan
memperbarui katalog. Aplikasi mengambil katalog baru paling lama 12 jam kemudian, lalu mencoba ulang
game yang sebelumnya belum ketemu.

Tips akurasi: untuk game Steam isi `steam:APPID`; untuk game lama/non-Steam isi `year:` dan `exe:` (nama exe yang khas)
agar versi yang benar yang terpilih (mis. NFS Most Wanted 2005 `exe:speed.exe`).

## Catatan
- Yang disimpan hanya URL gambar di CDN SteamGridDB, bukan salinan gambar. Gambar di sana diunggah pengguna;
  periksa syarat penggunaan SteamGridDB sebelum membagikan aplikasi secara luas.
- Format `catalog.json`: `{ "version":1, "updatedMs":..., "games":[ {title, year, steam, sgdb, aliases[], exe[], cover, thumb, src} ] }`
