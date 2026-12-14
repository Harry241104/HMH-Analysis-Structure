"""Bagian umum aplikasi: nama, lokasi folder, pengaturan tersimpan, dan fungsi bantu kecil."""
import json
import os
import subprocess
import sys
from pathlib import Path

import morison_core as mc
from tema import FONT, FONT_MONO, MAC, WINDOWS   # noqa: F401  (dipakai modul lain)

NAMA_APLIKASI = 'HMH Analysis Structure'
JUDUL = NAMA_APLIKASI
VERSI = '2.0'
EKSTENSI_PROYEK = '.hmh'


def sumber(nama):
    """Lokasi file bawaan aplikasi (ikon dsb.), baik saat dijalankan dari kode maupun dari exe."""
    dasar = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parent))
    return dasar / nama


def folder_program():
    """Folder tempat aplikasi berada (dipakai untuk memuat input otomatis)."""
    if os.environ.get('HMH_FOLDER'):                      # diisi skrip jalankan di macOS
        return Path(os.environ['HMH_FOLDER'])
    if getattr(sys, 'frozen', False):
        exe = Path(sys.executable).resolve()
        for induk in exe.parents:                          # macOS: .../Nama.app/Contents/MacOS/Nama
            if induk.suffix == '.app':
                return induk.parent
        return exe.parent
    return Path(__file__).resolve().parent


def folder_output_awal():
    """Folder program bila bisa ditulisi, kalau tidak Documents/HMH Analysis Structure."""
    f = folder_program()
    if os.access(f, os.W_OK):
        return f
    alternatif = Path.home() / 'Documents' / NAMA_APLIKASI
    alternatif.mkdir(parents=True, exist_ok=True)
    return alternatif


def buka_file(path):
    """Buka file atau folder dengan aplikasi bawaan sistem operasi."""
    path = str(path)
    if WINDOWS:
        os.startfile(path)
    elif MAC:
        subprocess.Popen(['open', path])
    else:
        subprocess.Popen(['xdg-open', path])


def angka(teks, nama):
    t = str(teks).strip().replace(',', '.')
    try:
        return float(t)
    except ValueError:
        raise mc.InputError(f'"{nama}" harus diisi angka.') from None


# ---------------------------------------------------------------- pengaturan tersimpan
def file_pengaturan():
    if os.environ.get('HMH_PENGATURAN'):
        return Path(os.environ['HMH_PENGATURAN'])
    if WINDOWS:
        dasar = Path(os.environ.get('APPDATA', Path.home()))
    elif MAC:
        dasar = Path.home() / 'Library' / 'Application Support'
    else:
        dasar = Path.home() / '.config'
    return dasar / NAMA_APLIKASI / 'pengaturan.json'


def muat_pengaturan():
    try:
        data = json.loads(file_pengaturan().read_text(encoding='utf-8'))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def simpan_pengaturan(data):
    try:
        p = file_pengaturan()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding='utf-8')
    except Exception:
        pass                                    # gagal menyimpan pengaturan tidak boleh mengganggu pemakaian
