"""Keluaran tambahan: sheet Excel (gaya dalam & tegangan), laporan PDF, dan template input."""
import datetime
import math
from pathlib import Path

import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from openpyxl import Workbook, load_workbook

import gambar
import morison_output as mo
import pasca
from tema import palet
from ui_umum import NAMA_APLIKASI, VERSI

A4 = (8.27, 11.69)
BIRU = '#1F4E79'


# ---------------------------------------------------------------- sheet Excel tambahan
def tambah_sheet(path, model, teg, izin):
    """Menambahkan sheet 'Gaya Dalam Maks' dan 'Tegangan' di belakang sheet hasil yang sudah ada."""
    wb = load_workbook(path)
    isi = []
    for el in model.elemen:
        g = pasca.gaya_dalam(el, 41)
        if model.dim == 3:
            isi.append([el.no, el.j1, el.j2, el.L, g['N'][0], np.abs(g['Vy']).max(), np.abs(g['Vz']).max(),
                        abs(g['T'][0]), np.abs(g['My']).max(), np.abs(g['Mz']).max(),
                        np.hypot(g['My'], g['Mz']).max()])
        else:
            isi.append([el.no, el.j1, el.j2, el.L, g['N'][0], g['Vy'].min(), g['Vy'].max(),
                        g['Mz'].min(), g['Mz'].max()])
    if model.dim == 3:
        header = ['Elemen', 'Joint 1', 'Joint 2', 'L (m)', 'N (kN)', '|Vy| maks (kN)', '|Vz| maks (kN)',
                  '|T| (kN.m)', '|My| maks (kN.m)', '|Mz| maks (kN.m)', 'M resultan maks (kN.m)']
        fmt = [mo.F0] * 3 + [mo.F3] * 8
    else:
        header = ['Elemen', 'Joint 1', 'Joint 2', 'L (m)', 'N (kN)', 'V min (kN)', 'V maks (kN)',
                  'M min (kN.m)', 'M maks (kN.m)']
        fmt = [mo.F0] * 3 + [mo.F3] * 6
    daftar = [mo.lembar('Gaya Dalam Maks', 'GAYA DALAM MAKSIMUM PER ELEMEN',
                        'N tarik positif; nilai di sepanjang elemen (41 titik), termasuk pengaruh beban merata',
                        [], header, isi, fmt)]
    isi = [[b['no'], b['N'], b['M'], b['V'], b['s_aksial'], b['s_lentur'], b['s_gab'], b['tau'], b['vm'],
            b['rasio'], 'OK' if b['rasio'] <= 1 else 'MELEBIHI'] for b in teg]
    daftar.append(mo.lembar(
        'Tegangan', 'CEK TEGANGAN SEDERHANA',
        f'Tegangan izin = {izin:g} MPa; sigma = |N|/A + M/W, tau = 2V/A + T.r/J, von Mises = akar(sigma^2 + 3 tau^2); '
        'tanpa tekuk dan faktor keamanan peraturan', [],
        ['Elemen', 'N (kN)', 'M maks (kN.m)', 'V maks (kN)', 'sigma aksial (MPa)', 'sigma lentur (MPa)',
         'sigma gabungan (MPa)', 'tau maks (MPa)', 'von Mises (MPa)', 'Rasio', 'Status'],
        isi, [mo.F0] + [mo.F3] * 9 + [mo.FG]))
    for s in daftar:
        if s['nama'] in wb.sheetnames:
            del wb[s['nama']]
        mo._tulis_lembar(wb.create_sheet(s['nama']), s)
    wb.save(path)


# ---------------------------------------------------------------- laporan PDF
def _citra(fungsi, ukuran=(8, 5.2), dpi=170):
    """Render satu gambar (tema terang) menjadi citra untuk ditempel di halaman laporan."""
    fig = Figure(figsize=ukuran)
    fungsi(fig)
    canvas = FigureCanvasAgg(fig)
    fig.set_dpi(dpi)
    canvas.draw()
    return np.asarray(canvas.buffer_rgba())


def _halaman(judul, nomor):
    fig = Figure(figsize=A4)
    fig.patches.append(Rectangle((0, 0.945), 1, 0.055, transform=fig.transFigure, facecolor=BIRU,
                                 edgecolor='none'))
    fig.text(0.06, 0.972, NAMA_APLIKASI, color='white', fontsize=13, fontweight='bold', va='center')
    fig.text(0.94, 0.972, judul, color='white', fontsize=10, va='center', ha='right')
    fig.text(0.94, 0.025, f'Halaman {nomor}', color='#666666', fontsize=8, ha='right')
    fig.text(0.06, 0.025, f'{NAMA_APLIKASI} v{VERSI}', color='#666666', fontsize=8)
    return fig


def _tempel(fig, citra, kotak):
    ax = fig.add_axes(kotak)
    ax.imshow(citra)
    ax.axis('off')


def _halaman_tabel(pdf, nomor, judul, kolom, baris, per_halaman=42):
    for awal in range(0, max(len(baris), 1), per_halaman):
        potong = baris[awal:awal + per_halaman]
        fig = _halaman(judul + (f' (lanjutan)' if awal else ''), nomor)
        ax = fig.add_axes((0.05, 0.06, 0.90, 0.86))
        ax.axis('off')
        ukuran = 7.5 if len(kolom) <= 9 else (6.2 if len(kolom) <= 12 else 5.0)
        tb = ax.table(cellText=[[str(v) for v in b] for b in potong] or [['-'] * len(kolom)], colLabels=list(kolom),
                      loc='upper center', cellLoc='center')
        tb.auto_set_font_size(False)
        tb.set_fontsize(ukuran)
        tb.scale(1, 1.25)
        for (r, c), sel in tb.get_celld().items():
            sel.set_edgecolor('#B5BBC4')
            sel.set_linewidth(0.4)
            if r == 0:
                sel.set_facecolor(BIRU)
                sel.set_text_props(color='white', fontweight='bold')
            elif r % 2 == 0:
                sel.set_facecolor('#F2F4F7')
        pdf.savefig(fig)
        nomor += 1
    return nomor


def buat_pdf(path, model, info):
    """Laporan PDF: data & ringkasan, gambar model, deformasi, diagram, dan tabel hasil."""
    pal = palet('light')
    p, teg = info['p'], info['teg']
    r = pasca.ringkasan(model)
    d = p['d'] if p else None
    with PdfPages(path) as pdf:
        # ---- halaman 1: data + ringkasan + model
        fig = _halaman('Laporan analisis struktur', 1)
        fig.text(0.06, 0.915, info['judul'], fontsize=15, fontweight='bold', color=BIRU)
        fig.text(0.06, 0.895, datetime.datetime.now().strftime('Dibuat %d-%m-%Y %H:%M'), fontsize=8.5, color='#666666')
        data = [f"File joint  : {Path(info['file_joint']).name}", f"File member : {Path(info['file_member']).name}",
                f'Jumlah joint / elemen : {len(model.XYZ)} / {len(model.elemen)}']
        if p:
            data.append('Gelombang   : T = {T:g} s, H = {H:g} m, d = {d:g} m, Cm = {Cm:g}, Cd = {Cd:g}'.format(**p)
                        + f", t = {info['t']:g} s")
            if 'U0' in p:
                data.append(f"Arus        : U0 = {p['U0']:g} m/s, n = {p['n']:g}")
            if info.get('k'):
                data.append(f"Panjang gelombang L = {2 * math.pi / info['k']:.3f} m")
        else:
            data.append('Gelombang   : tidak aktif')
        if info['beban']:
            data += ['Beban tambahan dari aplikasi:'] + [f'   {b}' for b in info['beban'][:8]]
        else:
            data.append('Beban tambahan dari aplikasi: tidak ada')
        if len(info['beban']) > 8:
            data.append(f"   ... dan {len(info['beban']) - 8} beban lain")
        fig.text(0.06, 0.875, 'DATA ANALISIS', fontsize=10, fontweight='bold', va='top')
        fig.text(0.06, 0.855, '\n'.join(data), fontsize=8.5, va='top', family='monospace', linespacing=1.5)
        b = max(teg, key=lambda x: x['vm'])
        Rt = r['R_total']
        ix = [0, 1, 2] if model.dim == 3 else [0, 1]
        hasil = [f"Perpindahan maks         : {1000 * r['d_maks']:.3f} mm  (Joint {r['j_d']})",
                 f"Gaya geser dasar         : {r['geser_dasar']:.2f} kN",
                 'Total reaksi             : ' + ', '.join(f"{'XYZ'[i]} = {Rt[i]:.2f} kN" for i in ix),
                 f"Momen lentur maks elemen : {r['M_elemen']:.2f} kN.m  (Elemen {r['e_M']})",
                 f"Tegangan von Mises maks  : {b['vm']:.2f} MPa  (Elemen {b['no']}), rasio {b['rasio']:.3f} "
                 f"terhadap izin {info['izin']:g} MPa"]
        y = 0.855 - 0.0175 * len(data) - 0.02
        fig.text(0.06, y, 'HASIL UTAMA', fontsize=10, fontweight='bold', va='top')
        fig.text(0.06, y - 0.02, '\n'.join(hasil), fontsize=8.5, va='top', family='monospace', linespacing=1.5)
        tinggi = y - 0.02 - 0.0175 * len(hasil) - 0.08
        _tempel(fig, _citra(lambda f: gambar.gambar_model(f, model, pal, d=d, judul='Model dan beban'), (8, 6.2)),
                (0.05, 0.05, 0.90, tinggi))
        pdf.savefig(fig)

        # ---- halaman 2: deformasi + diagram
        fig = _halaman('Deformasi dan gaya dalam', 2)
        _tempel(fig, _citra(lambda f: gambar.gambar_deformasi(f, model, pal, None, d)), (0.05, 0.50, 0.90, 0.43))
        if model.dim == 2:
            _tempel(fig, _citra(lambda f: gambar.gambar_diagram(f, model, pal, 'M')), (0.05, 0.06, 0.90, 0.43))
            pdf.savefig(fig)
            fig = _halaman('Gaya dalam', 3)
            _tempel(fig, _citra(lambda f: gambar.gambar_diagram(f, model, pal, 'V')), (0.05, 0.50, 0.90, 0.43))
            _tempel(fig, _citra(lambda f: gambar.gambar_diagram(f, model, pal, 'N')), (0.05, 0.06, 0.90, 0.43))
            pdf.savefig(fig)
            nomor = 4
        else:
            _tempel(fig, _citra(lambda f: gambar.gambar_diagram_elemen(f, model, pal, r['e_M'])),
                    (0.05, 0.06, 0.90, 0.43))
            pdf.savefig(fig)
            nomor = 3

        # ---- tabel
        for nama in ('Reaksi tumpuan', 'Perpindahan', 'Gaya ujung lokal'):
            kolom, baris, _ = info['tabel'][nama]
            nomor = _halaman_tabel(pdf, nomor, nama, kolom, baris)
        kolom = ['Elemen', 'N (kN)', 'M maks (kN.m)', 'V maks (kN)', 'sigma aksial', 'sigma lentur', 'sigma gab.',
                 'tau maks', 'von Mises (MPa)', 'Rasio', 'Status']
        baris = [[x['no'], f"{x['N']:.2f}", f"{x['M']:.2f}", f"{x['V']:.2f}", f"{x['s_aksial']:.2f}",
                  f"{x['s_lentur']:.2f}", f"{x['s_gab']:.2f}", f"{x['tau']:.2f}", f"{x['vm']:.2f}",
                  f"{x['rasio']:.3f}", 'OK' if x['rasio'] <= 1 else 'MELEBIHI'] for x in teg]
        _halaman_tabel(pdf, nomor, f"Cek tegangan sederhana (izin {info['izin']:g} MPa, tanpa tekuk)", kolom, baris)


# ---------------------------------------------------------------- template input
def buat_template(folder, dim):
    """Menulis template joint & member (contoh portal sederhana). Tidak menimpa file yang sudah ada."""
    folder = Path(folder)
    if dim == 3:
        nj, nm = 'joint_template.xlsx', 'member_template.xlsx'
        hj = ['No', 'x', 'y', 'z', 'dx', 'dy', 'dz', 'rx', 'ry', 'rz', 'Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz']
        joint = [[1, 0, 0, -20, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0], [2, 0, 0, -5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0],
                 [3, 8, 0, -5, 1, 1, 1, 1, 1, 1, 0, 0, 0, 0, 0, 0], [4, 8, 0, -20, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]]
        hm = ['No', 'Joint 1', 'Joint 2', 'Diameter Luar (m)', 'Tebal (m)', 'E (kPa)', 'v']
        member = [[1, 1, 2, 1.0, 0.03, 2e8, 0.3], [2, 2, 3, 1.0, 0.03, 2e8, 0.3], [3, 4, 3, 1.0, 0.03, 2e8, 0.3]]
        petunjuk = ['Template input 3D - HMH Analysis Structure',
                    'Sumbu: X horizontal, Y = arah gelombang & arus, Z ke atas (z = 0 di muka air rata-rata).',
                    'Kolom dx..rz: 1 = bebas, 0 = dikekang. Contoh jepit = 0 0 0 0 0 0, sendi = 0 0 0 1 1 1.',
                    'Kolom Fx..Mz: beban titik pada joint (kN, kN.m) arah sumbu global.',
                    'Satu baris = satu joint. Baris pertama (judul) jangan dihapus. Sel kosong dianggap 0.']
    else:
        nj, nm = 'joint_2d_template.xlsx', 'member_2d_template.xlsx'
        hj = ['No', 'x', 'y', 'dx', 'dy', 'rz', 'Fx', 'Fy', 'M']
        joint = [[1, 0, 0, 0, 0, 1, 0, 0, 0], [2, 3, 0, 1, 1, 1, 0, -50, 0], [3, 6, 0, 1, 0, 1, 0, 0, 0]]
        hm = ['No', 'Joint 1', 'Joint 2', 'Diameter Luar (m)', 'Tebal (m)', 'E (kPa)']
        member = [[1, 1, 2, 0.5, 0.02, 2e8], [2, 2, 3, 0.5, 0.02, 2e8]]
        petunjuk = ['Template input 2D - HMH Analysis Structure',
                    'Sumbu: X horizontal (arah gelombang), Y vertikal ke atas (y = 0 di muka air rata-rata).',
                    'Kolom dx dy rz: 1 = bebas, 0 = dikekang. Jepit = 0 0 0, sendi = 0 0 1, rol = 1 0 1.',
                    'Kolom Fx Fy M: beban titik pada joint (kN, kN.m); M positif berlawanan arah jarum jam.',
                    'Satu baris = satu joint. Baris pertama (judul) jangan dihapus. Sel kosong dianggap 0.']
    hasil = []
    for nama, header, data, catatan in ((nj, hj, joint, petunjuk),
                                        (nm, hm, member, ['Joint 1 -> Joint 2 menentukan arah sumbu lokal x elemen.',
                                                          'Penampang pipa: diameter luar dan tebal dalam meter, E dalam kPa.'])):
        p = folder / nama
        i = 1
        while p.exists():
            i += 1
            p = folder / nama.replace('.xlsx', f'_{i}.xlsx')
        wb = Workbook()
        ws = wb.active
        ws.title = 'Data'
        ws.append(header)
        for b in data:
            ws.append(b)
        wp = wb.create_sheet('Petunjuk')
        for baris in catatan:
            wp.append([baris])
        wp.column_dimensions['A'].width = 110
        wb.save(p)
        hasil.append(p)
    return hasil
