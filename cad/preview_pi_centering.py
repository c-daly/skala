"""Top-view comparison rendered from the actual original and review STL files."""
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'cad/review/pi5-centered-original'
im = Image.new('RGB', (1200, 900), '#f4f6f8')
d = ImageDraw.Draw(im)
font_path = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
font = ImageFont.truetype(font_path, 23)
small = ImageFont.truetype(font_path, 18)
d.text((30, 20), 'PI CENTERING CHECK — ORIGINAL PLATE AND LOWER FIXINGS RETAINED', font=font, fill='#172b3a')
cases = [(ROOT/'cad/out/stl/pi4_adapter_s1.stl', 10, (-29, 29), 'Original: board offset 10 mm'),
         (OUT/'centered-review-only.stl', 0, (-39, 19), 'Proposed: board centered')]
for i, (path, offset, board_ys, title) in enumerate(cases):
    ox, oy, scale = 115 + i*590, 160, 5
    def point(x, y):
        return ox+(x+32)*scale, oy+(48-y)*scale
    raw = path.read_bytes()
    count = int.from_bytes(raw[80:84], 'little')
    dtype = np.dtype([('normal','<f4',3), ('vertices','<f4',(3,3)), ('attribute','<u2')])
    triangles = np.frombuffer(raw,dtype=dtype,offset=84,count=count)['vertices']
    for triangle in triangles:
        d.polygon([point(x-32, y-48) for x,y,z in triangle], fill='#41484f')
    overlay = Image.new('RGBA', im.size)
    od = ImageDraw.Draw(overlay)
    od.rectangle([point(-28,offset+42.5), point(28,offset-42.5)],
                 fill=(48,170,112,105), outline='#29865f', width=3)
    im = Image.alpha_composite(im.convert('RGBA'), overlay).convert('RGB')
    d = ImageDraw.Draw(im)
    for x in (-24,24):
        for y in (-40,40):
            cx,cy = point(x,y)
            d.ellipse((cx-8.5,cy-8.5,cx+8.5,cy+8.5), outline='#ed5339', width=3)
    for x in (-24.5,24.5):
        for y in board_ys:
            cx,cy = point(x,y)
            d.ellipse((cx-6.75,cy-6.75,cx+6.75,cy+6.75), outline='#408cf4', width=3)
    d.text((ox-35,85),title,font=font,fill='#172b3a')
    d.text((ox+55,120),'USB side (+Y)',font=small,fill='#172b3a')
    if i:
        for x in (-24,24):
            cx,cy=point(x,-40)
            d.ellipse((cx-21,cy-21,cx+21,cy+21),outline='#a32317',width=2)
        d.text((ox-45,690),'Bottom two hole pairs overlap.',font=small,fill='#a32317')
        d.text((ox-45,720),'All four lower fixings lie under the PCB.',font=small,fill='#a32317')
    else:
        d.text((ox-35,690),'USB-side lower fixings lie under the PCB.',font=small,fill='#172b3a')
d.text((30,780),'Green: 56 x 85 mm PCB    Red: lower M3 holes    Blue: Pi M2.5 holes',font=small,fill='#172b3a')
d.text((30,815),'Plate: 64 x 96 mm. Retained lower pattern: 48 x 80 mm. Review only — do not print.',font=small,fill='#172b3a')
im.save(OUT/'centering-comparison.png')
