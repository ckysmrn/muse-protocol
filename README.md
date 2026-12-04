# Analisis Protokol Pendaftaran / Penukaran Kode Undangan muse.ai

Situs alat AI: https://fuse.tokenfly.shop
Grup diskusi: https://t.me/muihbb


Implementasi HTTP murni untuk alur pendaftaran dan penukaran kode undangan muse.ai, tanpa bergantung pada browser. Dokumen ini mencatat detail protokol yang didapat dengan membandingkan hasil tangkapan paket per kolom.

## Memulai Cepat

```bash
pip install -r requirements.txt
cp config.example.json config.json   # Isi email dan proxy opsional
python example_register.py
```

## Struktur Direktori

```
musepy/
  client.py    Klien protokol lengkap untuk pendaftaran + penukaran
  falco.py     Pelaporan telemetry perilaku (opsional)
  caa.py       Pelaporan event funnel pendaftaran (opsional)
example_register.py   Contoh ujung ke ujung
config.example.json   Template konfigurasi
```

## Alur Protokol

```
GET  /                                   Ambil cookie awal
POST /api/auth/native/restart            → 201 {csrf_token}
POST /api/auth/native/send-otp           → 201
POST /api/auth/native/confirm-otp        → 200 {registration_state:"completion_required"}
POST /api/auth/native/register-completion→ 200 {auth_meta_session:{frl_access_token, frl_account_id}}
POST /api/hatch/accept-tos               → 200 (aktivasi sesi, wajib)
GET  /api/hatch/invite                   → 200 berarti akun valid
POST /api/hatch/vm/wake                  → 200 (wajib, jika tidak penukaran salah dilaporkan invalid)
POST /api/hatch/stateful-sharing         → 200
POST /api/hatch/invite-code/redeem       → 200 {redemptionStatus:"redeemed"}
POST /api/hatch/invite                   → 200 {code} (ambil kode milik sendiri)
```

## Beberapa jebakan yang mudah terjadi

### 1. `confirm-otp` wajib membawa `supports_muse_link_transparency: true`

```json
{"otp_code":"123456","remember_device":true,"supports_muse_link_transparency":true}
```

### 2. Semantik kolom nama di `register-completion`

```json
{
  "date_of_birth": "1993-11-14",
  "first_name": "Saburo",     // Nama depan (given name)
  "last_name": "Kondo",      // Nama belakang (family name)
  "tos_content_version": "ntm_create_account:default_v1_meta_account_v3+docs_v2",
  "remember_device": true
}
```

`first_name` adalah nama depan, `last_name` adalah nama belakang, kebalikan dari intuisi. Tanggal lahir lebih dari sekitar 18 tahun yang lalu akan mengembalikan 403 — dengan sesi dan nama yang sama, hanya mengubah tanggal lahir dari 2013 menjadi 1993 sudah bisa mengubah 403 menjadi 200.

### 3. Body `restart` bukan objek kosong

```json
{"resume": false}
```

### 4. `accept-tos` adalah saklar aktivasi sesi

Setelah pendaftaran selesai, `GET /api/hatch/invite` akan mengembalikan 403. Harus memanggil `accept-tos` terlebih dahulu, dan `disclosure_text` harus diisi dengan teks pengungkapan lengkap dalam bahasa Jepang (bukan sembarang string), setelah itu invite baru mengembalikan 200.

### 5. Tidak memanggil `vm/wake` akan membuat penukaran salah dilaporkan

Jika langsung menukar tanpa memanggil `vm/wake`, kode yang valid sekalipun akan mengembalikan:

```json
{"success":false,"reason":"invalid","detail":"この招待コードは存在しません"}
```

Perlu mengambil `vmId` terlebih dahulu dari halaman yang sudah login:

```python
re.search(r'vmId[\\"]*:[\\"]*([0-9a-fA-F-]{36})', html)
```

### 6. Arti alasan gagal penukaran

| reason | Arti |
|---|---|
| `redeemed` | Berhasil |
| `already_redeemed` | Akun ini sudah pernah menukarkan satu kode |
| `used_up` | Kode tersebut sudah mencapai batas 30 kali penggunaan |
| `invalid` | Kode tidak ada, atau belum memanggil `vm/wake` |

## Cookie

Setelah pendaftaran berhasil, `hatch_sess` dikirim lewat header respons `register-completion` (sekitar 886 karakter), ini adalah kredensial untuk semua antarmuka hatch berikutnya. `hatch_vml` selama tahap pendaftaran selalu dalam keadaan dikosongkan (`Max-Age=0`), bukan item yang wajib.

## Penjelasan Telemetry

Frontend situs akan melaporkan dua jenis telemetry:

- **falco** (`POST /api/falco`) — metrik kinerja dan event interaksi bisnis, `machineId` tetap `not_set`
- **caa-events** (`POST /api/auth/caa-events`) — funnel pendaftaran, dilaporkan langkah demi langkah lewat `navigator.sendBeacon`, `waterfall_id` yang sama dipakai sepanjang alur

Keduanya tidak ikut menentukan pendaftaran, jika tidak ada pun alur tetap bisa berjalan. `musepy/falco.py` dan `musepy/caa.py` menyimpan implementasi lengkapnya, bisa dimatikan lewat konfigurasi.

## Keterangan

Proyek ini untuk penelitian dan pembelajaran protokol. Saat penggunaan nyata, patuhi ketentuan layanan situs target dan peraturan perundang-undangan setempat.
