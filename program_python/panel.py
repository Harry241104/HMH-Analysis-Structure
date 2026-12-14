"""Panel analisis struktur 2D dan 3D: input di kiri, tab model / beban / hasil di kanan."""
import math
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import numpy as np

import animasi
import gambar
import laporan
import morison_core as mc
import morison_output as mo
import pasca
import struktur2d as s2
from ui_umum import angka, buka_file, folder_output_awal, folder_program
from widgets import BidangGambar, KartuAngka, PanelGulir, Tabel

OPSI_MODEL = (('no_joint', 'No. joint', True), ('no_elemen', 'No. elemen', True), ('tumpuan', 'Tumpuan', True),
              ('beban', 'Beban', True), ('sumbu_lokal', 'Sumbu lokal', False), ('air', 'Muka air & dasar laut', True))
CATATAN_TEGANGAN = ('Cek sederhana pada serat terluar penampang pipa: σ = |N|/A + M/W,  τ = 2V/A + T·r/J,  '
                    'von Mises = √(σ² + 3τ²), nilai terbesar di sepanjang elemen. Tidak mencakup tekuk, tekanan '
                    'hidrostatik, maupun faktor keamanan peraturan.')


def _g(v):
    return f'{v:g}'


class Panel(ttk.Frame):
    DIM = 3
    FILE = ('joint.xlsx', 'member.xlsx')
    PARAM = ()
    KOMP = ()
    ARAH = ('Y', 'Z')

    def __init__(self, induk, app, awal=None):
        super().__init__(induk)
        self.app = app
        self.joint = self.member = None
        self.model_hasil = self.h = self.teg = self.inp = self.fase = None
        self.usang = False
        self.file_hasil = self.file_pdf = None
        self.beban_merata = {}                # {(elemen, arah): (q1, q2)}
        self.beban_titik = {}                 # {joint: [komponen...]}
        self.skala_auto = 1.0
        self._tunda = None
        self._memuat = False
        self._bangun_kiri()
        self._bangun_kanan()
        self.ganti_tema()
        self._atur_gelombang()
        if not (awal and self.terapkan(awal)):
            self._muat_bawaan()

    @property
    def pal(self):
        return self.app.pal

    @property
    def idx(self):
        return [0, 1, 2, 3, 4, 5] if self.DIM == 3 else pasca.IDX2D

    # ================================================================ panel kiri
    def _bangun_kiri(self):
        self.kiri = PanelGulir(self, lebar=414)
        self.kiri.pack(side='left', fill='y', padx=(10, 2), pady=(10, 8))
        k = self.kiri.isi
        tepi = dict(fill='x', padx=(0, 10), pady=(0, 10))

        fr = ttk.LabelFrame(k, text=f'1   File input ({self.DIM}D)', padding=10)
        fr.pack(**tepi)
        self.var_joint, self.var_member = tk.StringVar(), tk.StringVar()
        for i, (label, var) in enumerate(zip(self.FILE, (self.var_joint, self.var_member))):
            ttk.Label(fr, text=label).grid(row=i, column=0, sticky='w', pady=3)
            ttk.Entry(fr, textvariable=var, width=24).grid(row=i, column=1, padx=6, pady=3, sticky='ew')
            ttk.Button(fr, text='Pilih', width=6,
                       command=lambda v=var, l=label: self.pilih_file(v, l)).grid(row=i, column=2)
        fr.columnconfigure(1, weight=1)
        bar = ttk.Frame(fr)
        bar.grid(row=2, column=0, columnspan=3, sticky='ew', pady=(8, 0))
        ttk.Button(bar, text='Muat data struktur', style='Accent.TButton',
                   command=self.muat_data).pack(side='left', fill='x', expand=True)
        ttk.Button(bar, text='Template...', command=self.buat_template).pack(side='left', padx=(6, 0))
        self.lbl_info = ttk.Label(fr, text='Belum ada data. Pilih file lalu klik "Muat data struktur".',
                                  wraplength=372, justify='left', font='SunValleyCaptionFont')
        self.lbl_info.grid(row=3, column=0, columnspan=3, sticky='w', pady=(8, 0))

        fr = ttk.LabelFrame(k, text='2   Beban gelombang' + (' & arus' if self.DIM == 3 else ''), padding=10)
        fr.pack(**tepi)
        self.var_gel = tk.BooleanVar(value=True)
        r = 0
        if self.DIM == 2:
            ttk.Checkbutton(fr, text='Aktifkan beban gelombang (Morison, tanpa arus)', variable=self.var_gel,
                            style='Switch.TCheckbutton', command=self._atur_gelombang).grid(
                row=0, column=0, columnspan=3, sticky='w', pady=(0, 6))
            r = 1
        self.var_param, self.entri_param = {}, []
        for kunci, label, satuan, awal in self.PARAM:
            ttk.Label(fr, text=label).grid(row=r, column=0, sticky='w', pady=2)
            var = tk.StringVar(value=awal)
            ent = ttk.Entry(fr, textvariable=var, width=11, justify='right')
            ent.grid(row=r, column=1, padx=6, pady=2, sticky='e')
            ttk.Label(fr, text=satuan).grid(row=r, column=2, sticky='w')
            var.trace_add('write', lambda *_: self._input_berubah())
            self.var_param[kunci] = var
            self.entri_param.append(ent)
            r += 1
        fr.columnconfigure(0, weight=1)
        self.btn_saran = ttk.Button(fr, text='Pakai kedalaman yang disarankan', command=self.pakai_saran_d,
                                    state='disabled')
        self.btn_saran.grid(row=r, column=0, columnspan=3, sticky='w', pady=(6, 0))
        self.lbl_d = ttk.Label(fr, text='', wraplength=372, justify='left', font='SunValleyCaptionFont')
        self.lbl_d.grid(row=r + 1, column=0, columnspan=3, sticky='w', pady=(4, 0))

        fr = ttk.LabelFrame(k, text='3   Cek tegangan', padding=10)
        fr.pack(**tepi)
        ttk.Label(fr, text='Tegangan izin').grid(row=0, column=0, sticky='w')
        self.var_izin = tk.StringVar(value='150')
        ttk.Entry(fr, textvariable=self.var_izin, width=11, justify='right').grid(row=0, column=1, padx=6, sticky='e')
        ttk.Label(fr, text='MPa').grid(row=0, column=2, sticky='w')
        fr.columnconfigure(0, weight=1)
        self.lbl_izin = ttk.Label(fr, text='mis. 0,6 × fy  (fy = 250 MPa → 150 MPa)', font='SunValleyCaptionFont')
        self.lbl_izin.grid(row=1, column=0, columnspan=3, sticky='w', pady=(4, 0))

        fr = ttk.LabelFrame(k, text='4   Output', padding=10)
        fr.pack(**tepi)
        ttk.Label(fr, text='Nama file').grid(row=0, column=0, sticky='w', pady=3)
        self.var_nama = tk.StringVar(value='hasil' if self.DIM == 3 else 'hasil_2d')
        ttk.Entry(fr, textvariable=self.var_nama).grid(row=0, column=1, columnspan=2, sticky='ew', padx=(6, 0), pady=3)
        ttk.Label(fr, text='Folder').grid(row=1, column=0, sticky='w', pady=3)
        self.var_folder = tk.StringVar(value=str(folder_output_awal()))
        ttk.Entry(fr, textvariable=self.var_folder, width=24).grid(row=1, column=1, sticky='ew', padx=6, pady=3)
        ttk.Button(fr, text='Pilih', width=6, command=self.pilih_folder).grid(row=1, column=2)
        fr.columnconfigure(1, weight=1)
        self.var_sheet = tk.BooleanVar(value=True)
        self.var_pdf = tk.BooleanVar(value=False)
        ttk.Checkbutton(fr, text='Sheet tambahan: gaya dalam & tegangan', variable=self.var_sheet).grid(
            row=2, column=0, columnspan=3, sticky='w', pady=(6, 0))
        ttk.Checkbutton(fr, text='Buat juga laporan PDF', variable=self.var_pdf).grid(
            row=3, column=0, columnspan=3, sticky='w')

        ttk.Button(k, text='HITUNG    (F5)', style='Besar.Accent.TButton', command=self.hitung).pack(
            fill='x', padx=(0, 10), pady=(2, 6))
        self.lbl_status = ttk.Label(k, text='', wraplength=390, justify='left', font='SunValleyCaptionFont')
        self.lbl_status.pack(anchor='w', padx=(2, 10))

    # ================================================================ panel kanan
    def _bangun_kanan(self):
        self.tab = ttk.Notebook(self)
        self.tab.pack(side='left', fill='both', expand=True, padx=(4, 10), pady=(10, 8))
        tiga = self.DIM == 3

        # ---- model
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Model  ')
        bar = ttk.Frame(t)
        bar.pack(fill='x', pady=(0, 6))
        self.var_opsi = {}
        for kunci, label, awal in OPSI_MODEL:
            v = tk.BooleanVar(value=awal)
            self.var_opsi[kunci] = v
            ttk.Checkbutton(bar, text=label, variable=v, command=self.gambar_model).pack(side='left', padx=(0, 14))
        self.bg_model = BidangGambar(t, tiga)
        self.bg_model.pack(fill='both', expand=True)

        # ---- data
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Data  ')
        pw = ttk.PanedWindow(t, orient='vertical')
        pw.pack(fill='both', expand=True)
        for judul, nama in (('Joint', 'tbl_joint'), ('Elemen dan arah sumbu lokalnya (dalam koordinat global)', 'tbl_elemen')):
            f = ttk.Frame(pw)
            ttk.Label(f, text=judul, font='SunValleyBodyStrongFont').pack(anchor='w', pady=(4, 4))
            tb = Tabel(f, tinggi=9)
            tb.pack(fill='both', expand=True)
            setattr(self, nama, tb)
            pw.add(f, weight=1)

        # ---- beban
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Beban  ')
        fr = ttk.LabelFrame(t, text='Beban merata pada elemen  (trapesium q1 → q2, opsional)', padding=10)
        fr.pack(fill='both', expand=True, pady=(0, 10))
        bar = ttk.Frame(fr)
        bar.pack(fill='x')
        self.var_m_el, self.var_m_arah = tk.StringVar(), tk.StringVar(value=self.ARAH[-1])
        self.var_m_q1, self.var_m_q2 = tk.StringVar(), tk.StringVar()
        ttk.Label(bar, text='Elemen').pack(side='left')
        self.cb_elemen = ttk.Combobox(bar, textvariable=self.var_m_el, width=5, state='readonly')
        self.cb_elemen.pack(side='left', padx=(4, 12))
        self.cb_elemen.bind('<<ComboboxSelected>>', lambda e: self._info_elemen())
        if tiga:
            ttk.Label(bar, text='Arah lokal').pack(side='left')
            ttk.Combobox(bar, textvariable=self.var_m_arah, values=self.ARAH, width=3,
                         state='readonly').pack(side='left', padx=(4, 12))
        for teks, var in (('q1 (kN/m)', self.var_m_q1), ('q2 (kN/m)', self.var_m_q2)):
            ttk.Label(bar, text=teks).pack(side='left')
            ttk.Entry(bar, textvariable=var, width=8, justify='right').pack(side='left', padx=(4, 12))
        ttk.Button(bar, text='Tambah / ganti', style='Accent.TButton', command=self.tambah_merata).pack(side='left')
        ttk.Button(bar, text='Hapus terpilih', command=self.hapus_merata).pack(side='left', padx=6)
        ttk.Button(bar, text='Hapus semua', command=lambda: self._hapus_semua(self.beban_merata)).pack(side='left')
        self.lbl_el = ttk.Label(fr, justify='left', font='SunValleyCaptionFont', wraplength=900,
                                text='Nilai positif = searah sumbu lokal positif. Pilih elemen untuk melihat arah '
                                     'sumbu lokalnya.')
        self.lbl_el.pack(anchor='w', pady=(6, 6))
        self.tbl_merata = Tabel(fr, tinggi=5)
        self.tbl_merata.pack(fill='both', expand=True)

        fr = ttk.LabelFrame(t, text='Beban titik pada joint  (ditambahkan ke beban titik dari file Excel, arah sumbu global)',
                            padding=10)
        fr.pack(fill='both', expand=True)
        bar = ttk.Frame(fr)
        bar.pack(fill='x')
        self.var_t_j = tk.StringVar()
        ttk.Label(bar, text='Joint').pack(side='left')
        self.cb_joint = ttk.Combobox(bar, textvariable=self.var_t_j, width=5, state='readonly')
        self.cb_joint.pack(side='left', padx=(4, 10))
        self.var_t = []
        for nama in self.KOMP:
            v = tk.StringVar()
            self.var_t.append(v)
            ttk.Label(bar, text=nama).pack(side='left')
            ttk.Entry(bar, textvariable=v, width=7, justify='right').pack(side='left', padx=(3, 8))
        ttk.Button(bar, text='Tambah / ganti', style='Accent.TButton', command=self.tambah_titik).pack(side='left')
        ttk.Button(bar, text='Hapus terpilih', command=self.hapus_titik).pack(side='left', padx=6)
        ttk.Label(fr, text='Satuan: gaya kN, momen kN.m. Kolom kosong dianggap 0.',
                  font='SunValleyCaptionFont').pack(anchor='w', pady=(6, 6))
        self.tbl_titik = Tabel(fr, tinggi=4)
        self.tbl_titik.pack(fill='both', expand=True)

        # ---- hasil
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Hasil  ')
        self.tab_hasil = t
        baris = ttk.Frame(t)
        baris.pack(fill='x')
        self.kartu = {}
        for i, (kunci, judul) in enumerate((('d', 'Perpindahan maks'), ('geser', 'Gaya geser dasar'),
                                            ('momen', 'Momen lentur maks'), ('teg', 'Tegangan maks'),
                                            ('L', 'Panjang gelombang'))):
            c = KartuAngka(baris, judul)
            c.grid(row=0, column=i, sticky='nsew', padx=(0 if i == 0 else 8, 0))
            baris.columnconfigure(i, weight=1, uniform='kartu')
            self.kartu[kunci] = c
        bar = ttk.Frame(t)
        bar.pack(fill='x', pady=(10, 6))
        self.tombol_hasil = [
            ttk.Button(bar, text='Buka file Excel', command=lambda: buka_file(self.file_hasil)),
            ttk.Button(bar, text='Buka folder', command=lambda: buka_file(Path(self.file_hasil).parent)),
            ttk.Button(bar, text='Laporan PDF', command=self.buat_laporan),
            ttk.Button(bar, text='Salin tabel', command=self.salin_tabel)]
        for b in self.tombol_hasil:
            b.pack(side='left', padx=(0, 6))
            b.configure(state='disabled')
        self.lbl_usang = ttk.Label(bar, text='', font='SunValleyBodyStrongFont')
        self.lbl_usang.pack(side='right')
        self.tab_tabel = ttk.Notebook(t)
        self.tab_tabel.pack(fill='both', expand=True)
        self.tbl_hasil = {}
        nama_tabel = ['Perpindahan', 'Reaksi tumpuan', 'Gaya ujung lokal', 'Gaya ujung global'] + (['Beban Morison'] if tiga else [])
        for nama in nama_tabel:
            f = ttk.Frame(self.tab_tabel, padding=4)
            self.tab_tabel.add(f, text=f' {nama} ')
            tb = Tabel(f, tinggi=12)
            tb.pack(fill='both', expand=True)
            self.tbl_hasil[nama] = tb

        # ---- deformasi
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Deformasi  ')
        bar = ttk.Frame(t)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Label(bar, text='Skala pembesaran').pack(side='left')
        self.var_skala = tk.DoubleVar(value=1.0)
        ttk.Scale(bar, from_=0.05, to=3.0, variable=self.var_skala, length=260,
                  command=lambda _: self._tunda_gambar(self.gambar_deformasi)).pack(side='left', padx=8)
        ttk.Button(bar, text='Otomatis', command=lambda: (self.var_skala.set(1.0), self.gambar_deformasi())).pack(side='left')
        self.var_def_joint = tk.BooleanVar(value=True)
        ttk.Checkbutton(bar, text='No. joint', variable=self.var_def_joint,
                        command=self.gambar_deformasi).pack(side='left', padx=14)
        self.bg_def = BidangGambar(t, tiga)
        self.bg_def.pack(fill='both', expand=True)

        # ---- gaya dalam
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Gaya dalam  ')
        bar = ttk.Frame(t)
        bar.pack(fill='x', pady=(0, 6))
        self.var_gd = tk.StringVar(value='E' if tiga else 'M')
        if not tiga:
            for kode, teks in (('M', 'Momen'), ('V', 'Geser'), ('N', 'Aksial'), ('E', 'Per elemen')):
                ttk.Radiobutton(bar, text=teks, value=kode, variable=self.var_gd,
                                command=self.gambar_gaya_dalam).pack(side='left', padx=(0, 12))
            self.var_gd_nilai = tk.BooleanVar(value=True)
            ttk.Checkbutton(bar, text='Tampilkan nilai', variable=self.var_gd_nilai,
                            command=self.gambar_gaya_dalam).pack(side='left', padx=(6, 12))
        ttk.Label(bar, text='Elemen').pack(side='left')
        self.var_gd_el = tk.StringVar(value='1')
        self.cb_gd = ttk.Combobox(bar, textvariable=self.var_gd_el, width=5, state='readonly')
        self.cb_gd.pack(side='left', padx=4)
        self.cb_gd.bind('<<ComboboxSelected>>', lambda e: (self.var_gd.set('E'), self.gambar_gaya_dalam()))
        self.bg_gd = BidangGambar(t, False)
        self.bg_gd.pack(fill='both', expand=True)

        # ---- tegangan
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Tegangan  ')
        self.lbl_teg = ttk.Label(t, text='Belum ada hasil.', font='SunValleyBodyStrongFont')
        self.lbl_teg.pack(anchor='w', pady=(0, 6))
        self.tbl_teg = Tabel(t, tinggi=16)
        self.tbl_teg.pack(fill='both', expand=True)
        self.lbl_teg_cat = ttk.Label(t, text=CATATAN_TEGANGAN, wraplength=900, justify='left',
                                     font='SunValleyCaptionFont')
        self.lbl_teg_cat.pack(anchor='w', pady=(6, 0))

        # ---- fase gelombang
        t = ttk.Frame(self.tab, padding=8)
        self.tab.add(t, text='  Fase gelombang  ')
        self.tab_fase = t
        bar = ttk.Frame(t)
        bar.pack(fill='x', pady=(0, 6))
        ttk.Label(bar, text='Langkah waktu Δt').pack(side='left')
        self.var_dt_fase = tk.StringVar(value='0.5')
        ttk.Combobox(bar, textvariable=self.var_dt_fase, values=('0.1', '0.25', '0.5', '1', '2'), width=5,
                     state='readonly').pack(side='left', padx=(6, 2))
        ttk.Label(bar, text='s').pack(side='left', padx=(0, 12))
        ttk.Label(bar, text='Durasi').pack(side='left')
        self.var_dur_fase = tk.StringVar(value='1 periode')
        ttk.Combobox(bar, textvariable=self.var_dur_fase, values=('1 periode', '2 periode'), width=10,
                     state='readonly').pack(side='left', padx=(6, 12))
        ttk.Button(bar, text='Scan gelombang', style='Accent.TButton', command=self.scan_fase).pack(side='left')
        ttk.Button(bar, text='Animasi 3D', style='Accent.TButton', command=self.animasi).pack(side='left', padx=(6, 0))
        ttk.Label(bar, text='Tampilkan').pack(side='left', padx=(16, 0))
        self.var_fase_el = tk.StringVar(value='Semua elemen (total)')
        self.cb_fase_el = ttk.Combobox(bar, textvariable=self.var_fase_el, values=('Semua elemen (total)',),
                                       width=20, state='readonly')
        self.cb_fase_el.pack(side='left', padx=(6, 0))
        self.cb_fase_el.bind('<<ComboboxSelected>>', lambda e: self._tampil_fase())
        self.btn_fase = ttk.Button(bar, text='Pakai t terbesar', command=self.pakai_fase,
                                   state='disabled')
        self.btn_fase.pack(side='left', padx=8)
        ttk.Label(t, text='Struktur dihitung pada setiap waktu t; setiap titik struktur menerima fase θ = '
                          + ('k·x' if self.DIM == 2 else 'k·y') + ' − ω·t sesuai posisinya. Klik sebuah titik pada grafik untuk menghitung struktur pada waktu itu. '
                          'Tombol "Animasi 3D" menampilkan muka air yang merambat melewati struktur dengan warna elemen sesuai besar beban.',
                  font='SunValleyCaptionFont', wraplength=900, justify='left').pack(anchor='w', pady=(0, 4))
        self.bg_fase = BidangGambar(t, False)
        self.bg_fase.pack(fill='both', expand=True)
        self.bg_fase.canvas.mpl_connect('button_press_event', self._klik_fase)

    # ================================================================ tema & status
    def ganti_tema(self):
        pal = self.pal
        self.kiri.warna(ttk.Style().lookup('TFrame', 'background') or pal['bg'])
        for tb in [self.tbl_joint, self.tbl_elemen, self.tbl_merata, self.tbl_titik, self.tbl_teg,
                   *self.tbl_hasil.values()]:
            tb.warna(pal)
        for c in self.kartu.values():
            c.warna(pal)
        for lbl in (self.lbl_info, self.lbl_izin, self.lbl_el, self.lbl_teg_cat):
            lbl.configure(foreground=pal['teks2'])
        self.lbl_d.configure(foreground=pal['tumpuan'])
        self.lbl_usang.configure(foreground=pal['tumpuan'])
        self._segarkan_kartu_tegangan()
        if self.joint is None:
            self._kosongkan_gambar()
        else:
            for bg in (self.bg_model, self.bg_def, self.bg_gd, self.bg_fase):
                bg.segarkan()

    def status(self, teks, jenis='biasa'):
        warna = {'biasa': self.pal['teks2'], 'ok': self.pal['ok'], 'gagal': self.pal['gagal']}[jenis]
        self.lbl_status.configure(text=teks, foreground=warna)
        self.app.status(teks.splitlines()[0] if teks else '')

    def _kosongkan_gambar(self):
        pesan = 'Muat data struktur untuk menampilkan model.' if self.joint is None else \
            'Klik HITUNG untuk menampilkan hasil.'
        for bg in ((self.bg_model,) if self.joint is None else ()) + (self.bg_def, self.bg_gd):
            bg.gambar(lambda fig, p=pesan: gambar.gambar_kosong(fig, self.pal, p))
        self.bg_fase.gambar(lambda fig: gambar.gambar_kosong(
            fig, self.pal, 'Klik "Scan gelombang" untuk menghitung struktur pada setiap waktu t dalam satu periode.'))

    def _tunda_gambar(self, fungsi, ms=120):
        if self._tunda:
            self.after_cancel(self._tunda)
        self._tunda = self.after(ms, fungsi)

    # ================================================================ file & data
    def pilih_file(self, var, label):
        awal = Path(var.get()).parent if var.get() else folder_program()
        p = filedialog.askopenfilename(title=f'Pilih {label}', initialdir=awal,
                                       filetypes=[('File Excel', '*.xlsx'), ('Semua file', '*.*')])
        if p:
            var.set(p)
            if self.var_joint.get() and self.var_member.get():
                self.muat_data()

    def pilih_folder(self):
        p = filedialog.askdirectory(title='Pilih folder output', initialdir=self.var_folder.get())
        if p:
            self.var_folder.set(p)

    def _muat_bawaan(self):
        f = folder_program()
        if (f / self.FILE[0]).is_file() and (f / self.FILE[1]).is_file():
            self.var_joint.set(str(f / self.FILE[0]))
            self.var_member.set(str(f / self.FILE[1]))
            self.after(50, lambda: self.muat_data(diam=True))

    def buat_template(self):
        folder = filedialog.askdirectory(title='Pilih folder untuk menyimpan template input',
                                         initialdir=Path(self.var_joint.get()).parent if self.var_joint.get() else folder_program())
        if not folder:
            return
        try:
            pj, pm = laporan.buat_template(folder, self.DIM)
        except OSError as exc:
            messagebox.showerror('Template', f'Gagal menulis template:\n{exc}')
            return
        if messagebox.askyesno('Template dibuat', f'Template disimpan:\n{pj}\n{pm}\n\nMuat template ini sekarang?'):
            self.var_joint.set(str(pj))
            self.var_member.set(str(pm))
            self.muat_data()

    def muat_data(self, diam=False):
        try:
            self.joint, self.member = self.baca(self.var_joint.get(), self.var_member.get())
            model = self.buat_model(self.joint)
        except mc.InputError as exc:
            self.joint = self.member = None
            if not diam:
                messagebox.showerror('Gagal memuat data', str(exc))
            self.status('Gagal memuat data.', 'gagal')
            return False
        nJ, nM = self.joint.shape[0], self.member.shape[0]
        self.model_hasil = self.h = self.teg = self.fase = None
        self.usang = False
        folder = Path(self.var_joint.get()).parent
        if folder.is_dir() and not self._memuat:
            self.var_folder.set(str(folder))

        z = model.XYZ[:, model.sumbu_vertikal]
        nama = 'y' if self.DIM == 2 else 'z'
        gab = lambda idx: ', '.join(str(i + 1) for i in idx)
        self.saran_d = -float(z.min())
        self.lbl_info.configure(text=(
            f'{nJ} joint, {nM} elemen   |   titik terdalam {nama} = {z.min():.2f} m (Joint {gab(np.flatnonzero(z == z.min()))})\n'
            f'titik tertinggi {nama} = {z.max():.2f} m (Joint {gab(np.flatnonzero(z == z.max()))})'
            + (f'   |   kedalaman yang disarankan d = {self.saran_d:.2f} m' if self.saran_d > 0 else '')))
        if self.saran_d > 0 and not self.var_param['d'].get().strip():
            self.var_param['d'].set(_g(self.saran_d))

        kolom, baris = self.tabel_joint()
        self.tbl_joint.isi(kolom, baris)
        kolom, baris = self.tabel_elemen()
        self.tbl_elemen.isi(kolom, baris)
        nomor_e = [str(i) for i in range(1, nM + 1)]
        self.cb_elemen.configure(values=nomor_e)
        self.cb_gd.configure(values=nomor_e)
        self.var_gd_el.set('1')
        self.cb_joint.configure(values=[str(i) for i in range(1, nJ + 1)])
        self.cb_fase_el.configure(values=['Semua elemen (total)'] + [f'Elemen {e}' for e in range(1, nM + 1)])
        self.var_fase_el.set('Semua elemen (total)')
        self.beban_merata = {k: v for k, v in self.beban_merata.items() if k[0] <= nM}
        self.beban_titik = {k: v for k, v in self.beban_titik.items() if k <= nJ}
        self._isi_tabel_beban()
        self._atur_gelombang()
        self._kosongkan_hasil()
        self.gambar_model()
        self.status(f'Data dimuat: {nJ} joint, {nM} elemen.')
        return True

    # ================================================================ gelombang
    def _gelombang_aktif(self):
        return self.DIM == 3 or self.var_gel.get()

    def _atur_gelombang(self):
        aktif = self._gelombang_aktif()
        for ent in self.entri_param:
            ent.configure(state='normal' if aktif else 'disabled')
        self.btn_saran.configure(state='normal' if aktif and self.joint is not None and getattr(self, 'saran_d', 0) > 0 else 'disabled')
        self._input_berubah()

    def pakai_saran_d(self):
        self.var_param['d'].set(_g(self.saran_d))

    def _d_air(self):
        if not self._gelombang_aktif():
            return None
        try:
            d = angka(self.var_param['d'].get(), 'd')
        except mc.InputError:
            return None
        return d if d > 0 else None

    def _input_berubah(self):
        """Dipanggil saat parameter berubah: perbarui catatan kedalaman dan tandai hasil usang."""
        if self._memuat or not hasattr(self, 'lbl_d'):
            return
        d = self._d_air()
        if self.joint is not None and d:
            j3 = self.joint if self.DIM == 3 else self.joint[:, [0, 1, 1, 2]]
            self.lbl_d.configure(text='\n'.join(mc.catatan_kedalaman(d, j3, sumbu='z' if self.DIM == 3 else 'y')))
        else:
            self.lbl_d.configure(text='')
        self._tandai_usang()
        if self.joint is not None and hasattr(self, 'bg_model'):
            self._tunda_gambar(self.gambar_model, 350)

    def _tandai_usang(self):
        if self.model_hasil is not None and not self.usang:
            self.usang = True
            self.lbl_usang.configure(text='Input berubah - klik HITUNG untuk memperbarui hasil')

    # ================================================================ beban
    def _info_elemen(self):
        if self.joint is None or not self.var_m_el.get():
            return
        el = self.buat_model(self.joint).elemen[int(self.var_m_el.get()) - 1]
        v = lambda r: '[' + ' '.join(f'{x:.2f}' for x in (r[:2] if self.DIM == 2 else r)) + ']'
        teks = f'Elemen {el.no} (Joint {el.j1} → {el.j2}, L = {el.L:.2f} m):   +y lokal = {v(el.R[1] + 0.0)}'
        if self.DIM == 3:
            teks += f'    +z lokal = {v(el.R[2] + 0.0)}'
        self.lbl_el.configure(text=teks + '      (komponen dalam sumbu global; nilai beban positif = searah arah ini)')

    def tambah_merata(self):
        try:
            if not self.var_m_el.get():
                raise mc.InputError('Pilih nomor elemen dulu.')
            q1, q2 = angka(self.var_m_q1.get(), 'q1'), angka(self.var_m_q2.get() or self.var_m_q1.get(), 'q2')
        except mc.InputError as exc:
            messagebox.showwarning('Beban merata', str(exc))
            return
        arah = self.var_m_arah.get() if self.DIM == 3 else 'Y'
        self.beban_merata[(int(self.var_m_el.get()), arah)] = (q1, q2)
        self._beban_berubah()

    def hapus_merata(self):
        for b in self.tbl_merata.terpilih():
            self.beban_merata.pop((int(b[0]), b[1] if self.DIM == 3 else 'Y'), None)
        self._beban_berubah()

    def tambah_titik(self):
        try:
            if not self.var_t_j.get():
                raise mc.InputError('Pilih nomor joint dulu.')
            nilai = [angka(v.get(), n) if v.get().strip() else 0.0 for v, n in zip(self.var_t, self.KOMP)]
        except mc.InputError as exc:
            messagebox.showwarning('Beban titik', str(exc))
            return
        self.beban_titik[int(self.var_t_j.get())] = nilai
        self._beban_berubah()

    def hapus_titik(self):
        for b in self.tbl_titik.terpilih():
            self.beban_titik.pop(int(b[0]), None)
        self._beban_berubah()

    def _hapus_semua(self, kamus):
        kamus.clear()
        self._beban_berubah()

    def _beban_berubah(self):
        self._isi_tabel_beban()
        self._tandai_usang()
        self.gambar_model()

    def _isi_tabel_beban(self):
        if self.DIM == 3:
            self.tbl_merata.isi(('Elemen', 'Arah lokal', 'q1 (kN/m)', 'q2 (kN/m)'),
                                [(e, a, _g(q1), _g(q2)) for (e, a), (q1, q2) in sorted(self.beban_merata.items())],
                                lebar=(90, 110, 120, 120))
        else:
            self.tbl_merata.isi(('Elemen', 'q1 (kN/m)', 'q2 (kN/m)'),
                                [(e, _g(q1), _g(q2)) for (e, _), (q1, q2) in sorted(self.beban_merata.items())],
                                lebar=(90, 120, 120))
        self.tbl_titik.isi(('Joint',) + tuple(self.KOMP),
                           [(j, *map(_g, v)) for j, v in sorted(self.beban_titik.items())],
                           lebar=(80,) + (95,) * len(self.KOMP))

    def _q_gambar(self):
        """Beban merata pengguna sebagai {elemen: [qy1 qy2 qz1 qz2]}."""
        q = {}
        for (e, arah), (q1, q2) in self.beban_merata.items():
            nilai = q.setdefault(e, [0.0, 0.0, 0.0, 0.0])
            i = 0 if arah == 'Y' else 2
            nilai[i:i + 2] = [q1, q2]
        return q

    def _joint_efektif(self):
        """Data joint dengan beban titik dari aplikasi ditambahkan ke beban titik dari file."""
        j = self.joint.copy()
        awal = 10 if self.DIM == 3 else 6
        for nomor, nilai in self.beban_titik.items():
            j[nomor - 1, awal:awal + len(nilai)] += nilai
        return j

    # ================================================================ gambar
    def _opsi(self):
        return {k: v.get() for k, v in self.var_opsi.items()}

    def gambar_model(self):
        if self.joint is None:
            return
        if self.model_hasil is not None and not self.usang:
            model = self.model_hasil
        else:
            model = self.buat_model(self._joint_efektif())
        self.bg_model.gambar(lambda fig: gambar.gambar_model(fig, model, self.pal, self._opsi(),
                                                             self._q_gambar(), self._d_air()))

    def gambar_deformasi(self):
        if self.model_hasil is None:
            return
        skala = self.skala_auto * self.var_skala.get()
        self.bg_def.gambar(lambda fig: gambar.gambar_deformasi(
            fig, self.model_hasil, self.pal, skala, self._d_air(),
            dict(no_joint=self.var_def_joint.get(), air=self.var_opsi['air'].get())))

    def gambar_gaya_dalam(self):
        if self.model_hasil is None:
            return
        jenis = self.var_gd.get()
        if jenis == 'E':
            no = int(self.var_gd_el.get() or 1)
            self.bg_gd.gambar(lambda fig: gambar.gambar_diagram_elemen(fig, self.model_hasil, self.pal, no))
        else:
            self.bg_gd.gambar(lambda fig: gambar.gambar_diagram(fig, self.model_hasil, self.pal, jenis,
                                                                self.var_gd_nilai.get()))

    # ================================================================ hitung
    def _baca_input(self):
        if self.joint is None:
            raise mc.InputError('Muat data struktur dulu (langkah 1).')
        p = None
        t = 0.0
        if self._gelombang_aktif():
            p = {}
            for kunci, label, _, _ in self.PARAM:
                teks = self.var_param[kunci].get()
                if kunci == 't' and not teks.strip():
                    teks = '0'
                p[kunci] = angka(teks, label)
            t = p.pop('t')
            if p['T'] <= 0:
                raise mc.InputError('Periode gelombang T harus lebih dari 0.')
            if p['d'] <= 0:
                raise mc.InputError('Kedalaman perairan d harus lebih dari 0.')
            if p['H'] < 0 or p['Cm'] < 0 or p['Cd'] < 0:
                raise mc.InputError('H, Cm, dan Cd tidak boleh negatif.')
        izin = angka(self.var_izin.get(), 'Tegangan izin')
        if izin <= 0:
            raise mc.InputError('Tegangan izin harus lebih dari 0.')
        nama = self.var_nama.get().strip()
        if not nama or re.search(r'[\\/:*?"<>|]', nama):
            raise mc.InputError('Nama file output kosong atau berisi karakter yang tidak boleh (\\ / : * ? " < > |).')
        folder = Path(self.var_folder.get())
        if not folder.is_dir():
            raise mc.InputError(f'Folder output tidak ditemukan:\n{folder}')
        return dict(p=p, t=t, izin=izin, nama=nama, folder=folder, sheet=self.var_sheet.get(), pdf=self.var_pdf.get())

    def hitung(self):
        try:
            inp = self._baca_input()
        except mc.InputError as exc:
            messagebox.showwarning('Input belum lengkap', str(exc))
            return False
        root = self.winfo_toplevel()
        self.status('Menghitung...')
        root.configure(cursor='watch')
        self.update()
        file_excel = inp['folder'] / f"{inp['nama']}.xlsx"
        file_png = inp['folder'] / f"gambar_struktur_{inp['nama']}.png"
        file_pdf = inp['folder'] / f"laporan_{inp['nama']}.pdf" if inp['pdf'] else None
        try:
            joint = self._joint_efektif()
            h = self.inti(joint, inp)
            model = self.isi(self.buat_model(joint), h)
            teg = pasca.cek_tegangan(model, inp['izin'])
            self.tulis_excel(file_excel, h)
            if inp['sheet']:
                laporan.tambah_sheet(file_excel, model, teg, inp['izin'])
            gambar.simpan_model_png(file_png, model, inp['p']['d'] if inp['p'] else None)
            self.h, self.model_hasil, self.teg, self.inp, self.usang = h, model, teg, inp, False
            if file_pdf:
                laporan.buat_pdf(file_pdf, model, self.info_laporan())
        except mc.InputError as exc:
            messagebox.showerror('Analisis gagal', str(exc))
            self.status('Analisis gagal.', 'gagal')
            return False
        except PermissionError as exc:
            messagebox.showerror('Gagal menyimpan',
                                 f'File hasil sedang dibuka di program lain (mis. Excel atau pembaca PDF):\n'
                                 f'{getattr(exc, "filename", "") or file_excel}\n\nTutup file tersebut lalu klik HITUNG lagi.')
            self.status('Gagal menyimpan hasil.', 'gagal')
            return False
        finally:
            root.configure(cursor='')
        self.file_hasil, self.file_pdf = str(file_excel), (str(file_pdf) if file_pdf else None)
        self._tampil_hasil()
        self.status(f'Selesai. Hasil disimpan sebagai {file_excel.name} di:\n'
                    + '\n'.join(str(f) for f in (file_excel, file_png, file_pdf) if f), 'ok')
        self.tab.select(self.tab_hasil)
        return True

    def _kosongkan_hasil(self):
        for c in self.kartu.values():
            c.atur('-')
        for tb in self.tbl_hasil.values():
            tb.isi(('Belum ada hasil',), [])
        self.tbl_teg.isi(('Belum ada hasil',), [])
        self.lbl_teg.configure(text='Belum ada hasil.')
        self.lbl_usang.configure(text='')
        for b in self.tombol_hasil:
            b.configure(state='disabled')
        self.btn_fase.configure(state='disabled')
        self._kosongkan_gambar()

    def _segarkan_kartu_tegangan(self):
        if self.teg:
            b = max(self.teg, key=lambda r: r['vm'])
            self.kartu['teg'].atur(f"{b['vm']:.2f} MPa", f"rasio {b['rasio']:.3f}  (Elemen {b['no']})",
                                   self.pal['gagal'] if b['rasio'] > 1 else self.pal['ok'])

    def _tampil_hasil(self):
        M, h = self.model_hasil, self.h
        r = pasca.ringkasan(M)
        self.kartu['d'].atur(f"{1000 * r['d_maks']:.3f} mm", f"translasi joint terbesar (Joint {r['j_d']})")
        self.kartu['geser'].atur(f"{r['geser_dasar']:.2f} kN", 'jumlah gaya arah gelombang (−ΣR)')
        self.kartu['momen'].atur(f"{r['M_elemen']:.2f} kN.m", f"Elemen {r['e_M']}")
        k = getattr(h, 'k', None)
        self.kartu['L'].atur(f'{2 * math.pi / k:.2f} m' if k else '-',
                             f"T = {_g(self.inp['p']['T'])} s,  t = {_g(self.inp['t'])} s" if k else 'gelombang tidak aktif')
        self._segarkan_kartu_tegangan()

        for nama, (kolom, baris, tag) in self.tabel_hasil(M, h).items():
            self.tbl_hasil[nama].isi(kolom, baris, tag)
        izin = self.inp['izin']
        kolom = ('Elemen', 'N (kN)', 'M maks (kN.m)', 'V maks (kN)', 'σ aksial (MPa)', 'σ lentur (MPa)',
                 'σ gabungan (MPa)', 'τ maks (MPa)', 'von Mises (MPa)', 'Rasio', 'Status')
        baris, tag = [], []
        for b in self.teg:
            lolos = b['rasio'] <= 1
            baris.append((b['no'], f"{b['N']:.2f}", f"{b['M']:.2f}", f"{b['V']:.2f}", f"{b['s_aksial']:.2f}",
                          f"{b['s_lentur']:.2f}", f"{b['s_gab']:.2f}", f"{b['tau']:.2f}", f"{b['vm']:.2f}",
                          f"{b['rasio']:.3f}", 'OK' if lolos else 'MELEBIHI'))
            tag.append('gagal' if not lolos else ('awas' if b['rasio'] > 0.8 else 'ok'))
        self.tbl_teg.isi(kolom, baris, tag)
        gagal = sum(1 for b in self.teg if b['rasio'] > 1)
        self.lbl_teg.configure(text=f'Tegangan izin = {_g(izin)} MPa   |   ' + (
            f'{gagal} dari {len(self.teg)} elemen MELEBIHI tegangan izin' if gagal else
            f'semua {len(self.teg)} elemen di bawah tegangan izin'),
            foreground=self.pal['gagal'] if gagal else self.pal['ok'])

        self.lbl_usang.configure(text='')
        for b in self.tombol_hasil:
            b.configure(state='normal')
        self.skala_auto = gambar.skala_otomatis(M)
        self.var_skala.set(1.0)
        self.gambar_model()
        self.gambar_deformasi()
        self.gambar_gaya_dalam()

    def salin_tabel(self):
        nama = self.tab_tabel.tab(self.tab_tabel.select(), 'text').strip()
        n = self.tbl_hasil[nama].salin()
        self.status(f'Tabel "{nama}" ({n} baris) disalin ke clipboard. Tempel di Excel dengan Ctrl+V.')

    def info_laporan(self):
        """Data untuk laporan PDF."""
        inp = self.inp
        beban = [f'Elemen {e} arah {a} lokal: q1 = {_g(q1)}, q2 = {_g(q2)} kN/m'
                 for (e, a), (q1, q2) in sorted(self.beban_merata.items())]
        beban += [f'Joint {j}: ' + ', '.join(f'{n} = {_g(v)}' for n, v in zip(self.KOMP, nilai) if v)
                  for j, nilai in sorted(self.beban_titik.items())]
        return dict(judul=self.JUDUL, dim=self.DIM, p=inp['p'], t=inp['t'], izin=inp['izin'], teg=self.teg,
                    beban=beban, file_joint=self.var_joint.get(), file_member=self.var_member.get(),
                    tabel=self.tabel_hasil(self.model_hasil, self.h), k=getattr(self.h, 'k', None))

    def buat_laporan(self):
        if self.model_hasil is None:
            return
        p = Path(self.file_hasil).parent / f"laporan_{self.inp['nama']}.pdf"
        try:
            self.winfo_toplevel().configure(cursor='watch')
            self.update()
            laporan.buat_pdf(p, self.model_hasil, self.info_laporan())
        except PermissionError:
            messagebox.showerror('Laporan PDF', f'{p.name} sedang dibuka di program lain. Tutup dulu lalu coba lagi.')
            return
        finally:
            self.winfo_toplevel().configure(cursor='')
        self.file_pdf = str(p)
        self.status(f'Laporan PDF disimpan di:\n{p}', 'ok')
        buka_file(p)

    # ================================================================ fase gelombang
    def scan_fase(self):
        try:
            inp = self._baca_input()
        except mc.InputError as exc:
            messagebox.showwarning('Input belum lengkap', str(exc))
            return
        if not inp['p']:
            messagebox.showinfo('Fase gelombang', 'Beban gelombang tidak aktif, jadi tidak ada fase yang bisa dipindai.')
            return
        T = inp['p']['T']
        dt = float(self.var_dt_fase.get())
        durasi = T * (2 if self.var_dur_fase.get().startswith('2') else 1)
        t = np.arange(0.0, durasi + 1e-9 * durasi, dt)
        if len(t) > 600:
            messagebox.showinfo('Fase gelombang', f'Δt = {dt:g} s menghasilkan {len(t)} langkah (terlalu banyak). '
                                                  'Pilih Δt yang lebih besar.')
            return
        n = len(t)
        joint = self._joint_efektif()
        F_el = np.zeros((n, len(self.member)))
        root = self.winfo_toplevel()
        root.configure(cursor='watch')
        try:
            for i in range(n):
                F_el[i] = self.gaya_gelombang_elemen(self.inti(joint, dict(inp, t=float(t[i]))))
                if i % 4 == 0:
                    self.status(f'Menjalankan gelombang... t = {t[i]:g} s ({i + 1}/{n})')
                    self.update_idletasks()
        except mc.InputError as exc:
            messagebox.showerror('Analisis gagal', str(exc))
            return
        finally:
            root.configure(cursor='')
        self.fase = dict(t=t, sudut=360.0 * t / T, F_el=F_el, T=T, H=inp['p']['H'], i_pilih=None, dim=self.DIM)
        pilihan = ['Semua elemen (total)'] + [f'Elemen {e}' for e in range(1, len(self.member) + 1)]
        if self.var_fase_el.get() not in pilihan:
            self.var_fase_el.set(pilihan[0])
        self.cb_fase_el.configure(values=pilihan)
        self._tampil_fase()
        self.btn_fase.configure(state='normal')
        i, F = self.fase['i_maks'], self.fase['geser']
        self.status(f"{self.fase['nama']}: gaya gelombang terbesar {F[i]:.2f} kN pada t = {t[i]:g} s.", 'ok')

    def animasi(self):
        """Buka jendela animasi 3D: muka air merambat melewati struktur, elemen diwarnai sesuai beban."""
        try:
            inp = self._baca_input()
        except mc.InputError as exc:
            messagebox.showwarning('Input belum lengkap', str(exc))
            return
        if not inp['p']:
            messagebox.showinfo('Animasi 3D', 'Beban gelombang tidak aktif, jadi tidak ada gelombang yang bisa dianimasikan.')
            return
        T = inp['p']['T']
        durasi = T * (2 if self.var_dur_fase.get().startswith('2') else 1)
        teks = self.var_fase_el.get()
        pilih = int(teks.split()[1]) if teks.startswith('Elemen') else None
        root = self.winfo_toplevel()
        root.configure(cursor='watch')
        self.status('Menyiapkan animasi 3D...')
        self.update_idletasks()
        try:
            model = self.buat_model(self._joint_efektif())
            data = animasi.hitung_data(model, inp['p'], durasi)
        except mc.InputError as exc:
            messagebox.showerror('Animasi 3D', str(exc))
            return
        finally:
            root.configure(cursor='')
        lama = getattr(self, '_jendela_animasi', None)
        if lama is not None and lama.winfo_exists():
            lama.tutup()
        self._jendela_animasi = animasi.JendelaAnimasi(root, data, self.pal, pilih, inp['folder'], inp['nama'])
        self.status(f'Animasi 3D: {len(data["t"])} frame, panjang gelombang L = {data["L"]:.1f} m.', 'ok')

    def _tampil_fase(self):
        """Pilih seri (total atau satu elemen) dari hasil scan lalu gambar."""
        if not self.fase:
            return
        teks = self.var_fase_el.get()
        F_el = self.fase['F_el']
        if teks.startswith('Elemen'):
            e = int(teks.split()[1])
            F, nama = F_el[:, e - 1], f'Elemen {e}'
        else:
            F, nama = F_el.sum(axis=1), 'Semua elemen (total)'
        self.fase.update(geser=F, nama=nama, i_maks=int(np.argmax(np.abs(F))))
        self.bg_fase.gambar(lambda fig: gambar.gambar_fase(fig, self.pal, self.fase))

    def _hitung_pada(self, i):
        """Isi parameter t dengan waktu ke-i hasil scan lalu hitung struktur; tetap di tab Fase gelombang."""
        self.var_param['t'].set(f"{self.fase['t'][i]:.4g}")
        if self.hitung():
            self.fase['i_pilih'] = i
            self._tampil_fase()
            self.tab.select(self.tab_fase)
            self.status(f"Struktur dihitung pada t = {self.fase['t'][i]:g} s. Hasilnya ada di tab Hasil, "
                        'Deformasi, Gaya dalam, dan Tegangan.', 'ok')

    def pakai_fase(self):
        if self.fase:
            self._hitung_pada(self.fase['i_maks'])

    def _klik_fase(self, ev):
        if not self.fase or ev.inaxes is None or ev.xdata is None or self.bg_fase.alat.mode or ev.button != 1:
            return
        i = int(np.argmin(np.abs(self.fase['t'] - ev.xdata)))
        self._hitung_pada(i)

    # ================================================================ tabel (umum 2D/3D)
    def tabel_hasil(self, M, h):
        """{nama tabel: (kolom, baris, tag)} untuk tab Hasil dan laporan."""
        nt = self.DIM                                           # jumlah komponen translasi
        ix = self.idx
        koor = ['x (m)', 'y (m)', 'z (m)'][:nt]
        if self.DIM == 3:
            k_d = ['dx (mm)', 'dy (mm)', 'dz (mm)', 'rx (rad)', 'ry (rad)', 'rz (rad)']
            k_r = ['Fx (kN)', 'Fy (kN)', 'Fz (kN)', 'Mx (kN.m)', 'My (kN.m)', 'Mz (kN.m)']
            k_l = ['Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz']
            k_g = k_l
        else:
            k_d = ['dx (mm)', 'dy (mm)', 'rotasi (rad)']
            k_r = ['RX (kN)', 'RY (kN)', 'M (kN.m)']
            k_l = ['N', 'V', 'M']
            k_g = ['FX', 'FY', 'M']
        hasil = {}
        baris = [[j + 1, *(f'{v:.2f}' for v in M.XYZ[j, :nt]), M.status[j],
                  *(f'{1000 * v:.4f}' for v in M.perpindahan[j, ix[:nt]]),
                  *(f'{v:.4e}' for v in M.perpindahan[j, ix[nt:]])] for j in range(len(M.XYZ))]
        hasil['Perpindahan'] = (['Joint', *koor, 'Tumpuan', *k_d], baris, None)
        baris = [[j + 1, M.status[j], *(f'{v:.3f}' for v in M.reaksi[j, ix])]
                 for j in range(len(M.XYZ)) if not all(M.kekangan(j))]
        tag = [None] * len(baris) + ['total']
        baris.append(['TOTAL', '', *(f'{v:.3f}' for v in M.reaksi[:, ix].sum(axis=0))])
        hasil['Reaksi tumpuan'] = (['Joint', 'Tumpuan', *k_r], baris, tag)
        ix12 = ix + [i + 6 for i in ix]
        kol = lambda nama: ['Elemen', 'Joint 1', 'Joint 2', *(f'{n}1' for n in nama), *(f'{n}2' for n in nama)]
        hasil['Gaya ujung lokal'] = (kol(k_l), [[el.no, el.j1, el.j2, *(f'{v:.3f}' for v in el.f[ix12])]
                                                for el in M.elemen], None)
        hasil['Gaya ujung global'] = (kol(k_g), [[el.no, el.j1, el.j2, *(f'{v:.3f}' for v in g)]
                                                 for el, g in zip(M.elemen, h.gaya_global)], None)
        if self.DIM == 3:
            tm = h.tabel_morison
            hasil['Beban Morison'] = (
                ['Elemen', 'Ujung', 'z (m)', 'u (m/s)', 'ay (m/s²)', 'u arus (m/s)', 'qX (kN/m)', 'qY (kN/m)',
                 'qZ (kN/m)', 'q normal (kN/m)'],
                [[int(b[0]), int(b[1]), f'{b[2]:.2f}', *(f'{v:.3f}' for v in b[3:])] for b in tm], None)
        return hasil

    # ================================================================ simpan / pulihkan keadaan
    def keadaan(self):
        return dict(joint=self.var_joint.get(), member=self.var_member.get(),
                    param={k: v.get() for k, v in self.var_param.items()}, gelombang=bool(self.var_gel.get()),
                    izin=self.var_izin.get(), nama=self.var_nama.get(), folder=self.var_folder.get(),
                    sheet=bool(self.var_sheet.get()), pdf=bool(self.var_pdf.get()),
                    opsi={k: bool(v.get()) for k, v in self.var_opsi.items()},
                    beban_merata=[[e, a, q1, q2] for (e, a), (q1, q2) in sorted(self.beban_merata.items())],
                    beban_titik=[[j, *v] for j, v in sorted(self.beban_titik.items())])

    def terapkan(self, k):
        """Pulihkan keadaan tersimpan. Mengembalikan False bila file inputnya sudah tidak ada."""
        if not (k.get('joint') and Path(k['joint']).is_file() and k.get('member') and Path(k['member']).is_file()):
            return False
        self._memuat = True
        try:
            self.var_joint.set(k['joint'])
            self.var_member.set(k['member'])
            for kunci, nilai in k.get('param', {}).items():
                if kunci in self.var_param:
                    self.var_param[kunci].set(nilai)
            self.var_gel.set(k.get('gelombang', True))
            self.var_izin.set(k.get('izin', '150'))
            self.var_nama.set(k.get('nama', self.var_nama.get()))
            if k.get('folder') and Path(k['folder']).is_dir():
                self.var_folder.set(k['folder'])
            self.var_sheet.set(k.get('sheet', True))
            self.var_pdf.set(k.get('pdf', False))
            for kunci, nilai in k.get('opsi', {}).items():
                if kunci in self.var_opsi:
                    self.var_opsi[kunci].set(nilai)
            self.beban_merata = {(int(e), a): (float(q1), float(q2)) for e, a, q1, q2 in k.get('beban_merata', [])}
            self.beban_titik = {int(b[0]): [float(v) for v in b[1:]] for b in k.get('beban_titik', [])}
            ok = self.muat_data(diam=True)
        finally:
            self._memuat = False
        self._atur_gelombang()
        return ok


# ==================================================================== 3D
class Panel3D(Panel):
    DIM = 3
    JUDUL = 'Struktur 3D - Rangka ruang (X-Y-Z)'
    FILE = ('joint.xlsx', 'member.xlsx')
    PARAM = (('T', 'Periode gelombang T', 's', ''), ('H', 'Tinggi gelombang H', 'm', ''),
             ('d', 'Kedalaman perairan d', 'm', ''), ('Cm', 'Koefisien massa Cm', '-', '2'),
             ('Cd', 'Koefisien drag Cd', '-', '1'), ('U0', 'Kecepatan arus permukaan U0', 'm/s', '0'),
             ('n', 'Konstanta power law n', '-', '7'), ('t', 'Waktu / fase gelombang t', 's', '0'))
    KOMP = ('Fx', 'Fy', 'Fz', 'Mx', 'My', 'Mz')
    ARAH = ('Y', 'Z')

    def baca(self, pj, pm):
        return mc.baca_struktur(pj, pm)

    def buat_model(self, joint):
        return pasca.model_3d(joint, self.member)

    def inti(self, joint, inp):
        p = inp['p']
        return mc.analisis(joint, self.member, p['T'], p['H'], p['d'], p['Cm'], p['Cd'], p['U0'], p['n'],
                           self._q_gambar(), inp['t'])

    def isi(self, model, h):
        return pasca.isi_hasil_3d(model, h)

    def tulis_excel(self, path, h):
        mo.tulis_excel(path, h)

    def gaya_gelombang_elemen(self, h):
        """Gaya gelombang + arus arah Y (kN) pada setiap elemen: L (q1 + q2) / 2 dari beban Morison global."""
        tm, XYZ = h.tabel_morison, self.joint[:, 1:4]
        F = np.zeros(len(self.member))
        for e, m in enumerate(self.member):
            L = float(np.linalg.norm(XYZ[int(m[2]) - 1] - XYZ[int(m[1]) - 1]))
            F[e] = L * (tm[2 * e, 7] + tm[2 * e + 1, 7]) / 2
        return F

    def tabel_joint(self):
        baris = []
        for j, r in enumerate(self.joint, start=1):
            beban = ', '.join(f'{n}={v:g}' for n, v in zip(self.KOMP, r[10:16]) if v != 0)
            baris.append((j, f'{r[1]:.2f}', f'{r[2]:.2f}', f'{r[3]:.2f}', mc.status_tumpuan(r[4:10] != 0), beban or '-'))
        return ('No', 'x (m)', 'y (m)', 'z (m)', 'Tumpuan', 'Beban titik dari file'), baris

    def tabel_elemen(self):
        baris = [(e, j1, j2, f'{L:.2f}', f'{D:.3f}', ori, y, z)
                 for e, j1, j2, L, D, ori, y, z in mc.data_elemen(self.joint, self.member)]
        return ('No', 'Joint 1', 'Joint 2', 'L (m)', 'D (m)', 'Orientasi', 'y lokal [X Y Z]', 'z lokal [X Y Z]'), baris


# ==================================================================== 2D
class Panel2D(Panel):
    DIM = 2
    JUDUL = 'Struktur 2D - Rangka bidang (X-Y)'
    FILE = ('joint_2d.xlsx', 'member_2d.xlsx')
    PARAM = (('T', 'Periode gelombang T', 's', ''), ('H', 'Tinggi gelombang H', 'm', ''),
             ('d', 'Kedalaman perairan d', 'm', ''), ('Cm', 'Koefisien massa Cm', '-', '2'),
             ('Cd', 'Koefisien drag Cd', '-', '1'), ('t', 'Waktu / fase gelombang t', 's', '0'))
    KOMP = ('Fx', 'Fy', 'M')
    ARAH = ('Y',)

    def baca(self, pj, pm):
        return s2.baca_struktur_2d(pj, pm)

    def buat_model(self, joint):
        return pasca.model_2d(joint, self.member)

    def inti(self, joint, inp):
        beban = {e: (q[0], q[1]) for e, q in self._q_gambar().items()}
        return s2.analisis_2d(joint, self.member, beban, inp['p'], inp['t'])

    def isi(self, model, h):
        return pasca.isi_hasil_2d(model, h)

    def tulis_excel(self, path, h):
        mo.tulis_excel_2d(path, h)

    def gaya_gelombang_elemen(self, h):
        """Gaya gelombang arah X (kN) pada setiap elemen: beban Morison tegak lurus elemen, diproyeksikan ke X."""
        F = np.zeros(len(self.member))
        for e, m in enumerate(self.member):
            L, c, sn = s2.arah_elemen(self.joint[int(m[1]) - 1, 1:3], self.joint[int(m[2]) - 1, 1:3])
            F[e] = L * (-sn) * (h.q_morison[e, 0] + h.q_morison[e, 1]) / 2
        return F

    def tabel_joint(self):
        baris = []
        for j, r in enumerate(self.joint, start=1):
            beban = ', '.join(f'{n}={v:g}' for n, v in zip(self.KOMP, r[6:9]) if v != 0)
            baris.append((j, f'{r[1]:.2f}', f'{r[2]:.2f}', s2.status_tumpuan_2d(r[3:6] != 0), beban or '-'))
        return ('No', 'x (m)', 'y (m)', 'Tumpuan', 'Beban titik dari file'), baris

    def tabel_elemen(self):
        baris = [(e, j1, j2, f'{L:.2f}', f'{D:.3f}', ori, f'{sudut:.1f}', y)
                 for e, j1, j2, L, D, ori, sudut, y in s2.data_elemen_2d(self.joint, self.member)]
        return ('No', 'Joint 1', 'Joint 2', 'L (m)', 'D (m)', 'Orientasi', 'Sudut (°)', '+y lokal [X Y]'), baris
