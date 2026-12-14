"""Output: file Excel rapi (openpyxl, tanpa perlu Microsoft Excel) dan gambar struktur."""
import math

import numpy as np
from matplotlib.figure import Figure
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from morison_core import T_FASE, status_tumpuan

# ---------------------------------------------------------------- gaya tampilan
BIRU_TUA, BIRU_MUDA, BIRU_GRUP = '1F4E79', 'DDEBF7', 'BDD7EE'
ABU, KUNING, GARIS = 'F2F2F2', 'FFF2CC', 'A6A6A6'
F3, F0, FE, FG = '0.000', '0', '0.000E+00;-0.000E+00;0', 'General'

_tipis = Side(style='thin', color=GARIS)
BORDER = Border(left=_tipis, right=_tipis, top=_tipis, bottom=_tipis)
GAYA_KOL = ['Fx (kN)', 'Fy (kN)', 'Fz (kN)', 'Mx (kN.m)', 'My (kN.m)', 'Mz (kN.m)']


def _isi(v):
    """numpy -> tipe Python biasa untuk openpyxl."""
    if isinstance(v, (np.floating, float)):
        return float(v)
    if isinstance(v, (np.integer, int)) and not isinstance(v, bool):
        return int(v)
    return v


def lembar(nama, judul, catatan, grup, header, isi, fmt, seksi=(), kiri=(), total=False):
    """grup: [(teks, kolom awal, kolom akhir), ...] (1-based) di atas header."""
    return dict(nama=nama, judul=judul, catatan=catatan, grup=grup, header=header,
                isi=[[_isi(v) for v in baris] for baris in isi], fmt=fmt,
                seksi=seksi, kiri=kiri, total=total)


def _tulis_lembar(ws, s):
    nK, nB = len(s['header']), len(s['isi'])
    rh = 4 + (1 if s['grup'] else 0)                # baris header
    rA = rh + nB
    ws.sheet_view.showGridLines = False

    ws['A1'] = s['judul']
    ws['A1'].font = Font(name='Calibri', size=14, bold=True, color=BIRU_TUA)
    ws['A2'] = s['catatan']
    ws['A2'].font = Font(name='Calibri', size=11, italic=True, color='595959')

    for teks, c1, c2 in s['grup']:
        ws.cell(rh - 1, c1, teks)
        for c in range(c1, c2 + 1):
            sel = ws.cell(rh - 1, c)
            sel.font = Font(name='Calibri', bold=True)
            sel.fill = PatternFill('solid', fgColor=BIRU_GRUP)
            sel.alignment = Alignment(horizontal='center')
            sel.border = BORDER
        ws.merge_cells(start_row=rh - 1, start_column=c1, end_row=rh - 1, end_column=c2)

    for c, teks in enumerate(s['header'], start=1):
        sel = ws.cell(rh, c, teks)
        sel.font = Font(name='Calibri', bold=True, color='FFFFFF')
        sel.fill = PatternFill('solid', fgColor=BIRU_TUA)
        sel.alignment = Alignment(horizontal='center', vertical='center')
        sel.border = BORDER
    ws.row_dimensions[rh].height = 22

    for i, baris in enumerate(s['isi']):
        r = rh + 1 + i
        zebra = (i % 2 == 1)
        bagian = (i + 1) in s['seksi']
        akhir = s['total'] and i == nB - 1
        for c in range(1, nK + 1):
            v = baris[c - 1] if c - 1 < len(baris) else None
            sel = ws.cell(r, c, v if v != '' else None)
            sel.number_format = s['fmt'][c - 1]
            sel.font = Font(name='Calibri', bold=bagian or akhir)
            sel.border = BORDER
            if c in s['kiri'] and not bagian:
                sel.alignment = Alignment(horizontal='left', indent=1)
            elif bagian and c == 1:
                sel.alignment = Alignment(horizontal='left')
            else:
                sel.alignment = Alignment(horizontal='center')
            if akhir:
                sel.fill = PatternFill('solid', fgColor=KUNING)
                sel.border = Border(left=_tipis, right=_tipis, bottom=_tipis,
                                    top=Side(style='double', color=GARIS))
            elif bagian:
                sel.fill = PatternFill('solid', fgColor=BIRU_MUDA)
            elif zebra:
                sel.fill = PatternFill('solid', fgColor=ABU)

    # lebar kolom: perkiraan autofit dari header s.d. isi (judul & catatan tidak ikut)
    for c in range(1, nK + 1):
        teks = [str(s['header'][c - 1])]
        for baris in s['isi']:
            v = baris[c - 1] if c - 1 < len(baris) else None
            if isinstance(v, float):
                fmt = s['fmt'][c - 1]
                if fmt == F3:
                    v = f'{v:.3f}'
                elif fmt == '0.00':
                    v = f'{v:.2f}'
                elif fmt == FE:
                    v = f'{v:.3E}'
                else:
                    v = f'{v:.6g}'
            teks.append('' if v is None else str(v))
        ws.column_dimensions[get_column_letter(c)].width = max(max(len(t) for t in teks) * 1.1 + 2, 10)

    ws.freeze_panes = f'A{rh + 1}'


def _bulat(v, sig=5):
    """Seperti round(v, 5, 'significant') di MATLAB."""
    if v == 0 or not math.isfinite(v):
        return v
    return round(v, sig - int(math.floor(math.log10(abs(v)))) - 1)


def tulis_excel(path, h):
    """Menulis 6 sheet hasil, sama dengan versi MATLAB."""
    joint, member = h.joint, h.member
    nJ, nM = joint.shape[0], member.shape[0]
    XYZ, bebas = joint[:, 1:4], h.bebas
    p = h.param
    status = [status_tumpuan(bebas[j]) for j in range(nJ)]
    j_tump = [j + 1 for j in range(nJ) if not bebas[j].all()]
    P, R, tm = h.perpindahan, h.reaksi, h.tabel_morison

    # --- RINGKASAN
    jdx = int(np.argmax(np.hypot(P[:, 0], P[:, 1])))
    jdz = int(np.argmax(np.abs(P[:, 2])))
    jM = int(np.argmax(np.hypot(R[:, 3], R[:, 4])))
    iq = int(np.argmax(tm[:, 9]))
    Rtot = R.sum(axis=0)
    ringkas = [
        ['DATA GELOMBANG & ARUS', None, ''],
        ['Periode gelombang T', p['T'], 's'],
        ['Tinggi gelombang H', p['H'], 'm'],
        ['Kedalaman perairan d', p['d'], 'm'],
        ['Panjang gelombang L', 2 * math.pi / h.k, 'm'],
        ['Bilangan gelombang k', h.k, 'rad/m'],
        ['Koefisien massa Cm', p['Cm'], '-'],
        ['Koefisien drag Cd', p['Cd'], '-'],
        ['Kecepatan arus permukaan U0', p['U0'], 'm/s'],
        ['Eksponen power law n', p['n'], '-'],
        ['DATA STRUKTUR', None, ''],
        ['Jumlah joint', nJ, 'buah'],
        ['Jumlah elemen', nM, 'buah'],
        ['Jumlah joint tumpuan', len(j_tump), 'buah'],
        ['Jumlah DOF bebas', h.nDOF, '-'],
        ['HASIL UTAMA', None, ''],
        [f'Perpindahan horizontal maks. (Joint {jdx + 1})', 1000 * np.hypot(P[jdx, 0], P[jdx, 1]), 'mm'],
        [f'Perpindahan vertikal maks. (Joint {jdz + 1})', 1000 * abs(P[jdz, 2]), 'mm'],
        ['Total reaksi arah X', Rtot[0], 'kN'],
        ['Total reaksi arah Y', Rtot[1], 'kN'],
        ['Total reaksi arah Z', Rtot[2], 'kN'],
        [f'Momen tumpuan maks. (Joint {jM + 1})', np.hypot(R[jM, 3], R[jM, 4]), 'kN.m'],
        [f'Beban Morison normal maks. (Elemen {iq // 2 + 1})', tm[iq, 9], 'kN/m']]
    for baris in ringkas:
        if baris[1] is not None:
            v = float(baris[1])
            baris[1] = int(v) if v.is_integer() else _bulat(v)

    semua = [lembar('Ringkasan', 'RINGKASAN ANALISIS STRUKTUR',
                    f"Beban gelombang Airy + arus (Morison), fase t = {p.get('t', T_FASE):g} s", [],
                    ['Parameter', 'Nilai', 'Satuan'], ringkas, [FG, FG, FG],
                    seksi=(1, 11, 16), kiri=(1,))]

    # --- PERPINDAHAN
    isi = [[j + 1, *XYZ[j], status[j], *(1000 * P[j, 0:3]), *P[j, 3:6]] for j in range(nJ)]
    semua.append(lembar('Perpindahan', 'PERPINDAHAN JOINT',
                        'Koordinat global; translasi dalam mm, rotasi dalam radian',
                        [('Koordinat', 2, 4), ('Translasi', 6, 8), ('Rotasi', 9, 11)],
                        ['Joint', 'x (m)', 'y (m)', 'z (m)', 'Tumpuan', 'dx (mm)', 'dy (mm)', 'dz (mm)',
                         'rx (rad)', 'ry (rad)', 'rz (rad)'],
                        isi, [F0, '0.00', '0.00', '0.00', FG] + [F3] * 3 + [FE] * 3))

    # --- REAKSI TUMPUAN
    isi = [[j, status[j - 1], *R[j - 1]] for j in j_tump] + [['TOTAL', '', *Rtot]]
    semua.append(lembar('Reaksi Tumpuan', 'REAKSI TUMPUAN',
                        'Gaya dari tumpuan ke struktur, arah sumbu global', [],
                        ['Joint', 'Tumpuan'] + GAYA_KOL, isi, [F0, FG] + [F3] * 6, total=True))

    # --- GAYA UJUNG ELEMEN
    kol = ['Elemen', 'Joint 1', 'Joint 2'] + GAYA_KOL + GAYA_KOL
    grup = [('Ujung 1', 4, 9), ('Ujung 2', 10, 15)]
    fmt = [F0] * 3 + [F3] * 12
    for nama, judul, cat, gaya in (
            ('Gaya Ujung Lokal', 'GAYA UJUNG ELEMEN - SUMBU LOKAL',
             'Gaya yang bekerja pada ujung elemen, arah sumbu lokal elemen', h.gaya_lokal),
            ('Gaya Ujung Global', 'GAYA UJUNG ELEMEN - SUMBU GLOBAL',
             'Gaya yang bekerja pada ujung elemen, arah sumbu global', h.gaya_global)):
        isi = [[e + 1, int(member[e, 1]), int(member[e, 2]), *gaya[e]] for e in range(nM)]
        semua.append(lembar(nama, judul, cat, grup, kol, isi, fmt))

    # --- BEBAN MORISON
    isi = []
    for r in tm:
        e, s = int(r[0]), int(r[1])
        isi.append([e, s, int(member[e - 1, s]), *r[2:10]])
    semua.append(lembar('Beban Morison', 'BEBAN MORISON PADA UJUNG ELEMEN',
                        'q = beban per satuan panjang (global); q normal = resultan tegak lurus batang', [],
                        ['Elemen', 'Ujung', 'Joint', 'z (m)', 'u (m/s)', 'ay (m/s^2)', 'u arus (m/s)',
                         'qX (kN/m)', 'qY (kN/m)', 'qZ (kN/m)', 'q normal (kN/m)'],
                        isi, [F0] * 3 + ['0.00'] + [F3] * 7))

    wb = Workbook()
    wb.remove(wb.active)
    for s in semua:
        _tulis_lembar(wb.create_sheet(s['nama']), s)
    wb.save(path)


def tulis_excel_2d(path, h):
    """Output struktur 2D: gaya ujung lokal, gaya ujung global, perpindahan, reaksi tumpuan."""
    from struktur2d import status_tumpuan_2d
    joint, member = h.joint, h.member
    nJ, nM = joint.shape[0], member.shape[0]
    status = [status_tumpuan_2d(h.bebas[j]) for j in range(nJ)]
    beban_teks = ('beban gelombang AKTIF (T = {T:g} s, H = {H:g} m, d = {d:g} m, Cm = {Cm:g}, Cd = {Cd:g})'
                  .format(**h.gelombang) if h.gelombang else 'beban gelombang TIDAK aktif')
    kol = ['Elemen', 'Joint 1', 'Joint 2']
    grup = [('Ujung 1', 4, 6), ('Ujung 2', 7, 9)]
    fmt = [F0] * 3 + [F3] * 6
    semua = []
    for nama, judul, cat, gaya, sub in (
            ('Gaya Ujung Lokal', 'GAYA UJUNG ELEMEN - SUMBU LOKAL (2D)',
             "Gaya pada ujung elemen; N searah x' (aksial), V searah y' (geser), M berlawanan jarum jam",
             h.gaya_lokal, ['N (kN)', 'V (kN)', 'M (kN.m)']),
            ('Gaya Ujung Global', 'GAYA UJUNG ELEMEN - SUMBU GLOBAL (2D)',
             'Gaya pada ujung elemen, arah sumbu global X dan Y; M berlawanan jarum jam',
             h.gaya_global, ['FX (kN)', 'FY (kN)', 'M (kN.m)'])):
        isi = [[e + 1, int(member[e, 1]), int(member[e, 2]), *gaya[e]] for e in range(nM)]
        semua.append(lembar(nama, judul, f'{cat}; {beban_teks}', grup, kol + sub + sub, isi, fmt))

    P = h.perpindahan
    isi = [[j + 1, joint[j, 1], joint[j, 2], status[j], 1000 * P[j, 0], 1000 * P[j, 1], P[j, 2]]
           for j in range(nJ)]
    semua.append(lembar('Perpindahan', 'PERPINDAHAN JOINT (2D)',
                        'Translasi dalam mm, rotasi dalam radian (positif berlawanan jarum jam)',
                        [('Koordinat', 2, 3), ('Perpindahan', 5, 7)],
                        ['Joint', 'x (m)', 'y (m)', 'Tumpuan', 'dx (mm)', 'dy (mm)', 'rotasi (rad)'],
                        isi, [F0, '0.00', '0.00', FG, F3, F3, FE]))

    R = h.reaksi
    j_tump = [j for j in range(nJ) if not h.bebas[j].all()]
    isi = [[j + 1, status[j], *R[j]] for j in j_tump] + [['TOTAL', '', *R.sum(axis=0)]]
    semua.append(lembar('Reaksi Tumpuan', 'REAKSI TUMPUAN (2D)',
                        'Gaya dari tumpuan ke struktur, arah sumbu global', [],
                        ['Joint', 'Tumpuan', 'RX (kN)', 'RY (kN)', 'M (kN.m)'], isi,
                        [F0, FG, F3, F3, F3], total=True))

    wb = Workbook()
    wb.remove(wb.active)
    for s in semua:
        _tulis_lembar(wb.create_sheet(s['nama']), s)
    wb.save(path)


def gambar_struktur_2d(fig, joint, member, d=None):
    """Gambar rangka 2D: nomor joint/elemen, simbol tumpuan, panah arah +y' lokal tiap elemen."""
    from struktur2d import arah_elemen
    fig.clear()
    ax = fig.add_subplot()
    XZ = joint[:, 1:3]
    bentang = max(np.ptp(XZ[:, 0]), np.ptp(XZ[:, 1]), 1.0)
    pj = 0.07 * bentang
    if d is not None:
        ax.axhline(0, color='#2F75B5', linestyle='--', linewidth=1)
        ax.axhline(-d, color='#8B5A2B', linestyle='-', linewidth=1.5)
    for e, m in enumerate(member, start=1):
        P1, P2 = XZ[int(m[1]) - 1], XZ[int(m[2]) - 1]
        ax.plot([P1[0], P2[0]], [P1[1], P2[1]], '-', color='blue', linewidth=2.5, zorder=2)
        _, c, s = arah_elemen(P1, P2)
        M = (P1 + P2) / 2
        ax.annotate('', xy=(M[0] - s * pj, M[1] + c * pj), xytext=(M[0], M[1]),
                    arrowprops=dict(arrowstyle='->', color='#2E7D32', lw=1.5), zorder=3)
        ax.text(M[0] - s * pj * 1.35, M[1] + c * pj * 1.35, "y'", color='#2E7D32', fontsize=9,
                ha='center', va='center')
        ax.text(M[0] + s * pj * 0.6, M[1] - c * pj * 0.6, f'E{e}', color='blue', fontweight='bold',
                ha='center', va='center')
    for j, (P, kode) in enumerate(zip(XZ, joint[:, 3:6]), start=1):
        if not kode.any():
            ax.plot(*P, 's', color='black', markersize=11, zorder=4)          # jepit
        elif not kode.all():
            ax.plot(*P, '^', color='black', markersize=11, zorder=4)          # sendi / rol
        else:
            ax.plot(*P, 'o', color='black', markersize=6, zorder=4)
        ax.text(P[0] + 0.02 * bentang, P[1] + 0.02 * bentang, f'J{j}', fontsize=10)
    ax.set_xlabel('X (m)  → arah gelombang')
    ax.set_ylabel('Y (m)')
    judul = "Struktur 2D (J = joint, E = elemen, panah hijau = arah +y' lokal)"
    if d is not None:
        judul += '\ngaris biru putus-putus = MWL (y = 0), garis coklat = dasar laut'
    ax.set_title(judul, fontsize=10, fontweight='bold')
    ax.set_aspect('equal', adjustable='datalim')
    ax.margins(0.12)
    ax.grid(True, alpha=0.3)
    return ax


def simpan_gambar_2d(path, joint, member, d=None):
    fig = Figure(figsize=(7, 6.5))
    gambar_struktur_2d(fig, joint, member, d)
    fig.savefig(path, dpi=200, bbox_inches='tight', facecolor='white')


# ---------------------------------------------------------------- gambar
def gambar_struktur(fig, joint, member):
    """Gambar struktur dengan nomor joint (hitam) dan nomor elemen (biru), seperti plot_struktur."""
    fig.clear()
    ax = fig.add_subplot(projection='3d')
    XYZ = joint[:, 1:4]
    for e, m in enumerate(member, start=1):
        P = XYZ[[int(m[1]) - 1, int(m[2]) - 1]]
        ax.plot(P[:, 0], P[:, 1], P[:, 2], '-', color='blue', linewidth=2)
        c = P.mean(axis=0)
        ax.text(c[0], c[1], c[2], f'  E{e}', color='blue', fontweight='bold')
    ax.plot(XYZ[:, 0], XYZ[:, 1], XYZ[:, 2], 'o', color='black', markerfacecolor='black',
            linestyle='none', markersize=5)
    for j, P in enumerate(XYZ, start=1):
        ax.text(P[0], P[1], P[2], f'  J{j}', color='black')
    ax.set_xlabel('X (m)')
    ax.set_ylabel('Y (m)  → arah gelombang')
    ax.set_zlabel('Z (m)')
    ax.set_title('Struktur Anda (J = joint, E = elemen)', fontweight='bold')
    ax.set_aspect('equal')
    ax.view_init(elev=30, azim=-37.5)               # sama dengan view(52.5, 30) di MATLAB
    return ax


def simpan_gambar(path, joint, member):
    fig = Figure(figsize=(7, 6.5))
    gambar_struktur(fig, joint, member)
    fig.savefig(path, dpi=200, bbox_inches='tight', facecolor='white')
