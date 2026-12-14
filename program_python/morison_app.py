"""HMH Analysis Structure - analisis struktur 2D/3D akibat beban gelombang & arus (Morison).
Jendela utama: header, beranda (pilih 2D / 3D), panel analisis, tema terang/gelap, dan proyek."""
import json
import math
import tkinter as tk
import traceback
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import matplotlib
matplotlib.use('TkAgg')
import sv_ttk

from panel import Panel2D, Panel3D
from tema import FONT, judul_gelap, palet
from ui_umum import (EKSTENSI_PROYEK, JUDUL, VERSI, WINDOWS, file_pengaturan, folder_program, muat_pengaturan,
                     simpan_pengaturan, sumber)

KELAS = {'2D': Panel2D, '3D': Panel3D}
KETERANGAN = {
    '2D': ('Struktur 2D', 'Rangka bidang X-Y',
           ['3 DOF per joint (dx, dy, rotasi)', 'Beban titik, beban merata, gelombang (opsional)',
            'Diagram momen, geser, dan aksial pada struktur', 'Input: joint_2d.xlsx dan member_2d.xlsx']),
    '3D': ('Struktur 3D', 'Rangka ruang X-Y-Z',
           ['6 DOF per joint (dx, dy, dz, rx, ry, rz)', 'Beban titik, beban merata, gelombang + arus',
            'Bentuk deformasi 3D dan gaya dalam per elemen', 'Input: joint.xlsx dan member.xlsx']),
}


class Aplikasi(tk.Tk):
    def __init__(self):
        super().__init__()
        self.atur = muat_pengaturan()
        self.tema = 'dark' if self.atur.get('tema') == 'dark' else 'light'
        self.pal = palet(self.tema)
        self.title(JUDUL)
        self.geometry(self.atur.get('geometri') or '1440x900')
        self.minsize(1180, 720)
        self.gambar_ikon = {}
        for nama in ('ikon.png', 'ikon_28.png'):
            try:
                self.gambar_ikon[nama] = tk.PhotoImage(file=str(sumber(nama)))
            except Exception:
                pass
        if 'ikon.png' in self.gambar_ikon:
            self.iconphoto(True, self.gambar_ikon['ikon.png'])
        sv_ttk.set_theme(self.tema)
        self._gaya()

        self.panel, self.file_proyek, self.aktif = {}, {}, None
        self._bangun_header()
        self._bangun_status()
        self.isi = ttk.Frame(self)
        self.isi.pack(fill='both', expand=True)
        self.beranda = None
        self.tampil('beranda')

        self.bind('<F5>', lambda e: self._hitung())
        self.bind('<Control-s>', lambda e: self.simpan_proyek())
        self.bind('<Control-o>', lambda e: self.buka_proyek())
        self.protocol('WM_DELETE_WINDOW', self.tutup)
        self.after(60, lambda: judul_gelap(self, self.tema == 'dark'))
        self.after(200, self._tutup_splash)

    # ---------------------------------------------------------------- gaya
    def _gaya(self):
        g = ttk.Style(self)
        g.configure('Besar.Accent.TButton', font=(FONT, 12, 'bold'), padding=(10, 9))
        g.configure('TLabelframe.Label', font=(FONT, 10, 'bold'))
        g.configure('Treeview', rowheight=26)
        g.configure('TNotebook.Tab', padding=(10, 5))
        g.configure('Tautan.TButton', padding=(8, 3))

    def _tutup_splash(self):
        try:
            import pyi_splash                    # hanya ada di dalam exe
            pyi_splash.close()
        except Exception:
            pass

    def report_callback_exception(self, exc, val, tb):
        """Kesalahan tak terduga: tampilkan pesan dan catat ke file log (exe tidak punya konsol)."""
        teks = ''.join(traceback.format_exception(exc, val, tb))
        try:
            log = file_pengaturan().parent / 'kesalahan.log'
            log.parent.mkdir(parents=True, exist_ok=True)
            log.write_text(teks, encoding='utf-8')
        except Exception:
            log = None
        messagebox.showerror('Terjadi kesalahan', f'{type(val).__name__}: {val}\n\n'
                             + (f'Rincian dicatat di:\n{log}' if log else teks[-600:]))

    # ---------------------------------------------------------------- header & status
    def _bangun_header(self):
        self.header = tk.Frame(self, height=50)
        self.header.pack(fill='x')
        self.lbl_logo = tk.Label(self.header, image=self.gambar_ikon.get('ikon_28.png'), bd=0)
        self.lbl_logo.pack(side='left', padx=(14, 8), pady=8)
        self.lbl_nama = tk.Label(self.header, text=JUDUL, font=(FONT, 13, 'bold'))
        self.lbl_nama.pack(side='left', padx=(0, 22))
        self.nav = {}
        for kunci, teks in (('beranda', 'Beranda'), ('2D', 'Analisis 2D'), ('3D', 'Analisis 3D')):
            b = tk.Button(self.header, text=teks, bd=0, relief='flat', padx=16, pady=10, cursor='hand2',
                          font=(FONT, 10, 'bold'), command=lambda k=kunci: self.tampil(k))
            b.pack(side='left')
            b.bind('<Enter>', lambda e, k=kunci: self._warna_nav(k, True))
            b.bind('<Leave>', lambda e, k=kunci: self._warna_nav(k, False))
            self.nav[kunci] = b
        self.btn_tema = tk.Button(self.header, bd=0, relief='flat', padx=14, pady=10, cursor='hand2',
                                  font=(FONT, 10), command=self.ganti_tema)
        self.btn_tema.pack(side='right', padx=(0, 8))
        self.btn_proyek = tk.Menubutton(self.header, text='Proyek  ▾', bd=0, relief='flat', padx=14, pady=10,
                                        cursor='hand2', font=(FONT, 10))
        self.btn_proyek.pack(side='right')
        self.menu = tk.Menu(self.btn_proyek, tearoff=0)
        self.btn_proyek.configure(menu=self.menu)
        self._isi_menu()
        self._warna_header()

    def _isi_menu(self):
        m = self.menu
        m.delete(0, 'end')
        m.add_command(label='Buka proyek...', accelerator='Ctrl+O', command=self.buka_proyek)
        m.add_command(label='Simpan proyek', accelerator='Ctrl+S', command=self.simpan_proyek)
        m.add_command(label='Simpan proyek sebagai...', command=lambda: self.simpan_proyek(True))
        terakhir = [p for p in self.atur.get('proyek_terakhir', []) if Path(p).is_file()][:6]
        if terakhir:
            m.add_separator()
            for p in terakhir:
                m.add_command(label=Path(p).name, command=lambda p=p: self.buka_proyek(p))
        m.add_separator()
        m.add_command(label='Tentang aplikasi', command=self.tentang)

    def _warna_nav(self, kunci, sorot=False):
        aktif = kunci == self.aktif
        bg = '#1D5FA8' if aktif else ('#17508F' if sorot else self.pal['header'])
        self.nav[kunci].configure(bg=bg, fg='white' if aktif or sorot else '#D5E2F2',
                                  activebackground='#1D5FA8', activeforeground='white')

    def _warna_header(self):
        h = self.pal['header']
        self.header.configure(bg=h)
        self.lbl_logo.configure(bg=h)
        self.lbl_nama.configure(bg=h, fg='white')
        for w in (self.btn_tema, self.btn_proyek):
            w.configure(bg=h, fg='#D5E2F2', activebackground='#17508F', activeforeground='white')
        self.btn_tema.configure(text='☀  Tema terang' if self.tema == 'dark' else '☾  Tema gelap')
        for k in self.nav:
            self._warna_nav(k)

    def _bangun_status(self):
        bar = ttk.Frame(self, padding=(12, 4))
        bar.pack(side='bottom', fill='x')
        ttk.Separator(self).pack(side='bottom', fill='x')
        self.lbl_status = ttk.Label(bar, text='Siap.', font='SunValleyCaptionFont')
        self.lbl_status.pack(side='left')
        ttk.Label(bar, text=f'versi {VERSI}', font='SunValleyCaptionFont').pack(side='right')

    def status(self, teks):
        self.lbl_status.configure(text=teks or 'Siap.')

    # ---------------------------------------------------------------- beranda
    def _bangun_beranda(self):
        f = ttk.Frame(self.isi)
        tengah = ttk.Frame(f)
        tengah.place(relx=0.5, rely=0.47, anchor='center')
        ttk.Label(tengah, text=JUDUL, font=(FONT, 30, 'bold')).pack()
        self.lbl_sub = ttk.Label(tengah, font=(FONT, 12),
                                 text='Analisis struktur metode kekakuan langsung  •  beban gelombang Airy & arus (Morison)')
        self.lbl_sub.pack(pady=(4, 26))
        baris = ttk.Frame(tengah)
        baris.pack()
        self.kanvas = {}
        for i, kunci in enumerate(('2D', '3D')):
            nama, sub, butir = KETERANGAN[kunci]
            kartu = ttk.Frame(baris, style='Card.TFrame', padding=20)
            kartu.grid(row=0, column=i, padx=14, sticky='n')
            c = tk.Canvas(kartu, width=330, height=180, highlightthickness=0, bd=0)
            c.pack()
            self.kanvas[kunci] = c
            ttk.Label(kartu, text=nama, font=(FONT, 17, 'bold')).pack(anchor='w', pady=(12, 0))
            ttk.Label(kartu, text=sub, font=(FONT, 10)).pack(anchor='w')
            ttk.Label(kartu, text='\n'.join(f'•  {b}' for b in butir), justify='left',
                      font=(FONT, 10)).pack(anchor='w', pady=(10, 14))
            ttk.Button(kartu, text=f'Buka analisis {kunci}', style='Besar.Accent.TButton',
                       command=lambda k=kunci: self.tampil(k)).pack(fill='x')
        bawah = ttk.Frame(tengah)
        bawah.pack(pady=(26, 0))
        ttk.Button(bawah, text='Buka proyek tersimpan...', command=self.buka_proyek).pack(side='left', padx=4)
        self.frame_terakhir = ttk.Frame(bawah)
        self.frame_terakhir.pack(side='left', padx=(10, 0))
        self._isi_terakhir()
        return f

    def _isi_terakhir(self):
        for w in self.frame_terakhir.winfo_children():
            w.destroy()
        terakhir = [p for p in self.atur.get('proyek_terakhir', []) if Path(p).is_file()][:3]
        if terakhir:
            ttk.Label(self.frame_terakhir, text='Terakhir:', font='SunValleyCaptionFont').pack(side='left', padx=(0, 4))
        for p in terakhir:
            ttk.Button(self.frame_terakhir, text=Path(p).stem, style='Tautan.TButton',
                       command=lambda p=p: self.buka_proyek(p)).pack(side='left', padx=2)

    def _gambar_ilustrasi(self):
        pal = self.pal
        bg = ttk.Style().lookup('Card.TFrame', 'background') or pal['kartu']
        for kunci, c in self.kanvas.items():
            c.delete('all')
            c.configure(bg=pal['kartu'])
            w, h = 330, 180
            c.create_rectangle(0, 62, w, h - 22, fill='#12324F' if self.tema == 'dark' else '#E7F3FD', outline='')
            titik = [(x, 62 + 5 * math.sin(x / 17)) for x in range(0, w + 1, 6)]
            c.create_line(*sum(titik, ()), fill=pal['air'], width=2, smooth=True)
            c.create_line(0, h - 22, w, h - 22, fill=pal['dasar'], width=3)
            if kunci == '2D':
                x1, x2, y1, y2 = 95, 235, 88, h - 22
                for a, b in (((x1, y2), (x1, y1)), ((x1, y1), (x2, y1)), ((x2, y1), (x2, y2))):
                    c.create_line(*a, *b, fill=pal['elemen'], width=5, capstyle='round')
                for x in (x1, x2):
                    c.create_polygon(x, y2, x - 10, y2 + 14, x + 10, y2 + 14, fill=pal['tumpuan'], outline='')
                for x in range(x1, x2 + 1, 28):
                    c.create_line(x, y1 - 30, x, y1 - 5, fill=pal['merata'], width=2, arrow='last')
                c.create_line(x1, y1 - 30, x2, y1 - 30, fill=pal['merata'], width=2)
                c.create_line(40, 112, 88, 112, fill=pal['beban'], width=3, arrow='last')
            else:
                def proj(x, y, z):
                    return 165 + 62 * x + 26 * y, 150 - 58 * z - 13 * y
                tingkat = [(1.0, 0.0), (0.72, 1.0), (0.48, 2.0)]
                sudut = [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                P = [[proj(sx * s, sy * s, z) for sx, sy in sudut] for s, z in tingkat]
                for lv in range(3):
                    for i in range(4):
                        c.create_line(*P[lv][i], *P[lv][(i + 1) % 4], fill=pal['elemen'], width=3)
                for lv in range(2):
                    for i in range(4):
                        c.create_line(*P[lv][i], *P[lv + 1][i], fill=pal['elemen'], width=4, capstyle='round')
                        c.create_line(*P[lv][i], *P[lv + 1][(i + 1) % 4], fill=pal['elemen'], width=2)
                for x, y in P[0]:
                    c.create_rectangle(x - 6, y - 4, x + 6, y + 8, fill=pal['tumpuan'], outline='')
                c.create_line(30, 100, 80, 100, fill=pal['beban'], width=3, arrow='last')
        self.lbl_sub.configure(foreground=pal['teks2'])

    # ---------------------------------------------------------------- navigasi
    def tampil(self, kunci):
        if kunci != 'beranda' and kunci not in self.panel:
            self.status(f'Menyiapkan analisis {kunci}...')
            self.update_idletasks()
            awal = self.atur.get('terakhir', {}).get(kunci)
            self.panel[kunci] = KELAS[kunci](self.isi, self, awal if isinstance(awal, dict) else None)
            self.status('')
        if kunci == 'beranda' and self.beranda is None:
            self.beranda = self._bangun_beranda()
            self._gambar_ilustrasi()
        for w in self.isi.winfo_children():
            w.pack_forget()
        (self.beranda if kunci == 'beranda' else self.panel[kunci]).pack(fill='both', expand=True)
        self.aktif = kunci
        self.title(JUDUL if kunci == 'beranda' else f'{JUDUL}  -  {self.panel[kunci].JUDUL}')
        for k in self.nav:
            self._warna_nav(k)

    def _hitung(self):
        if self.aktif in self.panel:
            self.panel[self.aktif].hitung()

    def ganti_tema(self):
        self.tema = 'light' if self.tema == 'dark' else 'dark'
        self.pal = palet(self.tema)
        sv_ttk.set_theme(self.tema)
        self._gaya()
        self._warna_header()
        self._gambar_ilustrasi()
        for p in self.panel.values():
            p.ganti_tema()
        judul_gelap(self, self.tema == 'dark')
        self.update_idletasks()

    # ---------------------------------------------------------------- proyek
    def _catat_proyek(self, path):
        daftar = [str(path)] + [p for p in self.atur.get('proyek_terakhir', []) if p != str(path)]
        self.atur['proyek_terakhir'] = daftar[:8]
        self._isi_menu()
        if self.beranda is not None:
            self._isi_terakhir()

    def simpan_proyek(self, sebagai=False):
        if self.aktif not in self.panel:
            messagebox.showinfo('Simpan proyek', 'Buka dulu Analisis 2D atau 3D, lalu simpan proyeknya.')
            return
        path = self.file_proyek.get(self.aktif)
        if sebagai or not path:
            path = filedialog.asksaveasfilename(
                title='Simpan proyek', defaultextension=EKSTENSI_PROYEK, initialdir=self.panel[self.aktif].var_folder.get(),
                filetypes=[('Proyek HMH Analysis Structure', f'*{EKSTENSI_PROYEK}')])
            if not path:
                return
        data = dict(aplikasi=JUDUL, versi=VERSI, mode=self.aktif, keadaan=self.panel[self.aktif].keadaan())
        try:
            Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding='utf-8')
        except OSError as exc:
            messagebox.showerror('Simpan proyek', f'Gagal menyimpan:\n{exc}')
            return
        self.file_proyek[self.aktif] = path
        self._catat_proyek(path)
        self.status(f'Proyek disimpan: {path}')

    def buka_proyek(self, path=None):
        if not path:
            path = filedialog.askopenfilename(title='Buka proyek', initialdir=folder_program(),
                                              filetypes=[('Proyek HMH Analysis Structure', f'*{EKSTENSI_PROYEK}'),
                                                         ('Semua file', '*.*')])
            if not path:
                return
        try:
            data = json.loads(Path(path).read_text(encoding='utf-8'))
            mode, keadaan = data['mode'], data['keadaan']
            if mode not in KELAS:
                raise ValueError('mode tidak dikenal')
        except Exception as exc:
            messagebox.showerror('Buka proyek', f'File proyek tidak bisa dibaca:\n{exc}')
            return
        self.tampil(mode)
        if not self.panel[mode].terapkan(keadaan):
            messagebox.showwarning('Buka proyek', 'File input joint/member yang dicatat di proyek ini tidak ditemukan:\n'
                                   f"{keadaan.get('joint')}\n{keadaan.get('member')}\n\nPilih ulang file inputnya.")
        self.file_proyek[mode] = path
        self._catat_proyek(path)
        self.status(f'Proyek dibuka: {path}')

    def tentang(self):
        messagebox.showinfo('Tentang aplikasi', (
            f'{JUDUL}  versi {VERSI}\n\n'
            'Analisis struktur rangka 2D dan 3D dengan metode kekakuan langsung.\n'
            'Beban gelombang teori Airy dan arus (power law) melalui persamaan Morison.\n\n'
            'Fitur: bentuk deformasi, diagram gaya dalam, cek tegangan sederhana,\n'
            'scan fase gelombang, laporan PDF, dan penyimpanan proyek.'))

    def tutup(self):
        self.atur['tema'] = self.tema
        if self.state() == 'normal':
            self.atur['geometri'] = self.geometry()
        self.atur.setdefault('terakhir', {})
        for kunci, p in self.panel.items():
            if p.joint is not None:
                self.atur['terakhir'][kunci] = p.keadaan()
        simpan_pengaturan(self.atur)
        self.destroy()


def main():
    if WINDOWS:
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)     # tampilan tajam di layar HD
        except Exception:
            pass
    Aplikasi().mainloop()


if __name__ == '__main__':
    main()
