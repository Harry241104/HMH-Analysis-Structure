"""Komponen antarmuka yang dipakai berulang: panel gulir, tabel, kartu angka, dan bidang gambar."""
import tkinter as tk
from tkinter import filedialog, ttk

from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure


class PanelGulir(ttk.Frame):
    """Bingkai dengan gulir vertikal (roda mouse aktif saat kursor di atasnya)."""

    def __init__(self, induk, lebar=400):
        super().__init__(induk)
        self.canvas = tk.Canvas(self, highlightthickness=0, bd=0, width=lebar)
        self.gulir = ttk.Scrollbar(self, orient='vertical', command=self.canvas.yview)
        self.isi = ttk.Frame(self.canvas)
        self._id = self.canvas.create_window((0, 0), window=self.isi, anchor='nw')
        self.canvas.configure(yscrollcommand=self.gulir.set)
        self.canvas.pack(side='left', fill='both', expand=True)
        self.gulir.pack(side='right', fill='y')
        self.isi.bind('<Configure>', lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>', lambda e: self.canvas.itemconfigure(self._id, width=e.width))
        self.canvas.bind('<Enter>', lambda e: self.canvas.bind_all('<MouseWheel>', self._roda))
        self.canvas.bind('<Leave>', lambda e: self.canvas.unbind_all('<MouseWheel>'))

    def _roda(self, e):
        if self.isi.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, 'units')

    def warna(self, bg):
        self.canvas.configure(bg=bg)


class Tabel(ttk.Frame):
    """Tabel (Treeview) dengan gulir dan salin ke clipboard (Ctrl+C)."""

    def __init__(self, induk, tinggi=8):
        super().__init__(induk)
        self.tv = ttk.Treeview(self, show='headings', height=tinggi, selectmode='extended')
        gv = ttk.Scrollbar(self, orient='vertical', command=self.tv.yview)
        gh = ttk.Scrollbar(self, orient='horizontal', command=self.tv.xview)
        self.tv.configure(yscrollcommand=gv.set, xscrollcommand=gh.set)
        self.tv.grid(row=0, column=0, sticky='nsew')
        gv.grid(row=0, column=1, sticky='ns')
        gh.grid(row=1, column=0, sticky='ew')
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tv.bind('<Control-c>', lambda e: self.salin())
        self.kolom = ()

    def isi(self, kolom, baris, tag=None, lebar=None):
        """baris: daftar baris (nilai sudah berupa teks). tag: daftar nama tag per baris (boleh None)."""
        self.kolom = tuple(kolom)
        self.tv.delete(*self.tv.get_children())
        self.tv.configure(columns=self.kolom)
        for i, k in enumerate(self.kolom):
            if lebar:
                w = lebar[i]
            else:
                terpanjang = max([len(str(k))] + [len(str(b[i])) for b in baris[:200] if i < len(b)])
                w = max(64, min(360, 9 * terpanjang + 26))
            self.tv.heading(k, text=k)
            self.tv.column(k, width=w, minwidth=40, anchor='center', stretch=False)
        for i, b in enumerate(baris):
            nama = tag[i] if tag and tag[i] else ('genap' if i % 2 else 'ganjil')
            self.tv.insert('', 'end', values=[str(v) for v in b], tags=(nama,))

    def warna(self, pal):
        self.tv.tag_configure('genap', background=pal['bg'])
        self.tv.tag_configure('ganjil', background=pal['kartu'])
        self.tv.tag_configure('gagal', background=pal['baris_gagal'])
        self.tv.tag_configure('ok', background=pal['baris_ok'])
        self.tv.tag_configure('awas', background=pal['baris_awas'])
        self.tv.tag_configure('total', background=pal['baris_awas'])

    def terpilih(self):
        return [self.tv.item(i, 'values') for i in self.tv.selection()]

    def salin(self):
        item = self.tv.selection() or self.tv.get_children()
        baris = ['\t'.join(self.kolom)] + ['\t'.join(str(v) for v in self.tv.item(i, 'values')) for i in item]
        self.clipboard_clear()
        self.clipboard_append('\n'.join(baris))
        return len(item)


class KartuAngka(ttk.Frame):
    """Kartu ringkas: judul kecil, angka besar, keterangan."""

    def __init__(self, induk, judul):
        super().__init__(induk, style='Card.TFrame', padding=(14, 10))
        self.lbl_judul = ttk.Label(self, text=judul, font='SunValleyCaptionFont')
        self.lbl_judul.pack(anchor='w')
        self.lbl_nilai = ttk.Label(self, text='-', font='SunValleySubtitleFont')
        self.lbl_nilai.pack(anchor='w', pady=(2, 0))
        self.lbl_ket = ttk.Label(self, text='', font='SunValleyCaptionFont')
        self.lbl_ket.pack(anchor='w')

    def atur(self, nilai, ket='', warna=None):
        self.lbl_nilai.configure(text=nilai, foreground=warna or '')
        self.lbl_ket.configure(text=ket)

    def warna(self, pal):
        self.lbl_judul.configure(foreground=pal['teks2'])
        self.lbl_ket.configure(foreground=pal['teks2'])


class BidangGambar(ttk.Frame):
    """Bidang gambar matplotlib dengan tombol sederhana (geser, zoom, reset, simpan)."""

    def __init__(self, induk, tiga_d=False):
        super().__init__(induk)
        self.tiga_d = tiga_d
        self.penggambar = None
        self.fig = Figure(figsize=(7, 5), dpi=100)
        self.canvas = FigureCanvasTkAgg(self.fig, master=self)
        self.alat = NavigationToolbar2Tk(self.canvas, self, pack_toolbar=False)     # tidak ditampilkan
        bilah = ttk.Frame(self)
        bilah.pack(side='bottom', fill='x', pady=(4, 0))
        if tiga_d:
            ttk.Label(bilah, text='Klik-tahan lalu geser untuk memutar; klik kanan-geser untuk zoom.',
                      font='SunValleyCaptionFont').pack(side='left', padx=4)
        else:
            ttk.Button(bilah, text='Geser', width=7, command=self.alat.pan).pack(side='left', padx=(0, 4))
            ttk.Button(bilah, text='Zoom', width=7, command=self.alat.zoom).pack(side='left', padx=(0, 4))
        ttk.Button(bilah, text='Simpan gambar...', command=self.simpan).pack(side='right')
        ttk.Button(bilah, text='Reset tampilan', command=self.reset).pack(side='right', padx=4)
        self.canvas.get_tk_widget().pack(fill='both', expand=True)

    def gambar(self, fungsi):
        """fungsi(fig) menggambar ulang seluruh isi."""
        self.penggambar = fungsi
        self.segarkan()

    def segarkan(self):
        if self.penggambar is not None:
            self.penggambar(self.fig)
            self.canvas.draw_idle()

    def reset(self):
        for ax in self.fig.axes:
            if hasattr(ax, 'view_init'):
                ax.view_init(elev=22, azim=-37.5)
        if self.alat.mode:                       # matikan mode geser/zoom yang masih aktif
            (self.alat.pan if 'pan' in str(self.alat.mode).lower() else self.alat.zoom)()
        self.segarkan()

    def simpan(self):
        p = filedialog.asksaveasfilename(title='Simpan gambar', defaultextension='.png',
                                         filetypes=[('Gambar PNG', '*.png'), ('PDF', '*.pdf')])
        if p:
            self.fig.savefig(p, dpi=200, facecolor=self.fig.get_facecolor())
