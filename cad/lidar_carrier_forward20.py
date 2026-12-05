"""Forward-shifted carrier suspension fit candidate; retain original parts."""
import json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

from export_s0_fit import validate_stl
from build123d import export_step, export_stl
import sensors_s1 as S

OUT = Path(__file__).parent / 'review/lidar-carrier-forward20'
SHIFT = 20.0
X = -44 + SHIFT


def revised(part, bottom, height):
    for y in (-24, 24):
        part += S.cyl(1.35, height, (-44, y, bottom))
        part -= S.cyl(1.35, height + 2, (X, y, bottom - 1))
    return part


def carrier():
    part = S.interface_carrier()
    for y in (-24, 24):
        part += S.box((12, 12, 3), (-24, y, 117.5))
    return revised(part, 116, 3)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    parts = {
        'lidar_interface_carrier_forward20': carrier(),
        'lidar_bridge_forward20': revised(S.lidar_bridge(), 134, 4),
    }
    results = {}
    for name, part in parts.items():
        assert part.is_valid and len(part.solids()) == 1
        bb = part.bounding_box()
        printable = part.translate((-bb.min.X, -bb.min.Y, -bb.min.Z))
        export_step(printable, str(OUT / (name + '.step')))
        file = OUT / (name + '.stl')
        export_stl(printable, str(file), tolerance=.025, angular_tolerance=.1)
        results[name] = validate_stl(file, printable.volume)
        results[name]['bounds_mm'] = list(printable.bounding_box().size)

    # Check the upper washer envelopes against all scanner columns. Both
    # occupy the upper surface of P12, so this matters even with clear holes.
    minimum = float('inf')
    for y in (-24, 24):
        washer = S.cyl(3, .5, (X, y, 138))
        for xy in S.LIDAR_HOLES:
            column = S.U.standoff(35, xy, 138, 6)
            common = washer & column
            assert common is None or common.volume < 1e-6
            distance = ((X-xy[0])**2 + (y-xy[1])**2)**.5
            minimum = min(minimum, distance - 3 - 6 / 3**.5)
    assert minimum > 3.0
    results['suspension'] = {'forward_shift_mm': SHIFT,
        'robot_frame_centres_mm': [[X, -24], [X, 24]],
        'hole_diameter_mm': 2.7, 'spacing_mm': 48,
        'scanner_column_conservative_clearance_mm': minimum,
        'usb_plug_clearance': 'Unverified: actual plug envelope not measured'}
    (OUT / 'validation.json').write_text(json.dumps(results, indent=2)+'\n')
    image = Image.new('RGB', (1100, 800), 'white')
    draw = ImageDraw.Draw(image)
    for index, (name, part) in enumerate(parts.items()):
        raw = (OUT / (name + '.stl')).read_bytes()
        dtype = np.dtype([('n','<f4',3),('v','<f4',(3,3)),('a','<u2')])
        triangles = np.frombuffer(raw, dtype=dtype, offset=84)['v']
        scale = 8 if index == 0 else 4.6
        ox, oy = (150, 650) if index == 0 else (520, 700)
        for triangle in triangles:
            if np.ptp(triangle[:,2]) < 1e-5:
                draw.polygon([(ox+float(x)*scale,oy-float(y)*scale)
                              for x,y,z in triangle], fill='#35495c')
        bb = part.bounding_box()
        for y in (-24,24):
            px,py=ox+(X-bb.min.X)*scale,oy-(y-bb.min.Y)*scale
            draw.ellipse((px-11,py-11,px+11,py+11),outline='#e55b2c',width=3)
        draw.text((50 if index == 0 else 520,35),name,fill='black')
    draw.text((45,740),'Top view of exported STLs. Orange rings: relocated holes. Forward = right.',fill='black')
    draw.text((45,765),'20 mm shift; matching upper plate required. Actual USB plug clearance remains a fit check.',fill='black')
    image.save(OUT / 'preview.png')
    print(json.dumps(results, indent=2))


if __name__ == '__main__':
    main()
