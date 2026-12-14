"""Animasi 3D: muka air gelombang merambat melewati struktur, elemen diwarnai sesuai
besar beban Morison per satuan panjang q (kN/m) pada setiap titik di sepanjang elemen.

Tampilan selalu 3D dengan konvensi: Y = arah rambat gelombang, Z = vertikal (z = 0 di MWL).
Model 2D (bidang X-Y) dipetakan ke (0, x, y) seperti di struktur2d.analisis_2d."""
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import math

import numpy as np
from matplotlib import colormaps
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.cm import ScalarMappable
from matplotlib.colors import Normalize, to_rgba
from matplotlib.figure import Figure
from mpl_toolkits.mplot3d.art3d import Line3DCollection

import gambar
import morison_core as mc

N_SUB = 17              # titik hitung per elemen
N_PER_T = 36            # frame per periode gelombang
PETA_WARNA = 'turbo'


# ---------------------------------------------------------------- data
def hitung_data(model, p, durasi):
    """Hitung muka air dan beban Morison di sepanjang setiap elemen untuk setiap frame."""
    T, H, d, Cm, Cd = p['T'], p['H'], p['d'], p['Cm'], p['Cd']
    arus = dict(U0=p.get('U0', 0.0), n=p.get('n', 0.0), d=d)
    k = mc.bilangan_gelombang(T, d)
    omega = 2 * math.pi / T
    n_frame = max(int(round(N_PER_T * durasi / T)), 2)
    t = np.arange(n_frame) * T / N_PER_T

    ke3 = (lambda P: np.array([0.0, P[0], P[1]])) if model.dim == 2 else (lambda P: np.asarray(P, float))
    s = np.linspace(0.0, 1.0, N_SUB)
    titik, arah, panjang, diam = [], [], [], []
    for el in model.elemen:
        P1, P2 = ke3(el.P1), ke3(el.P2)
        titik.append(P1 + s[:, None] * (P2 - P1))
        L = float(np.linalg.norm(P2 - P1))
        arah.append((P2 - P1) / L)
        panjang.append(L)
        diam.append(el.D)
    titik = np.array(titik)                         # nE x N_SUB x 3
    nE = len(model.elemen)

    q = np.zeros((n_frame, nE, N_SUB))              # besar beban normal (kN/m)
    F = np.zeros((n_frame, nE))                     # gaya arah gelombang per elemen (kN), sama dg Scan
    for i, ti in enumerate(t):
        gel = dict(H=H, T=T, d=d, k=k, omega=omega, t=float(ti), pakai_w=mc.PAKAI_W)
        for e in range(nE):
            qY = np.zeros(N_SUB)
            for j in range(N_SUB):
                qv = mc.gaya_morison(titik[e, j], arah[e], diam[e], Cm, Cd, gel, arus)[0]
                q[i, e, j] = float(np.linalg.norm(qv))
                qY[j] = qv[1]
            F[i, e] = panjang[e] * (qY[0] + qY[-1]) / 2

    joint3 = np.array([ke3(P) for P in model.XYZ])
    tumpuan = [gambar.jenis_tumpuan(model, j) for j in range(len(model.XYZ))]
    return dict(dim=model.dim, t=t, T=T, H=H, d=d, k=k, omega=omega, L=2 * math.pi / k,
                titik=titik, q=q, F=F, joint=joint3, tumpuan=tumpuan,
                no=[el.no for el in model.elemen])


# ---------------------------------------------------------------- gambar
class Penggambar:
    """Menggambar satu frame animasi pada sebuah Figure (dipakai jendela dan simpan GIF)."""

    def __init__(self, fig, data, pal, pilih=None, sudut=None):
        self.fig, self.data, self.pal, self.pilih = fig, data, pal, pilih
        D = data
        fig.clear()
        fig.set_facecolor(pal['kartu'])

        # ---- batas ruang gambar
        P = D['joint']
        lo, hi = P.min(axis=0), P.max(axis=0)
        span = float(max(np.ptp(P, axis=0).max(), 1.0))
        m = 0.25 * span
        if D['dim'] == 2:
            xr = (-0.35 * span, 0.35 * span)
        else:
            xr = (lo[0] - m, hi[0] + m)
        yr = (lo[1] - m, hi[1] + m)
        zr = (min(lo[2], -D['d']) - 0.05 * span, max(hi[2], D['H'] / 2) + 0.12 * span)
        self.xg = np.linspace(*xr, 12)
        self.yg = np.linspace(*yr, 70)
        self.Xg, self.Yg = np.meshgrid(self.xg, self.yg)
        self.xc = P[:, 0].mean() if D['dim'] == 3 else 0.0

        # ---- sumbu 3D
        ax = fig.add_axes([0.0, 0.27, 0.86, 0.64], projection='3d')
        self.ax = ax
        ax.set_facecolor(pal['kartu'])
        for s in (ax.xaxis, ax.yaxis, ax.zaxis):
            s.set_pane_color(to_rgba(pal['kartu']))
            s.pane.set_edgecolor(pal['garis'])
            s._axinfo['grid']['color'] = pal['grid']
            s._axinfo['grid']['linewidth'] = 0.6
            s.label.set_color(pal['teks2'])
            s.line.set_color(pal['garis'])
        ax.tick_params(colors=pal['teks2'], labelsize=8)
        if D['dim'] == 2:
            ax.set_xlabel('lebar tampilan (m)')
            ax.set_ylabel('X (m)   → arah gelombang')
            ax.set_zlabel('Y (m)')
        else:
            ax.set_xlabel('X (m)')
            ax.set_ylabel('Y (m)   → arah gelombang')
            ax.set_zlabel('Z (m)')
        ax.set_xlim(*xr)
        ax.set_ylim(*yr)
        ax.set_zlim(*zr)
        ax.set_box_aspect((xr[1] - xr[0], yr[1] - yr[0], zr[1] - zr[0]))
        elev, azim = sudut or (20, -50)
        ax.view_init(elev=elev, azim=azim)

        # dasar laut
        ax.plot_surface(self.Xg[::23, ::11], self.Yg[::23, ::11], np.full_like(self.Xg[::23, ::11], -D['d']),
                        color=pal['dasar'], alpha=0.25, shade=False)

        # ---- elemen berwarna
        qmax = float(D['q'].max()) or 1.0
        self.norm = Normalize(0.0, qmax)
        self.cmap = colormaps[PETA_WARNA]
        seg = []
        for e in range(len(D['no'])):
            T_ = D['titik'][e]
            seg += [T_[j:j + 2] for j in range(N_SUB - 1)]
        self.garis = Line3DCollection(seg, cmap=self.cmap, norm=self.norm, linewidths=6, capstyle='round', zorder=5)
        ax.add_collection3d(self.garis)
        ax.plot(P[:, 0], P[:, 1], P[:, 2], linestyle='none', marker='o', markersize=4, color=pal['joint'], zorder=6)
        for j, jenis in enumerate(D['tumpuan']):
            if jenis:
                ax.plot([P[j, 0]], [P[j, 1]], [P[j, 2]], linestyle='none', marker='s', markersize=10,
                        color=pal['tumpuan'], zorder=6)
        for e, no in enumerate(D['no']):
            c = D['titik'][e][N_SUB // 2]
            tebal = 'bold' if no == pilih else 'normal'
            ax.text(c[0], c[1], c[2], f'  E{no}', fontsize=9, fontweight=tebal,
                    color=pal['aksen'] if no == pilih else pal['teks2'], zorder=7)

        cax = fig.add_axes([0.87, 0.36, 0.018, 0.52])
        cb = fig.colorbar(ScalarMappable(self.norm, self.cmap), cax=cax)
        cb.set_label('beban Morison q (kN/m)', color=pal['teks2'])
        cb.ax.tick_params(colors=pal['teks2'], labelsize=8)
        cb.outline.set_edgecolor(pal['garis'])

        self.judul = fig.text(0.5, 0.985, '', ha='center', va='top', color=pal['teks'], fontsize=11, fontweight='bold')
        self.permukaan = None
        self.profil, = ax.plot(np.full_like(self.yg, self.xc), self.yg, 0 * self.yg, color=pal['air'], lw=2.2, zorder=4)

        # ---- grafik gaya terhadap waktu
        a2 = fig.add_axes([0.08, 0.075, 0.86, 0.17])
        self.a2 = a2
        gambar._gaya_2d(a2, pal)
        if pilih:
            self.seri = D['F'][:, D['no'].index(pilih)]
            nama = f'Elemen {pilih}'
        else:
            self.seri = D['F'].sum(axis=1)
            nama = 'Total semua elemen'
        self.nama = nama
        a2.plot(D['t'], self.seri, color=pal['aksen'], lw=2)
        a2.axhline(0, color=pal['garis'], lw=1)
        a2.set_xlim(D['t'][0], D['t'][-1])
        a2.set_xlabel('waktu t (s)', fontsize=9)
        a2.set_ylabel(f'{nama}\nF arah gel. (kN)', fontsize=8)
        self.garis_t = a2.axvline(0, color=pal['teks2'], lw=1, ls='--')
        self.titik_t, = a2.plot([0], [0], 'o', color=pal['aksen'], markersize=8, markeredgecolor=pal['teks'], zorder=5)

    def sudut(self):
        return self.ax.elev, self.ax.azim

    def frame(self, i):
        D = self.data
        t = D['t'][i]
        eta = D['H'] / 2 * np.cos(D['k'] * self.Yg - D['omega'] * t)
        if self.permukaan is not None:
            self.permukaan.remove()
        self.permukaan = self.ax.plot_surface(self.Xg, self.Yg, eta, color=self.pal['air'], alpha=0.30,
                                              shade=False, linewidth=0, rcount=12, ccount=70)
        self.profil.set_data_3d(np.full_like(self.yg, self.xc), self.yg,
                                D['H'] / 2 * np.cos(D['k'] * self.yg - D['omega'] * t))
        q = D['q'][i]
        self.garis.set_array(((q[:, :-1] + q[:, 1:]) / 2).ravel())
        F = self.seri[i]
        self.judul.set_text(f't = {t:5.2f} s   |   {self.nama}: F = {F:8.2f} kN   |   '
                            f'q maks saat ini = {q.max():.2f} kN/m\n'
                            f'H = {D["H"]:g} m,  T = {D["T"]:g} s,  d = {D["d"]:g} m,  L = {D["L"]:.1f} m')
        self.garis_t.set_xdata([t, t])
        self.titik_t.set_data([t], [F])


# ---------------------------------------------------------------- jendela
class JendelaAnimasi(tk.Toplevel):
    def __init__(self, master, data, pal, pilih=None, folder=None, nama='animasi'):
        super().__init__(master)
        self.title('Animasi 3D gelombang - HMH Analysis Structure')
        self.geometry('1000x820')
        self.configure(bg=pal['bg'])
        self.data, self.pal, self.pilih, self.folder, self.nama = data, pal, pilih, folder, nama
        self.i = 0
        self.jalan = True
        self._id = None
        n = len(data['t'])
        self.dt_ms = data['T'] / N_PER_T * 1000

        bar = ttk.Frame(self, padding=(10, 8))
        bar.pack(fill='x')
        self.btn = ttk.Button(bar, text='Jeda', width=8, style='Accent.TButton', command=self.putar)
        self.btn.pack(side='left')
        self.var_i = tk.IntVar(value=0)
        ttk.Scale(bar, from_=0, to=n - 1, variable=self.var_i, length=320,
                  command=lambda _: self._geser()).pack(side='left', padx=10)
        ttk.Label(bar, text='Kecepatan').pack(side='left')
        self.var_kec = tk.StringVar(value='1x')
        ttk.Combobox(bar, textvariable=self.var_kec, values=('0.25x', '0.5x', '1x', '2x'), width=6,
                     state='readonly').pack(side='left', padx=(6, 12))
        ttk.Button(bar, text='Simpan GIF...', command=self.simpan_gif).pack(side='right')
        ttk.Button(bar, text='Simpan gambar...', command=self.simpan_png).pack(side='right', padx=6)
        self.lbl = ttk.Label(self, text='Klik-tahan lalu geser pada gambar untuk memutar sudut pandang. '
                                        'Warna elemen = besar beban Morison q di titik itu (skala tetap selama animasi).',
                             font='SunValleyCaptionFont', padding=(10, 0))
        self.lbl.pack(fill='x')

        self.fig = Figure(figsize=(9.6, 7.4), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)
        self.gb = Penggambar(self.fig, data, pal, pilih)
        self.gb.frame(0)
        self.canvas.draw()
        self.protocol('WM_DELETE_WINDOW', self.tutup)
        self._id = self.after(200, self._langkah)

    def _tampil(self, i):
        self.i = i % len(self.data['t'])
        self.gb.frame(self.i)
        self.canvas.draw_idle()

    def _langkah(self):
        if not self.winfo_exists():
            return
        if self.jalan:
            self._tampil(self.i + 1)
            self.var_i.set(self.i)
        kec = float(self.var_kec.get().rstrip('x'))
        self._id = self.after(int(max(self.dt_ms / kec, 40)), self._langkah)

    def _geser(self):
        i = int(round(self.var_i.get()))
        if i != self.i:
            self._tampil(i)

    def putar(self):
        self.jalan = not self.jalan
        self.btn.configure(text='Jeda' if self.jalan else 'Putar')

    def tutup(self):
        if self._id:
            self.after_cancel(self._id)
        self.destroy()

    def simpan_png(self):
        p = filedialog.asksaveasfilename(parent=self, title='Simpan gambar', defaultextension='.png',
                                         initialdir=self.folder, initialfile=f'animasi_{self.nama}_t{self.i}.png',
                                         filetypes=[('Gambar PNG', '*.png')])
        if p:
            self.fig.savefig(p, dpi=150, facecolor=self.fig.get_facecolor())

    def simpan_gif(self):
        p = filedialog.asksaveasfilename(parent=self, title='Simpan animasi GIF', defaultextension='.gif',
                                         initialdir=self.folder, initialfile=f'animasi_{self.nama}.gif',
                                         filetypes=[('Animasi GIF', '*.gif')])
        if not p:
            return
        jalan, self.jalan = self.jalan, False
        self.configure(cursor='watch')
        try:
            simpan_gif(p, self.data, self.pal, self.pilih, self.gb.sudut(),
                       progres=lambda k, n: (self.lbl.configure(text=f'Menyimpan GIF... frame {k}/{n}'),
                                             self.update_idletasks()))
        except OSError as exc:
            messagebox.showerror('Simpan GIF', f'Gagal menyimpan:\n{exc}', parent=self)
        else:
            self.lbl.configure(text=f'GIF disimpan: {p}')
        finally:
            self.configure(cursor='')
            self.jalan = jalan


def simpan_gif(path, data, pal, pilih=None, sudut=None, ukuran=(9.6, 7.4), dpi=90, progres=None):
    from PIL import Image
    fig = Figure(figsize=ukuran, dpi=dpi)
    kanvas = FigureCanvasAgg(fig)
    gb = Penggambar(fig, data, pal, pilih, sudut)
    n = len(data['t'])
    gambar_ = []
    for i in range(n):
        gb.frame(i)
        kanvas.draw()
        img = Image.fromarray(np.asarray(kanvas.buffer_rgba())[..., :3].copy())
        gambar_.append(img.convert('P', palette=Image.ADAPTIVE, colors=255))
        if progres:
            progres(i + 1, n)
    durasi = int(round(data['T'] / N_PER_T * 1000))
    gambar_[0].save(path, save_all=True, append_images=gambar_[1:], duration=durasi, loop=0, optimize=True)
    return path
