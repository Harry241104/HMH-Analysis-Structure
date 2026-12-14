"""Membuat ikon aplikasi (ikon.ico untuk exe, ikon.png & ikon_28.png untuk jendela/header)."""
from pathlib import Path

from PIL import Image, ImageDraw

folder = Path(__file__).resolve().parent
N = 512
img = Image.new('RGBA', (N, N), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((16, 16, N - 16, N - 16), radius=110, fill='#0B3A6E')
# laut dan gelombang
d.rounded_rectangle((16, 300, N - 16, N - 16), radius=110, fill='#1D6FB8')
d.rectangle((16, 300, N - 16, 380), fill='#1D6FB8')
for x in range(40, N - 40, 4):
    import math
    y = 300 + 14 * math.sin(x / 38)
    d.ellipse((x - 5, y - 5, x + 5, y + 5), fill='#7FD0FF')
# rangka jacket
putih = '#FFFFFF'
kaki = [((150, 455), (200, 130)), ((362, 455), (312, 130))]
for a, b in kaki:
    d.line((*a, *b), fill=putih, width=26)
for y1, y2 in ((455, 300), (300, 130)):
    def x(y, kiri):
        t = (455 - y) / 325
        return (150 + 50 * t) if kiri else (362 - 50 * t)
    d.line((x(y1, True), y1, x(y2, False), y2), fill=putih, width=14)
    d.line((x(y1, False), y1, x(y2, True), y2), fill=putih, width=14)
for y in (300, 130):
    t = (455 - y) / 325
    d.line((150 + 50 * t, y, 362 - 50 * t, y), fill=putih, width=18)
d.rectangle((160, 96, 352, 130), fill='#FFB347')

img.save(folder / 'ikon.png')
img.resize((28, 28), Image.LANCZOS).save(folder / 'ikon_28.png')
img.save(folder / 'ikon.ico', sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print('ikon dibuat')
