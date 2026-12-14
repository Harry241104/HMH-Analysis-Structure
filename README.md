# HMH Analysis Structure

**Analisis struktur rangka 2D & 3D akibat beban gelombang dan arus (persamaan Morison) dengan metode matriks kekakuan langsung.**

*Structural analysis of 2D/3D offshore frames under wave and current loading (Morison equation), using the direct stiffness method.*

![Model struktur 3D](docs/gambar/model_struktur_3d.png)

---

## Latar belakang

Program ini saya buat sebagai mahasiswa Teknik Kelautan untuk menghitung respons struktur lepas pantai sederhana (misalnya kaki jacket atau rangka terendam) terhadap beban gelombang dan arus. Awalnya berupa skrip MATLAB (`matlab/Coding_besar_rapi.m`), lalu saya kembangkan menjadi aplikasi desktop Python dengan antarmuka grafis, laporan otomatis, dan animasi gelombang.

## Fitur

- **Mode 2D** (rangka bidang X-Y, 3 DOF per joint) dan **mode 3D** (rangka ruang X-Y-Z, 6 DOF per joint, elemen balok-ruang 12 DOF).
- **Beban gelombang + arus** dengan persamaan Morison dalam bentuk vektor, berlaku untuk batang dengan orientasi apa pun (vertikal, horizontal, miring).
  - Kinematika partikel air teori gelombang linier (Airy), bilangan gelombang dari relasi dispersi (Newton-Raphson).
  - Profil arus power law.
  - Dapat ditinjau pada fase gelombang tertentu atau dicari fase yang paling kritis.
- **Beban tambahan**: beban titik pada joint dan beban merata trapesium pada elemen.
- **Hasil**: perpindahan joint, reaksi tumpuan, gaya ujung elemen, diagram momen/geser/aksial, bentuk deformasi, dan cek tegangan sederhana (von Mises) penampang pipa.
- **Animasi 3D** gelombang merambat melewati struktur, elemen diwarnai sesuai besar beban Morison; bisa disimpan sebagai GIF.
- **Keluaran** Excel yang rapi dan laporan PDF (tidak perlu Microsoft Excel terpasang).
- Input dari Excel (`joint.xlsx`, `member.xlsx`), template input otomatis, simpan/buka proyek (`.hmh`), tema terang/gelap.

| Animasi gelombang 3D | Tampilan tema gelap |
|---|---|
| ![Animasi 3D](docs/gambar/anim_gawang_3d.gif) | ![Tema gelap](docs/gambar/frame_jacket_dark.png) |

## Cara pakai (paling mudah, Windows)

1. Buka halaman [**Releases**](../../releases) dan unduh `HMH_Analysis_Structure_v2.1_Windows.zip` (berisi aplikasi, manual, dan contoh input).
2. Extract zip tersebut, lalu buka folder hasil extract.
3. Klik dua kali `HMH_Analysis_Structure_v2.1.exe`, pilih mode **2D** atau **3D**, isi parameter gelombang (H, T, kedalaman, Cm, Cd, arus), lalu klik analisis.

> Windows mungkin menampilkan peringatan SmartScreen karena aplikasi belum bertanda tangan digital. Pilih **More info → Run anyway**.

Panduan lengkap (format input, sistem sumbu, rumus, contoh): [`docs/Manual_Pengguna_HMH_Analysis_Structure.pdf`](docs/Manual_Pengguna_HMH_Analysis_Structure.pdf).

## Menjalankan dari kode sumber

Perlu Python 3.11 atau lebih baru. Jalankan perintah di bawah satu per satu (Enter setiap baris) di PowerShell atau Command Prompt, dari dalam folder `program_python`.

**Windows**

```powershell
py -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python morison_app.py
```

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python morison_app.py
```

Dua baris pertama cukup dijalankan sekali. Berikutnya, cukup baris terakhir untuk membuka program.

Membuat ulang file `.exe` (Windows):

```powershell
.venv\Scripts\pip install pyinstaller
.\bangun_exe.bat
```

## Format input singkat

| File | Kolom |
|---|---|
| `joint.xlsx` (3D) | No, x, y, z, kekangan dx dy dz Mx My Mz (1 = bebas, 0 = jepit), beban titik Fx Fy Fz Mx My Mz |
| `member.xlsx` (3D) | No, Joint 1, Joint 2, D luar (m), tebal (m), E (kPa), ν |
| `joint_2d.xlsx` | No, x, y, kekangan dx dy rz, beban titik Fx Fy M |
| `member_2d.xlsx` | No, Joint 1, Joint 2, D luar (m), tebal (m), E (kPa) |

Satuan: kN, m, kPa, s. Sumbu: Y = arah rambat gelombang, Z ke atas, z = 0 di muka air rata-rata (MWL).

## Struktur folder

```
program_python/   kode aplikasi (Python, Tkinter + matplotlib + numpy)
contoh_input/     contoh file Excel joint & member (2D dan 3D)
matlab/           versi awal program dalam MATLAB
docs/             manual pengguna dan gambar
```

## Batasan

Analisis statik linier pada satu fase gelombang. Belum mencakup efek dinamis, tekuk, tekanan hidrostatik, interaksi tanah-struktur, maupun faktor keamanan peraturan. Hasil cek tegangan bersifat sederhana dan untuk keperluan belajar.

## Lisensi

[MIT](LICENSE)
