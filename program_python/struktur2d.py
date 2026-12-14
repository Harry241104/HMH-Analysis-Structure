"""
ANALISIS RANGKA BIDANG 2D (BIDANG X-Y), METODE KEKAKUAN LANGSUNG
Elemen balok 2D: 3 DOF per joint (dx, dy, rotasi) -> 6 DOF per elemen.

Satuan : kN, m, kPa
Sumbu  : X = horizontal (arah rambat gelombang), Y = vertikal ke atas, y = 0 di MWL.
         Rotasi/momen positif BERLAWANAN arah jarum jam (dilihat dengan X ke kanan, Y ke atas).
Sumbu lokal: x' dari Ujung 1 ke Ujung 2, y' = x' diputar 90 derajat berlawanan jarum jam.

joint_2d.xlsx  : No | x | y | dx dy rz (1=bebas, 0=dikekang) | Fx Fy M (beban titik, global)
member_2d.xlsx : No | Joint 1 | Joint 2 | D luar (m) | Tebal (m) | E (kPa)
"""
from dataclasses import dataclass
import math

import numpy as np

import morison_core as mc


# ---------------------------------------------------------------- input
def baca_struktur_2d(path_joint, path_member):
    joint = mc.baca_excel(path_joint, 9)
    member = mc.baca_excel(path_member, 6)
    nJ = joint.shape[0]
    for e, (j1, j2) in enumerate(member[:, 1:3].astype(int), start=1):
        for j in (j1, j2):
            if j < 1 or j > nJ:
                raise mc.InputError(f'Elemen {e} memakai Joint {j}, padahal hanya ada {nJ} joint.')
        if j1 == j2:
            raise mc.InputError(f'Elemen {e}: Joint 1 dan Joint 2 sama.')
    return joint, member


# ---------------------------------------------------------------- elemen
def arah_elemen(P1, P2):
    """Panjang dan cosinus arah (c, s) elemen di bidang X-Y."""
    dx, dy = P2[0] - P1[0], P2[1] - P1[1]
    L = math.hypot(dx, dy)
    if L <= np.finfo(float).eps:
        raise mc.InputError('Ada elemen yang panjangnya nol.')
    return L, dx / L, dy / L


def matriks_kekakuan_2d(E, A, I, L):
    """Matriks kekakuan lokal elemen balok 2D 6x6: [u1 v1 th1 u2 v2 th2]."""
    a = E * A / L
    b1, b2, b3, b4 = 12 * E * I / L ** 3, 6 * E * I / L ** 2, 4 * E * I / L, 2 * E * I / L
    return np.array([
        [a, 0, 0, -a, 0, 0],
        [0, b1, b2, 0, -b1, b2],
        [0, b2, b3, 0, -b2, b4],
        [-a, 0, 0, a, 0, 0],
        [0, -b1, -b2, 0, b1, -b2],
        [0, b2, b4, 0, -b2, b3]], dtype=float)


def matriks_transformasi_2d(c, s):
    """d_lokal = T @ d_global, T 6x6."""
    r = np.array([[c, s, 0], [-s, c, 0], [0, 0, 1]], dtype=float)
    T = np.zeros((6, 6))
    T[:3, :3] = r
    T[3:, 3:] = r
    return T


def fef_trapesium_2d(L, q1, q2):
    """Gaya ujung jepit akibat beban trapesium tegak lurus elemen, POSITIF searah +y' lokal."""
    V1 = L / 20 * (7 * q1 + 3 * q2)
    V2 = L / 20 * (3 * q1 + 7 * q2)
    M1 = L ** 2 / 60 * (3 * q1 + 2 * q2)
    M2 = L ** 2 / 60 * (2 * q1 + 3 * q2)
    return np.array([0.0, -V1, -M1, 0.0, -V2, M2])


def status_tumpuan_2d(f):
    """Label tumpuan dari flag (dx, dy, rz), True = bebas."""
    f = tuple(bool(b) for b in f)
    if all(f):
        return 'bebas'
    if not any(f):
        return 'JEPIT (fixed)'
    if f == (False, False, True):
        return 'SENDI (pinned)'
    if f == (True, False, True):
        return 'ROL (tahan Y)'
    if f == (False, True, True):
        return 'ROL (tahan X)'
    return ' '.join(f'{n} {"bebas" if b else "jepit"}' for n, b in zip(('dx', 'dy', 'rz'), f))


def orientasi_2d(c, s):
    sudut = math.degrees(math.atan2(s, c))
    if abs(s) < 1e-6:
        return 'horizontal', sudut
    if abs(c) < 1e-6:
        return 'vertikal', sudut
    return 'miring', sudut


def data_elemen_2d(joint, member):
    """Baris tabel: No, J1, J2, L, D, orientasi, sudut (derajat), arah +y' (global X, Y)."""
    XZ = joint[:, 1:3]
    hasil = []
    for e, m in enumerate(member, start=1):
        j1, j2 = int(m[1]), int(m[2])
        L, c, s = arah_elemen(XZ[j1 - 1], XZ[j2 - 1])
        ori, sudut = orientasi_2d(c, s)
        y = np.where(np.abs([-s, c]) < 1e-10, 0.0, [-s, c])
        hasil.append((e, j1, j2, L, m[3], ori, sudut, f'[{y[0]:5.2f} {y[1]:5.2f}]'))
    return hasil


def info_elevasi_2d(joint):
    """Sama dengan versi 3D tetapi koordinat vertikal (y) ada di kolom ke-3."""
    j3 = np.zeros((joint.shape[0], 4))
    j3[:, 3] = joint[:, 2]
    return mc.info_elevasi(j3)


# ---------------------------------------------------------------- analisis
@dataclass
class Hasil2D:
    joint: np.ndarray
    member: np.ndarray
    bebas: np.ndarray
    nDOF: int
    perpindahan: np.ndarray      # nJ x 3 : dx, dy, rotasi
    gaya_lokal: np.ndarray       # nM x 6 : N1 V1 M1 N2 V2 M2
    gaya_global: np.ndarray      # nM x 6 : FX1 FY1 M1 FX2 FY2 M2
    reaksi: np.ndarray           # nJ x 3
    gelombang: dict              # None bila beban gelombang tidak aktif
    q_morison: np.ndarray        # nM x 2 : beban Morison tegak lurus (+y') di ujung 1 dan 2
    q_total: np.ndarray = None   # nM x 2 : beban merata total (Morison + pengguna)
    k: float = None              # bilangan gelombang (bila gelombang aktif)


def analisis_2d(joint, member, beban=None, gelombang=None, t_fase=None):
    """beban    : {nomor_elemen: (q1, q2)} kN/m, tegak lurus elemen, + searah y' lokal
    gelombang: None (tidak aktif) atau dict(T=, H=, d=, Cm=, Cd=) -> Morison, tanpa arus."""
    nJ, nM = joint.shape[0], member.shape[0]
    XZ = joint[:, 1:3]
    bebas = joint[:, 3:6] != 0
    nDOF = int(bebas.sum())
    kode = np.zeros((nJ, 3), dtype=int)
    kode[bebas] = np.arange(1, nDOF + 1)
    F = joint[:, 6:9][bebas]

    gel = None
    k = None
    t_fase = mc.T_FASE if t_fase is None else float(t_fase)
    if gelombang:
        k = mc.bilangan_gelombang(gelombang['T'], gelombang['d'])
        gel = dict(H=gelombang['H'], T=gelombang['T'], d=gelombang['d'], k=k,
                   omega=2 * math.pi / gelombang['T'], t=t_fase, pakai_w=mc.PAKAI_W)
        gelombang = dict(gelombang, t=t_fase)
        arus = dict(U0=0.0, n=0.0, d=gelombang['d'])          # tanpa arus

    K = np.zeros((nDOF, nDOF))
    F0 = np.zeros(nDOF)
    q_morison = np.zeros((nM, 2))
    q_total = np.zeros((nM, 2))
    elemen = []
    for e in range(nM):
        j1, j2 = int(member[e, 1]), int(member[e, 2])
        P1, P2 = XZ[j1 - 1], XZ[j2 - 1]
        D, tb, E = member[e, 3:6]
        A, I, _, _ = mc.properti_pipa(D, tb, E, 0.0)
        L, c, s = arah_elemen(P1, P2)
        Te = matriks_transformasi_2d(c, s)
        ke = matriks_kekakuan_2d(E, A, I, L)

        q1, q2 = (beban or {}).get(e + 1, (0.0, 0.0))
        if gel:
            ex = np.array([0.0, c, s])          # X 2D = arah gelombang = Y 3D
            for i, P in enumerate((P1, P2)):
                qG = mc.gaya_morison(np.array([0.0, P[0], P[1]]), ex, D,
                                     gelombang['Cm'], gelombang['Cd'], gel, arus)[0]
                q_morison[e, i] = -s * qG[1] + c * qG[2]          # komponen arah +y'
            q1, q2 = q1 + q_morison[e, 0], q2 + q_morison[e, 1]
        q_total[e] = [q1, q2]
        f0 = fef_trapesium_2d(L, q1, q2)

        ids = np.concatenate([kode[j1 - 1], kode[j2 - 1]])
        aktif = ids > 0
        idx = ids[aktif] - 1
        K[np.ix_(idx, idx)] += (Te.T @ ke @ Te)[np.ix_(aktif, aktif)]
        F0[idx] += (Te.T @ f0)[aktif]
        elemen.append((ids, aktif, Te, ke, f0))

    if nDOF > 0:
        try:
            d_bebas = np.linalg.solve(K, F - F0)
        except np.linalg.LinAlgError as exc:
            raise mc.InputError('Matriks kekakuan singular: struktur labil.\n'
                                'Periksa kode tumpuan di joint_2d.xlsx dan sambungan elemen.') from exc
        if np.linalg.cond(K) > 1 / np.finfo(float).eps:
            raise mc.InputError('Matriks kekakuan hampir singular: struktur kemungkinan labil.\n'
                                'Periksa kode tumpuan di joint_2d.xlsx dan sambungan elemen.')
    else:
        d_bebas = np.zeros(0)

    gaya_lokal = np.zeros((nM, 6))
    gaya_global = np.zeros((nM, 6))
    for e, (ids, aktif, Te, ke, f0) in enumerate(elemen):
        dg = np.zeros(6)
        dg[aktif] = d_bebas[ids[aktif] - 1]
        fl = ke @ (Te @ dg) + f0
        gaya_lokal[e] = fl
        gaya_global[e] = Te.T @ fl

    perpindahan = np.zeros((nJ, 3))
    perpindahan[kode > 0] = d_bebas[kode[kode > 0] - 1]

    reaksi = np.zeros((nJ, 3))
    for e in range(nM):
        reaksi[int(member[e, 1]) - 1] += gaya_global[e, 0:3]
        reaksi[int(member[e, 2]) - 1] += gaya_global[e, 3:6]
    reaksi = (reaksi - joint[:, 6:9]) * ~bebas

    return Hasil2D(joint, member, bebas, nDOF, perpindahan, gaya_lokal, gaya_global,
                   reaksi, gelombang, q_morison, q_total, k)
