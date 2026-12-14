"""Tema tampilan (terang / gelap): palet warna untuk antarmuka dan gambar."""
import sys

PALET = {
    'light': dict(
        bg='#FAFAFA', kartu='#FFFFFF', teks='#1B1B1B', teks2='#5F6368', garis='#D0D4DA', grid='#E6E8EC',
        aksen='#005FB8', aksen_teks='#FFFFFF', header='#0B3A6E', header_teks='#FFFFFF',
        elemen='#1F4E79', joint='#1B1B1B', tumpuan='#B45309', beban='#D9480F', merata='#E8590C',
        air='#339AF0', dasar='#8D6E4A', deformasi='#C2255C', positif='#2B8A3E', negatif='#C92A2A',
        lokal_x='#C92A2A', lokal_y='#2B8A3E', lokal_z='#1C7ED6', ok='#2B8A3E', gagal='#C92A2A',
        baris_gagal='#FFE3E3', baris_ok='#EBFBEE', baris_awas='#FFF3BF'),
    'dark': dict(
        bg='#1C1C1C', kartu='#262626', teks='#F3F3F3', teks2='#A9AEB5', garis='#4A4F57', grid='#3A3F46',
        aksen='#57C8FF', aksen_teks='#000000', header='#10243D', header_teks='#FFFFFF',
        elemen='#7CC4FF', joint='#F3F3F3', tumpuan='#FFA94D', beban='#FF922B', merata='#FFB068',
        air='#4DABF7', dasar='#C8A27A', deformasi='#FF8FB1', positif='#69DB7C', negatif='#FF8787',
        lokal_x='#FF8787', lokal_y='#69DB7C', lokal_z='#74C0FC', ok='#69DB7C', gagal='#FF8787',
        baris_gagal='#5C2B2B', baris_ok='#233D2A', baris_awas='#4D4420'),
}

WINDOWS = sys.platform.startswith('win')
MAC = sys.platform == 'darwin'
FONT = 'Segoe UI' if WINDOWS else ('Helvetica Neue' if MAC else 'DejaVu Sans')
FONT_MONO = 'Consolas' if WINDOWS else ('Menlo' if MAC else 'DejaVu Sans Mono')


def palet(nama):
    return PALET['dark' if nama == 'dark' else 'light']


def judul_gelap(window, gelap):
    """Bilah judul jendela mengikuti tema (Windows 10/11)."""
    if not WINDOWS:
        return
    try:
        import ctypes
        hwnd = ctypes.windll.user32.GetParent(window.winfo_id())
        nilai = ctypes.c_int(1 if gelap else 0)
        for atribut in (20, 19):
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, atribut, ctypes.byref(nilai), 4) == 0:
                break
    except Exception:
        pass
