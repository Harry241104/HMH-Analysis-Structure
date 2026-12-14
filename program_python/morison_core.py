"""
ANALISIS STRUKTUR JACKET 3D AKIBAT BEBAN GELOMBANG + ARUS (MORISON)
Metode kekakuan langsung, elemen balok-ruang 12 DOF.
Terjemahan langsung dari Coding_besar_rapi.m.

Satuan : kN, m, kPa, s
Sumbu  : Y = arah rambat gelombang & arus, X = horizontal tegak lurus gelombang,
         Z = ke atas (tangan kanan), z = 0 di MWL,
         dasar laut di z = -kedalaman

joint.xlsx  : No | x | y | z | dx dy dz Mx My Mz (1=bebas, 0=jepit)
                 | Fx Fy Fz Mx My Mz (beban titik, kN & kN.m, global)
member.xlsx : No | Joint 1 | Joint 2 | D luar (m) | Tebal (m) | E (kPa) | v

Gaya Morison dihitung dalam bentuk vektor untuk SEMUA orientasi batang:
   v_n = v - (v.e)e,  a_n = a - (a.e)e
   q   = rho*Cm*(pi*D^2/4)*a_n + 0.5*rho*Cd*D*|v_n|*v_n
"""
from dataclasses import dataclass, field
import math

import numpy as np
from openpyxl import load_workbook

# ---------------------------------------------------------------- konstanta
RHO = 1025.0      # massa jenis air laut (kg/m^3)
G_GRAV = 9.81     # percepatan gravitasi (m/s^2)
T_FASE = 0.0      # waktu/fase gelombang yang ditinjau (s), 0 = puncak di y = 0
PAKAI_W = False   # True = ikutkan kecepatan & percepatan VERTIKAL partikel air


class InputError(Exception):
    """Kesalahan pada data input yang perlu ditampilkan ke pengguna."""


# ---------------------------------------------------------------- baca excel
def baca_excel(path, n_kolom):
    """Seperti readmatrix: baris judul dilewati, sel kosong = 0."""
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
    except Exception as exc:
        raise InputError(f'Gagal membuka {path}:\n{exc}') from exc
    ws = wb.worksheets[0]
    baris = []
    for row in ws.iter_rows(values_only=True):
        if not row or not isinstance(row[0], (int, float)):
            continue                        # baris judul / baris kosong
        nilai = []
        for v in list(row[:n_kolom]) + [None] * (n_kolom - len(row)):
            nilai.append(float(v) if isinstance(v, (int, float)) else 0.0)
        baris.append(nilai)
    wb.close()
    if not baris:
        raise InputError(f'Tidak ada data angka di {path}.')
    return np.array(baris, dtype=float)


def baca_struktur(path_joint, path_member):
    joint = baca_excel(path_joint, 16)
    member = baca_excel(path_member, 7)
    nJ = joint.shape[0]
    for e, (j1, j2) in enumerate(member[:, 1:3].astype(int), start=1):
        for j in (j1, j2):
            if j < 1 or j > nJ:
                raise InputError(f'Elemen {e} memakai Joint {j}, padahal hanya ada {nJ} joint.')
        if j1 == j2:
            raise InputError(f'Elemen {e}: Joint 1 dan Joint 2 sama.')
    return joint, member


# ---------------------------------------------------------------- fungsi dasar
def bilangan_gelombang(T, h, g=G_GRAV):
    """Relasi dispersi omega^2 = g*k*tanh(k*h), Newton-Raphson."""
    omega = 2 * math.pi / T
    k = omega ** 2 / g                      # tebakan awal (laut dalam)
    for _ in range(100):
        f = omega ** 2 - g * k * math.tanh(k * h)
        df = -g * math.tanh(k * h) - g * k * h / math.cosh(k * h) ** 2
        k_baru = k - f / df
        if abs(k_baru - k) < 1e-10:
            return k_baru
        k = k_baru
    return k


def properti_pipa(D, t, E, nu):
    """Properti penampang pipa bulat berongga."""
    Dd = D - 2 * t
    A = math.pi / 4 * (D ** 2 - Dd ** 2)
    I = math.pi / 64 * (D ** 4 - Dd ** 4)
    J = math.pi / 32 * (D ** 4 - Dd ** 4)
    G = E / (2 * (1 + nu))
    return A, I, J, G


def gaya_morison(P, ex, D, Cm, Cd, gel, arus):
    """Gaya Morison per satuan panjang (kN/m, vektor global) di titik P.
    Mengembalikan (q, u, ax, uc)."""
    y, z = P[1], P[2]
    if z > 0 or z < -gel['d']:              # di atas MWL / di bawah dasar
        return np.zeros(3), 0.0, 0.0, 0.0

    k, d = gel['k'], gel['d']
    th = k * y - gel['omega'] * gel['t']          # gelombang merambat ke +Y
    ch = math.cosh(k * (z + d)) / math.sinh(k * d)
    sh = math.sinh(k * (z + d)) / math.sinh(k * d)
    Au = math.pi * gel['H'] / gel['T']                  # amplitudo kecepatan
    Aa = 2 * math.pi ** 2 * gel['H'] / gel['T'] ** 2    # amplitudo percepatan
    w = float(gel['pakai_w'])
    u = np.array([0.0, Au * ch * math.cos(th), w * Au * sh * math.sin(th)])
    a = np.array([0.0, Aa * ch * math.sin(th), -w * Aa * sh * math.cos(th)])

    # arus, profil power law  Uc(z) = U0*((z+d)/d)^(1/n)
    if arus['n'] > 0:
        uc = arus['U0'] * ((z + arus['d']) / arus['d']) ** (1 / arus['n'])
    else:
        uc = arus['U0']                                 # arus seragam
    v = u + np.array([0.0, uc, 0.0])                # arus searah gelombang (+Y)

    # komponen tegak lurus sumbu batang
    vn = v - np.dot(v, ex) * ex
    an = a - np.dot(a, ex) * ex
    q = (RHO * Cm * math.pi * D ** 2 / 4 * an
         + 0.5 * RHO * Cd * D * np.linalg.norm(vn) * vn) / 1000   # N/m -> kN/m
    return q, u[1], a[1], uc


def fef_trapesium(L, q1, q2, arah):
    """Gaya ujung jepit akibat beban trapesium, POSITIF searah + sumbu lokal."""
    V1 = L / 20 * (7 * q1 + 3 * q2)
    V2 = L / 20 * (3 * q1 + 7 * q2)
    M1 = L ** 2 / 60 * (3 * q1 + 2 * q2)
    M2 = L ** 2 / 60 * (2 * q1 + 3 * q2)
    f0 = np.zeros(12)
    if arah == 'Y':      # DOF: Fy1, Mz1, Fy2, Mz2
        f0[[1, 5, 7, 11]] = [-V1, -M1, -V2, M2]
    else:                # DOF: Fz1, My1, Fz2, My2
        f0[[2, 4, 8, 10]] = [-V1, M1, -V2, -M2]
    return f0


def matriks_kekakuan(A, E, G, J, I, L):
    """Matriks kekakuan lokal elemen balok-ruang 12x12 (Iy = Iz = I)."""
    a, tq = E * A / L, G * J / L
    b1, b2, b3, b4 = 12 * E * I / L ** 3, 6 * E * I / L ** 2, 4 * E * I / L, 2 * E * I / L
    return np.array([
        [a, 0, 0, 0, 0, 0, -a, 0, 0, 0, 0, 0],
        [0, b1, 0, 0, 0, b2, 0, -b1, 0, 0, 0, b2],
        [0, 0, b1, 0, -b2, 0, 0, 0, -b1, 0, -b2, 0],
        [0, 0, 0, tq, 0, 0, 0, 0, 0, -tq, 0, 0],
        [0, 0, -b2, 0, b3, 0, 0, 0, b2, 0, b4, 0],
        [0, b2, 0, 0, 0, b3, 0, -b2, 0, 0, 0, b4],
        [-a, 0, 0, 0, 0, 0, a, 0, 0, 0, 0, 0],
        [0, -b1, 0, 0, 0, -b2, 0, b1, 0, 0, 0, -b2],
        [0, 0, -b1, 0, b2, 0, 0, 0, b1, 0, b2, 0],
        [0, 0, 0, -tq, 0, 0, 0, 0, 0, tq, 0, 0],
        [0, 0, -b2, 0, b4, 0, 0, 0, b2, 0, b3, 0],
        [0, b2, 0, 0, 0, b4, 0, -b2, 0, 0, 0, b3]], dtype=float)


def sumbu_lokal(Pi, Pj):
    """R : baris = sumbu lokal x, y, z dalam koordinat global (v_lokal = R @ v_global)."""
    v = np.asarray(Pj, float) - np.asarray(Pi, float)
    L = np.linalg.norm(v)
    if L <= np.finfo(float).eps:
        raise InputError('Ada elemen yang panjangnya nol.')
    xl = v / L
    ref = np.array([0.0, 0.0, 1.0])                 # acuan: sumbu Z global
    if abs(np.dot(xl, ref)) > 0.9999:               # batang vertikal
        ref = np.array([0.0, 1.0, 0.0])
    yl = np.cross(ref, xl)
    yl /= np.linalg.norm(yl)
    zl = np.cross(xl, yl)
    return np.vstack([xl, yl, zl])


def matriks_transformasi(Pi, Pj):
    R = sumbu_lokal(Pi, Pj)
    T = np.zeros((12, 12))
    for i in range(4):
        T[3 * i:3 * i + 3, 3 * i:3 * i + 3] = R
    return T, R


def status_tumpuan(f):
    """Label tumpuan dari 6 flag DOF (True = bebas): dx dy dz rx ry rz."""
    if all(f):
        return 'bebas semua'
    if not any(f):
        return 'JEPIT (fixed)'
    return ' '.join('bebas' if b else 'jepit' for b in f)


def orientasi(ex):
    """Label orientasi batang dari vektor sumbunya."""
    nol = np.abs(ex) < 1e-6
    if nol[0] and nol[1]:
        return 'vertikal'
    if nol[1] and nol[2]:
        return 'horizontal arah X'
    if nol[0] and nol[2]:
        return 'horizontal arah Y'
    if nol[2]:
        return 'horizontal (XY)'
    if nol[0]:
        return 'miring bidang YZ'
    if nol[1]:
        return 'miring bidang XZ'
    return 'diagonal ruang'


def vek2str(v):
    v = np.where(np.abs(v) < 1e-10, 0.0, v)
    return '[{:5.2f} {:5.2f} {:5.2f}]'.format(*v)


def info_elevasi(joint):
    """Titik terdalam & tertinggi struktur (untuk membantu memilih d)."""
    z = joint[:, 3]
    z_min, z_max = z.min(), z.max()
    j_min = [i + 1 for i in np.flatnonzero(z == z_min)]
    j_max = [i + 1 for i in np.flatnonzero(z == z_max)]
    return z_min, j_min, z_max, j_max


def catatan_kedalaman(d, joint, sumbu='z'):
    """Peringatan/catatan setelah kedalaman diisi (sama dengan versi MATLAB)."""
    z_min, _, z_max, _ = info_elevasi(joint)
    pesan = []
    if d < -z_min:
        pesan.append(f'Peringatan: d = {d:.2f} m lebih dangkal dari titik terdalam ({-z_min:.2f} m). '
                     f'Bagian struktur di bawah {sumbu} = {-d:.2f} m tidak dikenai beban gelombang/arus.')
    elif d > -z_min:
        pesan.append(f'Catatan: dasar struktur berada {d + z_min:.2f} m di atas dasar laut.')
    if z_max > 0:
        pesan.append(f'Catatan: bagian struktur di atas {sumbu} = 0 (MWL) tidak terendam air.')
    return pesan


def data_elemen(joint, member):
    """Baris tabel elemen: No, J1, J2, L, D, orientasi, y lokal, z lokal."""
    XYZ = joint[:, 1:4]
    hasil = []
    for e, m in enumerate(member, start=1):
        j1, j2 = int(m[1]), int(m[2])
        P1, P2 = XYZ[j1 - 1], XYZ[j2 - 1]
        R = sumbu_lokal(P1, P2)
        hasil.append((e, j1, j2, float(np.linalg.norm(P2 - P1)), m[3],
                      orientasi(R[0]), vek2str(R[1]), vek2str(R[2])))
    return hasil


# ---------------------------------------------------------------- analisis
@dataclass
class Hasil:
    joint: np.ndarray
    member: np.ndarray
    param: dict
    k: float
    nDOF: int
    bebas: np.ndarray
    perpindahan: np.ndarray
    gaya_lokal: np.ndarray
    gaya_global: np.ndarray
    tabel_morison: np.ndarray
    reaksi: np.ndarray = field(default=None)
    q_lokal: np.ndarray = field(default=None)    # nM x 4: [qy1 qy2 qz1 qz2] total (Morison + tambahan)


def analisis(joint, member, T, H, d, Cm, Cd, U0, n_pw, q_tambahan=None, t_fase=None):
    """q_tambahan: dict {nomor_elemen: [qy1, qy2, qz1, qz2]} (kN/m, arah + sumbu lokal)."""
    k = bilangan_gelombang(T, d)
    t_fase = T_FASE if t_fase is None else float(t_fase)
    gel = dict(H=H, T=T, d=d, k=k, omega=2 * math.pi / T, t=t_fase, pakai_w=PAKAI_W)
    arus = dict(U0=U0, n=n_pw, d=d)

    nJ, nM = joint.shape[0], member.shape[0]
    XYZ = joint[:, 1:4]
    bebas = joint[:, 4:10] != 0                     # nJ x 6, True = DOF bebas
    nDOF = int(bebas.sum())
    kode = np.zeros((nJ, 6), dtype=int)
    kode[bebas] = np.arange(1, nDOF + 1)            # dinomori joint demi joint
    F = joint[:, 10:16][bebas]                      # beban titik pada DOF bebas

    qt = np.zeros((nM, 4))
    for e, nilai in (q_tambahan or {}).items():
        qt[e - 1] = nilai

    K = np.zeros((nDOF, nDOF))
    F0 = np.zeros(nDOF)
    elemen = []
    tabel_morison = np.zeros((2 * nM, 10))
    q_lokal = np.zeros((nM, 4))

    for e in range(nM):
        j1, j2 = int(member[e, 1]), int(member[e, 2])
        P1, P2 = XYZ[j1 - 1], XYZ[j2 - 1]
        D, tb, E, nu = member[e, 3:7]

        A, Iy, Jt, G = properti_pipa(D, tb, E, nu)
        L = float(np.linalg.norm(P2 - P1))
        Te, R = matriks_transformasi(P1, P2)
        ke = matriks_kekakuan(A, E, G, Jt, Iy, L)
        ex = R[0]

        qG = np.zeros((2, 3))
        for s, P in enumerate((P1, P2)):
            qG[s], u, ax, uc = gaya_morison(P, ex, D, Cm, Cd, gel, arus)
            tabel_morison[2 * e + s, :9] = [e + 1, s + 1, P[2], u, ax, uc, *qG[s]]
        qL = (R @ qG.T).T                           # baris = ujung, kolom = [x y z] lokal
        tabel_morison[2 * e:2 * e + 2, 9] = np.hypot(qL[:, 1], qL[:, 2])

        qy = qL[:, 1] + qt[e, 0:2]
        qz = qL[:, 2] + qt[e, 2:4]
        q_lokal[e] = [qy[0], qy[1], qz[0], qz[1]]
        f0 = fef_trapesium(L, qy[0], qy[1], 'Y') + fef_trapesium(L, qz[0], qz[1], 'Z')

        ids = np.concatenate([kode[j1 - 1], kode[j2 - 1]])
        aktif = ids > 0
        kg = Te.T @ ke @ Te
        f0g = Te.T @ f0
        idx = ids[aktif] - 1
        K[np.ix_(idx, idx)] += kg[np.ix_(aktif, aktif)]
        F0[idx] += f0g[aktif]
        elemen.append((ids, aktif, Te, ke, f0))

    # penyelesaian K*d = F - F0
    if nDOF > 0:
        try:
            d_bebas = np.linalg.solve(K, F - F0)
        except np.linalg.LinAlgError as exc:
            raise InputError('Matriks kekakuan singular: struktur labil.\n'
                             'Periksa kode tumpuan di joint.xlsx dan sambungan elemen.') from exc
        if np.linalg.cond(K) > 1 / np.finfo(float).eps:     # setara peringatan MATLAB
            raise InputError('Matriks kekakuan hampir singular: struktur kemungkinan labil.\n'
                             'Periksa kode tumpuan di joint.xlsx dan sambungan elemen.')
    else:
        d_bebas = np.zeros(0)

    gaya_lokal = np.zeros((nM, 12))
    gaya_global = np.zeros((nM, 12))
    for e, (ids, aktif, Te, ke, f0) in enumerate(elemen):
        dg = np.zeros(12)
        dg[aktif] = d_bebas[ids[aktif] - 1]
        fl = ke @ (Te @ dg) + f0
        gaya_lokal[e] = fl
        gaya_global[e] = Te.T @ fl

    perpindahan = np.zeros((nJ, 6))
    perpindahan[kode > 0] = d_bebas[kode[kode > 0] - 1]

    # reaksi tumpuan = jumlah gaya ujung elemen (global) di joint - beban titik
    reaksi = np.zeros((nJ, 6))
    for e in range(nM):
        reaksi[int(member[e, 1]) - 1] += gaya_global[e, 0:6]
        reaksi[int(member[e, 2]) - 1] += gaya_global[e, 6:12]
    reaksi = (reaksi - joint[:, 10:16]) * ~bebas

    param = dict(T=T, H=H, d=d, Cm=Cm, Cd=Cd, U0=U0, n=n_pw, t=t_fase)
    return Hasil(joint, member, param, k, nDOF, bebas, perpindahan,
                 gaya_lokal, gaya_global, tabel_morison, reaksi, q_lokal)
