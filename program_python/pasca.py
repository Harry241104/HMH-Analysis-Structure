"""Pasca-proses hasil analisis (dipakai mode 2D dan 3D):
gaya dalam di sepanjang elemen, bentuk lendutan, dan cek tegangan sederhana.

Mode 2D dipetakan ke bentuk 3D (bidang x-y lokal elemen, rotasi terhadap z lokal) sehingga
rumusnya satu untuk keduanya. Urutan komponen lokal ujung elemen:
[Fx Fy Fz Mx My Mz] ujung 1 lalu ujung 2 (gaya yang bekerja PADA elemen)."""
from dataclasses import dataclass, field

import numpy as np

import morison_core as mc
import struktur2d as s2

IDX2D = [0, 1, 5]            # (dx, dy, rz) / (Fx, Fy, M) mode 2D di dalam vektor 6 komponen


@dataclass
class Elemen:
    no: int
    j1: int
    j2: int
    P1: np.ndarray
    P2: np.ndarray
    R: np.ndarray                 # baris = sumbu lokal x, y, z (koordinat global)
    L: float
    D: float
    tb: float
    E: float
    A: float
    I: float
    J: float
    f: np.ndarray = None          # 12 gaya ujung lokal
    d: np.ndarray = None          # 12 perpindahan ujung lokal
    q: np.ndarray = field(default_factory=lambda: np.zeros(4))   # qy1 qy2 qz1 qz2 (total)


@dataclass
class Model:
    dim: int
    XYZ: np.ndarray               # nJ x 3 (2D: z = 0)
    elemen: list
    bebas: np.ndarray             # nJ x 6, True = bebas (2D: hanya indeks 0, 1, 5 yang bermakna)
    status: list                  # label tumpuan per joint
    beban_titik: np.ndarray       # nJ x 6
    perpindahan: np.ndarray = None    # nJ x 6
    reaksi: np.ndarray = None         # nJ x 6
    hasil: object = None              # objek hasil asli (Hasil / Hasil2D)

    @property
    def ada_hasil(self):
        return self.perpindahan is not None

    @property
    def arah_gelombang(self):
        """Indeks sumbu global arah rambat gelombang: 2D = X (0), 3D = Y (1)."""
        return 0 if self.dim == 2 else 1

    @property
    def sumbu_vertikal(self):
        return 1 if self.dim == 2 else 2

    def kekangan(self, j):
        """Flag bebas yang bermakna untuk joint j (0-based)."""
        return self.bebas[j, IDX2D] if self.dim == 2 else self.bebas[j]


# ---------------------------------------------------------------- pembentukan model
def model_3d(joint, member):
    XYZ = joint[:, 1:4].copy()
    elemen = []
    for e, m in enumerate(member, start=1):
        j1, j2 = int(m[1]), int(m[2])
        P1, P2 = XYZ[j1 - 1], XYZ[j2 - 1]
        D, tb, E, nu = m[3:7]
        A, I, J, _ = mc.properti_pipa(D, tb, E, nu)
        elemen.append(Elemen(e, j1, j2, P1, P2, mc.sumbu_lokal(P1, P2),
                             float(np.linalg.norm(P2 - P1)), D, tb, E, A, I, J))
    bebas = joint[:, 4:10] != 0
    status = [mc.status_tumpuan(b) for b in bebas]
    return Model(3, XYZ, elemen, bebas, status, joint[:, 10:16].copy())


def model_2d(joint, member):
    nJ = joint.shape[0]
    XYZ = np.zeros((nJ, 3))
    XYZ[:, :2] = joint[:, 1:3]
    elemen = []
    for e, m in enumerate(member, start=1):
        j1, j2 = int(m[1]), int(m[2])
        P1, P2 = XYZ[j1 - 1], XYZ[j2 - 1]
        D, tb, E = m[3:6]
        A, I, J, _ = mc.properti_pipa(D, tb, E, 0.0)
        L, c, s = s2.arah_elemen(P1[:2], P2[:2])
        R = np.array([[c, s, 0.0], [-s, c, 0.0], [0.0, 0.0, 1.0]])
        elemen.append(Elemen(e, j1, j2, P1, P2, R, L, D, tb, E, A, I, J))
    bebas = np.ones((nJ, 6), dtype=bool)
    bebas[:, IDX2D] = joint[:, 3:6] != 0
    status = [s2.status_tumpuan_2d(b) for b in joint[:, 3:6] != 0]
    beban = np.zeros((nJ, 6))
    beban[:, IDX2D] = joint[:, 6:9]
    return Model(2, XYZ, elemen, bebas, status, beban)


def _isi_perpindahan_lokal(model):
    for el in model.elemen:
        dg = np.concatenate([model.perpindahan[el.j1 - 1], model.perpindahan[el.j2 - 1]])
        el.d = np.concatenate([el.R @ dg[i:i + 3] for i in (0, 3, 6, 9)])


def isi_hasil_3d(model, h):
    model.hasil = h
    model.perpindahan = h.perpindahan.copy()
    model.reaksi = h.reaksi.copy()
    for el, f, q in zip(model.elemen, h.gaya_lokal, h.q_lokal):
        el.f, el.q = f.copy(), q.copy()
    _isi_perpindahan_lokal(model)
    return model


def isi_hasil_2d(model, h):
    nJ = model.XYZ.shape[0]
    model.hasil = h
    model.perpindahan = np.zeros((nJ, 6))
    model.perpindahan[:, IDX2D] = h.perpindahan
    model.reaksi = np.zeros((nJ, 6))
    model.reaksi[:, IDX2D] = h.reaksi
    for el, f, q in zip(model.elemen, h.gaya_lokal, h.q_total):
        el.f = np.zeros(12)
        el.f[[0, 1, 5, 6, 7, 11]] = f
        el.q = np.array([q[0], q[1], 0.0, 0.0])
    _isi_perpindahan_lokal(model)
    return model


# ---------------------------------------------------------------- gaya dalam
def gaya_dalam(el, n=41):
    """Gaya dalam pada n titik sepanjang elemen (potongan pada jarak x dari Ujung 1).
    N      : aksial, tarik positif
    Vy, Vz : geser = jumlah gaya di sebelah kiri potongan (arah +y lokal / +z lokal)
    T      : torsi;  My, Mz : momen lentur pada muka potongan positif (aturan tangan kanan)
    Untuk 2D, Mz adalah momen lentur; positif = serat sisi -y lokal tertarik (sagging)."""
    x = np.linspace(0.0, el.L, n)
    Fx1, Fy1, Fz1, Mx1, My1, Mz1 = el.f[:6]
    qy1, qy2, qz1, qz2 = el.q
    ky, kz = (qy2 - qy1) / el.L, (qz2 - qz1) / el.L
    satu = np.ones_like(x)
    return dict(
        x=x,
        N=-Fx1 * satu,
        Vy=Fy1 + qy1 * x + ky * x ** 2 / 2,
        Vz=Fz1 + qz1 * x + kz * x ** 2 / 2,
        T=-Mx1 * satu,
        My=-My1 - Fz1 * x - qz1 * x ** 2 / 2 - kz * x ** 3 / 6,
        Mz=-Mz1 + Fy1 * x + qy1 * x ** 2 / 2 + ky * x ** 3 / 6,
    )


# ---------------------------------------------------------------- lendutan
def _lendutan_beban(x, L, EI, q1, q2):
    """Lendutan balok jepit-jepit akibat beban trapesium (bagian partikular)."""
    k = (q2 - q1) / L
    return (q1 * x ** 4 / 24 + k * x ** 5 / 120 - (q1 * L / 12 + k * L ** 2 / 40) * x ** 3
            + (q1 * L ** 2 / 24 + k * L ** 3 / 60) * x ** 2) / EI


def lendutan(el, n=21):
    """Perpindahan sepanjang elemen: (x, lokal n x 3 [u v w], global n x 3)."""
    L = el.L
    x = np.linspace(0.0, L, n)
    xi = x / L
    N1, N2 = 1 - 3 * xi ** 2 + 2 * xi ** 3, L * (xi - 2 * xi ** 2 + xi ** 3)
    N3, N4 = 3 * xi ** 2 - 2 * xi ** 3, L * (-xi ** 2 + xi ** 3)
    u1, v1, w1, _, ty1, tz1, u2, v2, w2, _, ty2, tz2 = el.d
    EI = el.E * el.I
    u = u1 + (u2 - u1) * xi
    v = N1 * v1 + N2 * tz1 + N3 * v2 + N4 * tz2 + _lendutan_beban(x, L, EI, el.q[0], el.q[1])
    w = N1 * w1 - N2 * ty1 + N3 * w2 - N4 * ty2 + _lendutan_beban(x, L, EI, el.q[2], el.q[3])
    lokal = np.column_stack([u, v, w])
    return x, lokal, lokal @ el.R


def titik_elemen(el, n=21):
    """Koordinat global n titik sepanjang sumbu elemen."""
    t = np.linspace(0.0, 1.0, n)[:, None]
    return el.P1 + t * (el.P2 - el.P1)


# ---------------------------------------------------------------- tegangan
def cek_tegangan(model, izin_mpa, n=41):
    """Cek tegangan sederhana penampang pipa (MPa), nilai maksimum sepanjang elemen:
    sigma = |N|/A + M/W  (serat terluar),  tau = 2V/A + T r/J,  von Mises = sqrt(sigma^2 + 3 tau^2).
    Tidak mencakup tekuk, tekanan hidrostatik, maupun faktor keamanan peraturan."""
    baris = []
    for el in model.elemen:
        g = gaya_dalam(el, n)
        W = el.I / (el.D / 2)
        M = np.hypot(g['My'], g['Mz'])
        V = np.hypot(g['Vy'], g['Vz'])
        s_a = g['N'] / el.A / 1000
        s_b = M / W / 1000
        sig = np.abs(s_a) + s_b
        tau = (2 * V / el.A + np.abs(g['T']) * (el.D / 2) / el.J) / 1000
        vm = np.sqrt(sig ** 2 + 3 * tau ** 2)
        i = int(np.argmax(vm))
        baris.append(dict(no=el.no, N=float(g['N'][0]), M=float(M.max()), V=float(V.max()),
                          s_aksial=float(s_a[0]), s_lentur=float(s_b.max()), s_gab=float(sig.max()),
                          tau=float(tau.max()), vm=float(vm[i]), x=float(g['x'][i]),
                          rasio=float(vm[i] / izin_mpa) if izin_mpa > 0 else float('nan')))
    return baris


# ---------------------------------------------------------------- ringkasan
def ringkasan(model):
    """Angka-angka utama hasil analisis."""
    P, R = model.perpindahan, model.reaksi
    trans = np.linalg.norm(P[:, :3], axis=1)
    jd = int(np.argmax(trans))
    Mres = np.linalg.norm(R[:, 3:6], axis=1)
    jm = int(np.argmax(Mres))
    Mel, eM = 0.0, 1
    for el in model.elemen:
        g = gaya_dalam(el, 21)
        m = float(np.hypot(g['My'], g['Mz']).max())
        if m > Mel:
            Mel, eM = m, el.no
    return dict(d_maks=float(trans[jd]), j_d=jd + 1, R_total=R.sum(axis=0),
                geser_dasar=float(-R[:, model.arah_gelombang].sum()),
                M_tumpuan=float(Mres[jm]), j_M=jm + 1, M_elemen=Mel, e_M=eM)
