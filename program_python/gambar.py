"""Gambar-gambar aplikasi (matplotlib): model struktur, bentuk deformasi, diagram gaya dalam,
dan grafik fase gelombang. Semua fungsi menerima palet warna (tema terang / gelap)."""
import numpy as np
import matplotlib
from matplotlib.colors import to_rgba
from matplotlib.figure import Figure

import pasca
from tema import FONT, palet

matplotlib.rcParams['font.family'] = [FONT, 'DejaVu Sans']
matplotlib.rcParams['axes.unicode_minus'] = False

OPSI_BAWAAN = dict(no_joint=True, no_elemen=True, tumpuan=True, sumbu_lokal=False, beban=True, air=True)
NAMA_GAYA = {'M': ('Mz', 'Momen lentur M (kN.m)'), 'V': ('Vy', 'Gaya geser V (kN)'), 'N': ('N', 'Gaya aksial N (kN)')}


# ---------------------------------------------------------------- dasar
def _bentang(model):
    return float(max(np.ptp(model.XYZ, axis=0).max(), 1.0))


def _sudut_lama(fig):
    """Sudut pandang 3D yang sedang dipakai (supaya tidak kembali ke awal saat digambar ulang)."""
    for ax in fig.axes:
        if hasattr(ax, 'elev'):
            return ax.elev, ax.azim
    return 22, -37.5


def _gaya_2d(ax, pal):
    ax.set_facecolor(pal['kartu'])
    for s in ax.spines.values():
        s.set_color(pal['garis'])
    ax.tick_params(colors=pal['teks2'], labelsize=9)
    ax.xaxis.label.set_color(pal['teks2'])
    ax.yaxis.label.set_color(pal['teks2'])
    ax.grid(True, color=pal['grid'], linewidth=0.8)
    ax.set_axisbelow(True)


def _sumbu(fig, model, pal, sudut=None):
    fig.clear()
    fig.set_facecolor(pal['kartu'])
    if model.dim == 2:
        ax = fig.add_subplot()
        _gaya_2d(ax, pal)
        ax.set_xlabel('X (m)   → arah gelombang')
        ax.set_ylabel('Y (m)')
        return ax
    ax = fig.add_subplot(projection='3d')
    ax.set_facecolor(pal['kartu'])
    for s in (ax.xaxis, ax.yaxis, ax.zaxis):
        s.set_pane_color(to_rgba(pal['kartu']))
        s.pane.set_edgecolor(pal['garis'])
        s._axinfo['grid']['color'] = pal['grid']
        s._axinfo['grid']['linewidth'] = 0.6
        s.label.set_color(pal['teks2'])
        s.line.set_color(pal['garis'])
    ax.tick_params(colors=pal['teks2'], labelsize=8)
    ax.set_xlabel('X (m)')
    ax.set_ylabel('Y (m)   → arah gelombang')
    ax.set_zlabel('Z (m)')
    elev, azim = sudut or (22, -37.5)
    ax.view_init(elev=elev, azim=azim)
    return ax


def _selesai(fig, ax, model, pal, judul):
    if judul:
        ax.set_title(judul, color=pal['teks'], fontsize=11, fontweight='bold', pad=10)
    if model.dim == 2:
        ax.set_aspect('equal', adjustable='datalim')
        ax.margins(0.16)
        fig.tight_layout()
    else:
        ax.set_aspect('equal')
        fig.subplots_adjust(left=0.0, right=1.0, bottom=0.02, top=0.95)


def _garis(ax, model, P, **kw):
    if model.dim == 2:
        return ax.plot(P[:, 0], P[:, 1], **kw)
    return ax.plot(P[:, 0], P[:, 1], P[:, 2], **kw)


def _teks(ax, model, p, s, **kw):
    if model.dim == 2:
        return ax.text(p[0], p[1], s, **kw)
    return ax.text(p[0], p[1], p[2], s, **kw)


def _panah(ax, model, ekor, kepala, warna, lw=1.8):
    if model.dim == 2:
        ax.annotate('', xy=kepala[:2], xytext=ekor[:2], zorder=6,
                    arrowprops=dict(arrowstyle='-|>', color=warna, lw=lw, mutation_scale=11 + 2 * lw,
                                    shrinkA=0, shrinkB=0))
    else:
        v = kepala - ekor
        ax.quiver(ekor[0], ekor[1], ekor[2], v[0], v[1], v[2], color=warna, lw=lw, arrow_length_ratio=0.28)


def jenis_tumpuan(model, j):
    f = [bool(b) for b in model.kekangan(j)]
    if all(f):
        return None
    if not any(f):
        return 'jepit'
    if model.dim == 2:
        if f == [False, False, True]:
            return 'sendi'
        if f[2] and sum(f[:2]) == 1:
            return 'rol'
        return 'lain'
    if not any(f[:3]) and all(f[3:]):
        return 'sendi'
    return 'lain'


def _rangka(ax, model, pal, span, o, warna=None, lw=2.6):
    warna = warna or pal['elemen']
    for el in model.elemen:
        _garis(ax, model, np.vstack([el.P1, el.P2]), color=warna, lw=lw, solid_capstyle='round', zorder=3)
    _garis(ax, model, model.XYZ, linestyle='none', marker='o', markersize=4.5, color=pal['joint'], zorder=5)
    if o.get('tumpuan', True):
        simbol = {'jepit': dict(marker='s', markersize=11), 'sendi': dict(marker='^', markersize=12),
                  'rol': dict(marker='^', markersize=12, markerfacecolor='none', markeredgewidth=2),
                  'lain': dict(marker='D', markersize=9)}
        for j, P in enumerate(model.XYZ):
            jenis = jenis_tumpuan(model, j)
            if jenis:
                geser = np.zeros(3)
                if jenis in ('sendi', 'rol') and model.dim == 2:
                    geser[1] = -0.02 * span
                _garis(ax, model, (P + geser)[None, :], linestyle='none', color=pal['tumpuan'], zorder=4,
                       **simbol[jenis])
    if o.get('no_elemen'):
        for el in model.elemen:
            tengah = (el.P1 + el.P2) / 2
            if model.dim == 2:
                tengah = tengah - 0.035 * span * el.R[1]
            _teks(ax, model, tengah, f'E{el.no}' if model.dim == 2 else f'  E{el.no}', color=pal['aksen'],
                  fontsize=9, fontweight='bold', ha='center' if model.dim == 2 else 'left', va='center', zorder=7)
    if o.get('no_joint'):
        for j, P in enumerate(model.XYZ, start=1):
            p = P + (np.array([0.018, 0.022, 0]) * span if model.dim == 2 else 0)
            _teks(ax, model, p, f'J{j}' if model.dim == 2 else f'  J{j}', color=pal['teks'], fontsize=9, zorder=7)


def _air(ax, model, pal, d, span):
    if model.dim == 2:
        ax.axhspan(-d, 0, color=pal['air'], alpha=0.08, zorder=0)
        ax.axhline(0, color=pal['air'], linestyle='--', linewidth=1.3, zorder=1)
        ax.axhline(-d, color=pal['dasar'], linewidth=2.2, zorder=1)
        return
    lo, hi = model.XYZ.min(axis=0), model.XYZ.max(axis=0)
    m = 0.18 * span
    X, Y = np.meshgrid([lo[0] - m, hi[0] + m], [lo[1] - m, hi[1] + m])
    ax.plot_surface(X, Y, np.zeros_like(X), color=pal['air'], alpha=0.13, shade=False)
    ax.plot_surface(X, Y, np.full_like(X, -d), color=pal['dasar'], alpha=0.22, shade=False)


def _sumbu_lokal(ax, model, pal, span):
    p = 0.07 * span
    for el in model.elemen:
        M = (el.P1 + el.P2) / 2
        daftar = [(1, 'lokal_y', 'y')] if model.dim == 2 else [(0, 'lokal_x', 'x'), (1, 'lokal_y', 'y'), (2, 'lokal_z', 'z')]
        for i, warna, nama in daftar:
            _panah(ax, model, M, M + p * el.R[i], pal[warna], lw=1.4)
            _teks(ax, model, M + 1.35 * p * el.R[i], nama, color=pal[warna], fontsize=8, ha='center', va='center')


def _beban_titik(ax, model, pal, span):
    B = model.beban_titik
    Fmaks = np.abs(B[:, :3]).max() if B.size else 0
    for j, P in enumerate(model.XYZ):
        if Fmaks > 0:
            if model.dim == 2:
                for i in (0, 1):
                    v = B[j, i]
                    if v:
                        u = np.zeros(3)
                        u[i] = np.sign(v)
                        ekor = P - u * span * (0.07 + 0.08 * abs(v) / Fmaks)
                        _panah(ax, model, ekor, P, pal['beban'], lw=2.2)
                        _teks(ax, model, ekor - 0.02 * span * u, f'{abs(v):g} kN', color=pal['beban'], fontsize=9,
                              fontweight='bold', ha='center', va='center')
            else:
                F = B[j, :3]
                besar = np.linalg.norm(F)
                if besar > 0:
                    u = F / besar
                    ekor = P - u * span * (0.07 + 0.08 * besar / Fmaks)
                    _panah(ax, model, ekor, P, pal['beban'], lw=2.2)
                    _teks(ax, model, ekor, f'{besar:g} kN ', color=pal['beban'], fontsize=9, fontweight='bold', ha='right')
        M = B[j, 3:6]
        if np.any(M):
            if model.dim == 2:
                s = ('↺' if M[2] > 0 else '↻') + f' {abs(M[2]):g} kN.m'
            else:
                s = 'M = [' + ' '.join(f'{v:g}' for v in M) + '] kN.m'
            _teks(ax, model, P + np.array([0.02, -0.05, 0]) * span, s, color=pal['beban'], fontsize=9, fontweight='bold')


def _beban_merata(ax, model, pal, span, q_semua):
    """q_semua: {nomor elemen: [qy1 qy2 qz1 qz2]} (arah sumbu lokal)."""
    qmaks = max((max(np.hypot(q[0], q[2]), np.hypot(q[1], q[3])) for q in q_semua.values()), default=0)
    if qmaks <= 0:
        return
    s = 0.11 * span / qmaks
    beri_label = sum(1 for q in q_semua.values() if np.any(q)) <= 12
    for el in model.elemen:
        q = np.asarray(q_semua.get(el.no, np.zeros(4)), float)
        if not np.any(q):
            continue
        ekor = []
        for t in np.linspace(0, 1, 7):
            Q = el.P1 + t * (el.P2 - el.P1)
            vek = (q[0] + t * (q[1] - q[0])) * el.R[1] + (q[2] + t * (q[3] - q[2])) * el.R[2]
            besar = np.linalg.norm(vek)
            panjang = max(besar * s, 0.025 * span) if besar > 1e-9 else 0.0     # beban kecil tetap terlihat
            E = Q - (vek / besar * panjang if besar > 1e-9 else 0.0)
            ekor.append(E)
            if panjang > 0:
                _panah(ax, model, E, Q, pal['merata'], lw=1.2)
        ekor = np.array(ekor)
        _garis(ax, model, ekor, color=pal['merata'], lw=1.2, zorder=5)
        if beri_label:
            for i, (a, b) in ((0, (q[0], q[2])), (-1, (q[1], q[3]))):
                besar = np.hypot(a, b)
                if besar > 0.01 * qmaks:
                    _teks(ax, model, ekor[i], f' {besar:.3g} kN/m', color=pal['merata'], fontsize=8)


def gambar_kosong(fig, pal, pesan):
    fig.clear()
    fig.set_facecolor(pal['kartu'])
    fig.text(0.5, 0.5, pesan, ha='center', va='center', color=pal['teks2'], fontsize=12)


# ---------------------------------------------------------------- model
def gambar_model(fig, model, pal, opsi=None, q_pengguna=None, d=None, judul=None):
    """Model struktur dengan tumpuan dan beban. Setelah ada hasil, beban merata yang digambar
    adalah beban total elemen (gelombang + beban pengguna)."""
    o = dict(OPSI_BAWAAN, **(opsi or {}))
    ax = _sumbu(fig, model, pal, _sudut_lama(fig))
    span = _bentang(model)
    if o['air'] and d:
        _air(ax, model, pal, d, span)
    _rangka(ax, model, pal, span, o)
    if o['sumbu_lokal']:
        _sumbu_lokal(ax, model, pal, span)
    if o['beban']:
        _beban_titik(ax, model, pal, span)
        if model.ada_hasil:
            q = {el.no: el.q for el in model.elemen}
        else:
            q = q_pengguna or {}
        _beban_merata(ax, model, pal, span, q)
    _selesai(fig, ax, model, pal, judul)
    return ax


# ---------------------------------------------------------------- deformasi
def perpindahan_maks(model):
    return max((float(np.linalg.norm(pasca.lendutan(el, 21)[2], axis=1).max()) for el in model.elemen), default=0.0)


def skala_otomatis(model):
    maks = perpindahan_maks(model)
    return 0.10 * _bentang(model) / maks if maks > 0 else 1.0


def gambar_deformasi(fig, model, pal, skala=None, d=None, opsi=None):
    o = dict(no_joint=True, no_elemen=False, tumpuan=True)
    o.update(opsi or {})
    ax = _sumbu(fig, model, pal, _sudut_lama(fig))
    span = _bentang(model)
    maks = perpindahan_maks(model)
    skala = skala_otomatis(model) if not skala else skala
    if o.get('air') and d:
        _air(ax, model, pal, d, span)
    for el in model.elemen:
        _garis(ax, model, np.vstack([el.P1, el.P2]), color=pal['teks2'], lw=1.2, linestyle='--', zorder=2)
    for el in model.elemen:
        _, _, glob = pasca.lendutan(el, 25)
        _garis(ax, model, pasca.titik_elemen(el, 25) + skala * glob, color=pal['deformasi'], lw=2.6,
               solid_capstyle='round', zorder=4)
    baru = model.XYZ + skala * model.perpindahan[:, :3]
    _garis(ax, model, baru, linestyle='none', marker='o', markersize=4.5, color=pal['deformasi'], zorder=5)
    _rangka(ax, model, pal, span, dict(tumpuan=o['tumpuan']), warna='none', lw=0)
    if o['no_joint']:
        for j, P in enumerate(baru, start=1):
            _teks(ax, model, P, f'  J{j}', color=pal['teks'], fontsize=9)
    _selesai(fig, ax, model, pal,
             f'Bentuk deformasi (diperbesar {skala:,.0f}x)   |   perpindahan maks di sepanjang elemen = {1000 * maks:.3f} mm')
    return skala


# ---------------------------------------------------------------- diagram gaya dalam
def gambar_diagram(fig, model, pal, jenis='M', nilai=True):
    """Diagram M / V / N pada struktur 2D. Momen digambar di sisi serat tertarik."""
    kunci, nama = NAMA_GAYA[jenis]
    ax = _sumbu(fig, model, pal)
    span = _bentang(model)
    data = [(el, pasca.gaya_dalam(el, 41)) for el in model.elemen]
    vmaks = max((float(np.abs(g[kunci]).max()) for _, g in data), default=0.0)
    arah = -1.0 if jenis == 'M' else 1.0
    s = 0.15 * span / vmaks if vmaks > 0 else 0.0
    for el, g in data:
        val = g[kunci]
        pts = pasca.titik_elemen(el, 41)
        ny = el.R[1]
        for bagian, warna in ((np.clip(val, 0, None), pal['positif']), (np.clip(val, None, 0), pal['negatif'])):
            if np.any(bagian):
                tepi = pts + (arah * s * bagian)[:, None] * ny
                poli = np.vstack([pts, tepi[::-1]])
                ax.fill(poli[:, 0], poli[:, 1], color=warna, alpha=0.30, linewidth=0, zorder=2)
        kurva = pts + (arah * s * val)[:, None] * ny
        ax.plot(kurva[:, 0], kurva[:, 1], color=pal['teks'], lw=1.1, zorder=4)
        if nilai and vmaks > 0:
            idx = {0, len(val) - 1}
            i = int(np.argmax(np.abs(val)))
            if abs(val[i]) > 1.02 * max(abs(val[0]), abs(val[-1])):
                idx.add(i)
            for i in idx:
                if abs(val[i]) > 0.005 * vmaks:
                    p = kurva[i] + 0.025 * span * np.sign(arah * val[i]) * ny
                    ax.text(p[0], p[1], f'{val[i]:.2f}', color=pal['teks'], fontsize=8.5, ha='center', va='center',
                            zorder=8, bbox=dict(facecolor=pal['kartu'], alpha=0.75, linewidth=0, pad=0.6))
    _rangka(ax, model, pal, span, dict(tumpuan=True, no_joint=True))
    keterangan = '   (digambar di sisi serat tertarik)' if jenis == 'M' else ''
    _selesai(fig, ax, model, pal, f'{nama}   |   maks = {vmaks:.3f}{keterangan}')


def gambar_diagram_elemen(fig, model, pal, no):
    """Grafik gaya dalam sepanjang satu elemen."""
    el = model.elemen[no - 1]
    g = pasca.gaya_dalam(el, 81)
    if model.dim == 2:
        daftar, tata = [('N', 'N (kN)'), ('Vy', 'V (kN)'), ('Mz', 'M (kN.m)')], (3, 1)
    else:
        daftar, tata = [('N', 'N (kN)'), ('T', 'T (kN.m)'), ('Vy', 'Vy (kN)'), ('Vz', 'Vz (kN)'),
                        ('Mz', 'Mz (kN.m)'), ('My', 'My (kN.m)')], (3, 2)
    fig.clear()
    fig.set_facecolor(pal['kartu'])
    sumbu = fig.subplots(*tata, sharex=True)
    for ax, (k, label) in zip(np.ravel(sumbu), daftar):
        _gaya_2d(ax, pal)
        ax.plot(g['x'], g[k], color=pal['aksen'], lw=2)
        ax.fill_between(g['x'], g[k], 0, color=pal['aksen'], alpha=0.18)
        ax.axhline(0, color=pal['garis'], lw=1)
        ax.set_title(f'{label}     min {g[k].min():.3f}   |   maks {g[k].max():.3f}', color=pal['teks'], fontsize=9.5,
                     loc='left')
    for ax in np.atleast_2d(sumbu)[-1] if model.dim == 3 else [np.ravel(sumbu)[-1]]:
        ax.set_xlabel('jarak x dari Ujung 1 (m)')
    fig.suptitle(f'Gaya dalam Elemen {el.no}   (Joint {el.j1} → Joint {el.j2},  L = {el.L:.2f} m)',
                 color=pal['teks'], fontsize=11, fontweight='bold')
    fig.tight_layout(rect=(0, 0, 1, 0.96))


# ---------------------------------------------------------------- fase gelombang
def gambar_fase(fig, pal, data):
    """Gaya gelombang total terhadap waktu t (detik).
    data: dict(t, geser = gaya gelombang, i_maks, T, dim, i_pilih)."""
    fig.clear()
    fig.set_facecolor(pal['kartu'])
    t, F, T = data['t'], data['geser'], data['T']
    ax = fig.add_subplot(111)
    _gaya_2d(ax, pal)
    warna = pal['aksen']
    ax.plot(t, F, color=warna, lw=2.2, marker='o', markersize=4.5)
    ax.axhline(0, color=pal['garis'], lw=1)
    i, ip = data['i_maks'], data.get('i_pilih')
    ax.axvline(t[i], color=pal['teks2'], lw=1, linestyle='--')
    ax.plot(t[i], F[i], marker='o', markersize=11, color=warna, markeredgecolor=pal['teks'], zorder=5)
    nama = data.get('nama', 'Semua elemen (total)')
    judul = f'{nama}:  gaya gelombang terbesar = {F[i]:.2f} kN pada t = {t[i]:g} s'
    if ip is not None:
        ax.axvline(t[ip], color=pal['positif'], lw=1.5)
        ax.plot(t[ip], F[ip], marker='s', markersize=10, color=pal['positif'], markeredgecolor=pal['teks'], zorder=6)
        judul += f'   |   dihitung pada t = {t[ip]:g} s ({F[ip]:.2f} kN)'
    ax.set_title(judul, color=pal['teks'], fontsize=11, fontweight='bold')
    if data.get('dim', 3) == 2:
        ax.set_ylabel(('Gaya gelombang total' if nama.startswith('Semua') else 'Gaya gelombang ' + nama.lower())
                      + ' arah X (kN)')
        asal = 'x = 0'
    else:
        ax.set_ylabel(('Gaya gelombang + arus total' if nama.startswith('Semua') else
                       'Gaya gelombang + arus ' + nama.lower()) + ' arah Y (kN)')
        asal = 'y = 0'
    ax.set_xlabel(f'waktu t (s)      [T = {T:g} s;  t = 0: puncak gelombang di {asal}]')
    ax.set_xlim(t[0], t[-1] if len(t) > 1 else T)
    step = data['t'][1] - data['t'][0] if len(t) > 1 else 1.0
    if t[-1] / step <= 20:
        ax.set_xticks(t)
    fig.tight_layout()


# ---------------------------------------------------------------- simpan PNG (tema terang)
def simpan_model_png(path, model, d=None, q_pengguna=None):
    fig = Figure(figsize=(8, 6.6))
    gambar_model(fig, model, palet('light'), q_pengguna=q_pengguna, d=d,
                 judul='Model struktur (J = joint, E = elemen)')
    fig.savefig(path, dpi=200, facecolor='white')
