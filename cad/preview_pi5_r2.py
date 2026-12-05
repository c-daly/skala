"""Preview R2 using exported STL triangles and the retained deck STEP."""
from pathlib import Path
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import upper_s1 as U
from pi5_adapter import BASE, BOARD, OUT, ROOT


def main():
    stl = OUT/'pi5_adapter_centered_r2.stl'
    receipt = json.loads((OUT/'validation.json').read_text())
    assert hashlib.sha256(stl.read_bytes()).hexdigest() == receipt['stl_sha256']
    raw = stl.read_bytes()
    count = int.from_bytes(raw[80:84], 'little')
    dtype = np.dtype([('normal','<f4',3), ('vertices','<f4',(3,3)), ('attribute','<u2')])
    # STL origin is plate lower-left. Convert back to robot frame.
    triangles = np.frombuffer(raw,dtype=dtype,offset=84,count=count)['vertices'].astype(float)
    triangles += np.array([-16,-64,76])
    deck = U.installed()['deck']
    verts, faces = deck.tessellate(.04,.1)
    deck_triangles = np.array([tuple(v) for v in verts])[np.array(faces)]
    image = Image.new('RGB',(1500,1000),'#f4f6f8')
    draw = ImageDraw.Draw(image)
    fontfile = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    title = ImageFont.truetype(fontfile,27)
    font = ImageFont.truetype(fontfile,20)
    small = ImageFont.truetype(fontfile,17)
    draw.text((30,20),'R2 — CENTERED PI, EIGHT SEPARATE FIXING HOLES',font=title,fill='#172b3a')
    for i in range(2):
        scale = 4 if i == 0 else 4.2
        def point(x,y):
            if i == 0:
                return 70+(x+110)*scale, 165+(64-y)*scale
            return 1010+(x+16)*scale, 165+(64-y)*scale
        draw.text((40 if i==0 else 945,85),
                  'On the existing main deck (top view)' if i==0 else 'Exported print + centered PCB',font=font,fill='#172b3a')
        if i == 0:
            for tri in deck_triangles:
                draw.polygon([point(x,y) for x,y,z in tri],fill='#c4cbd1')
        for tri in triangles:
            draw.polygon([point(x,y) for x,y,z in tri],fill='#333c44')
        overlay = Image.new('RGBA',image.size)
        od = ImageDraw.Draw(overlay)
        od.rectangle([point(-12,42.5),point(44,-42.5)],
                     fill=(45,178,110,110),outline='#26915b',width=3)
        image = Image.alpha_composite(image.convert('RGBA'),overlay).convert('RGB')
        draw = ImageDraw.Draw(image)
        for idx,(x,y) in enumerate(BASE):
            cx,cy = point(x,y)
            draw.ellipse((cx-9,cy-9,cx+9,cy+9),outline='#e64f36',width=3)
            if i == 0:
                endx = cx-80 if x<0 else cx+110
                endy = cy-55 if y>0 else cy+55
                draw.line((cx,cy,endx,endy),fill='#ba3622',width=2)
                draw.text((endx-30,endy-22 if y>0 else endy+3),f'{x:+g}, {y:+g}',font=small,fill='#ba3622')
        for x,y in BOARD:
            cx,cy = point(x,y)
            draw.ellipse((cx-6,cy-6,cx+6,cy+6),outline='#70aeff',width=2)
        draw.text(point(-4,70),'USB side (+Y)',font=small,fill='#172b3a')
    draw.text((40,775),'Red: four M3 lower fixings    Blue: four M2.5 Pi fixings    Green: centered PCB outline',font=font,fill='#172b3a')
    draw.text((40,815),'Lower fixings: 24 x 96 mm rectangle. Both rows move 8 mm inward from the rejected tabbed plate.',font=font,fill='#172b3a')
    draw.text((40,855),'Reuse the main deck. Relocate its four 12 mm Pi-platform standoffs to the marked grid holes.',font=font,fill='#172b3a')
    draw.text((40,895),'Coordinates are robot X,Y in mm. Main-deck hole availability verified against its exported CAD.',font=small,fill='#526473')
    draw.text((40,925),'This drawing omits the HAT, cooler and inserted USB devices; those clearances still need physical checks.',font=small,fill='#526473')
    image.save(OUT/'assembly-preview.png')


if __name__ == '__main__':
    main()
