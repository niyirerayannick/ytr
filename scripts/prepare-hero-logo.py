"""Trace the official raster into transparent, independently animated SVG layers.

Build-only dependencies: Pillow, numpy, opencv-python-headless. No browser library.
The original branding asset is never modified. Geometry uses original coordinates.
"""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
rgb = np.array(Image.open(ROOT / 'static/branding/ytr-logo.png').convert('RGB'))
r, g, b = [rgb[:, :, i].astype(int) for i in range(3)]
y, x = np.indices(r.shape)
dark = (r < 95) & (g < 95) & (b < 95)
blue = (b > 125) & (b > r + 20) & (g > r + 15)
brown = (r > g * 1.35) & (r > b * 1.6) & (g < 120) & (r < 200)
orange = (r > 190) & (g > 65) & (b < 120)
white = (r > 215) & (g > 215) & (b > 215)

def paths(mask):
    contours, _ = cv2.findContours(mask.astype('uint8'), cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
    result = []
    for contour in contours:
        if abs(cv2.contourArea(contour)) < 3:
            continue
        points = cv2.approxPolyDP(contour, .65, True).reshape(-1, 2)
        result.append('M' + 'L'.join(f'{a},{b}' for a, b in points) + 'Z')
    return ''.join(result)

# Hand-labelled silhouette regions separate people without stretching the map.
people_regions = [
    [(54,560),(105,543),(134,550),(171,603),(157,651),(169,855),(80,855)],
    [(174,570),(215,521),(252,522),(281,546),(314,602),(285,653),(305,855),(176,855)],
    [(308,553),(332,490),(362,468),(397,476),(414,467),(477,524),(474,556),(434,578),(465,855),(309,855)],
    [(487,655),(516,569),(528,536),(559,515),(590,526),(613,513),(667,568),(664,596),(633,610),(659,855),(497,855)],
    [(656,850),(695,611),(724,550),(750,495),(777,484),(801,496),(825,487),(850,534),(876,578),(861,854)],
    [(887,855),(904,659),(893,616),(921,565),(952,552),(978,546),(1019,570),(1021,626),(990,671),(995,855)],
]
people_masks = []
for polygon in people_regions:
    mask = np.zeros_like(dark, dtype='uint8')
    cv2.fillPoly(mask, [np.array(polygon)], 1)
    people_masks.append(mask.astype(bool))
people_union = np.logical_or.reduce(people_masks)
layers = [
    ('globe', blue, '#8dd9ef'),
    ('frame', brown & (((x - 540) ** 2 + (y - 540) ** 2) > 500 ** 2), '#79330e'),
    ('africa', dark & (y >= 270) & ~people_union, '#17120f'),
    ('cross', dark & (y < 170) & (x > 485) & (x < 595), '#17120f'),
    ('bible', dark & (y < 288) & ~((x > 485) & (x < 595)), '#17120f'),
    ('dove', dark & (y >= 140) & (y < 230) & (x > 485) & (x < 595), '#17120f'),
    ('equipment', brown & (y >= 390) & (y < 850) & ~people_union & (x > 55) & (x < 1020), '#62442d'),
    ('roots', brown & (y >= 850) & (y <= 1035) & (x > 55) & (x < 1020), '#79330e'),
    ('fire', orange & (g < 205), '#ff8b24'),
    ('fire-core', orange & (g >= 205), '#ffe477'),
]
# Retain small enclosed white details (robes, hair, weapons); discard white fields.
count, labels, stats, _ = cv2.connectedComponentsWithStats(white.astype('uint8'))
details = np.zeros_like(white)
for label in range(1, count):
    if 4 < stats[label, cv2.CC_STAT_AREA] < 6000:
        details |= labels == label
details &= (y > 460) & (y < 860)
groups = []
for name, mask, color in layers:
    if name in ('fire', 'fire-core'):
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask.astype('uint8'))
        flames = []
        for label in range(1, count):
            if stats[label, cv2.CC_STAT_AREA] < 8:
                continue
            flames.append(f'<path class="logo-flame" style="--flame-delay:{-(label % 9) * .7}s;--flame-duration:{4 + label % 4}s" fill-rule="evenodd" d="{paths(labels == label)}"/>')
        groups.append(f'<g class="logo-{name}" fill="{color}">' + ''.join(flames) + '</g>')
    else:
        shape_id = f'ytr-shape-{name}'
        shape = f'<path id="{shape_id}" fill-rule="evenodd" d="{paths(mask)}"/>'
        sweep = ''
        if name in ('africa', 'bible', 'dove', 'roots'):
            sweep = f'<clipPath id="ytr-clip-{name}"><use href="#{shape_id}"/></clipPath><g clip-path="url(#ytr-clip-{name})"><rect class="logo-sweep logo-sweep-{name}" x="0" y="0" width="1080" height="1080" fill="url(#ytr-sweep-light)"/></g>'
        groups.append(f'<g class="logo-{name}" fill="{color}">{shape}{sweep}</g>')
# Each silhouette carries its own clothing and equipment, moving as one unit.
person_groups = []
for index, region in enumerate(people_masks):
    pieces = []
    for mask, color in [(dark, '#17120f'), (brown, '#62442d'), (details, '#fff4df')]:
        pieces.append(f'<path fill="{color}" fill-rule="evenodd" d="{paths(mask & region & (y < 855))}"/>')
    person_groups.append(f'<g class="logo-person" style="--person-delay:{index * .45}s">' + ''.join(pieces) + '</g>')
groups.append('<g class="logo-people">' + ''.join(person_groups) + '</g>')
svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080" fill="none" focusable="false" class="hero-logo-art">' + '<defs><linearGradient id="ytr-sweep-light" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#ffbc61" stop-opacity="0"/><stop offset=".42" stop-color="#ffd08a" stop-opacity="0"/><stop offset=".5" stop-color="#ffe9b8" stop-opacity=".8"/><stop offset=".58" stop-color="#ffbc61" stop-opacity="0"/><stop offset="1" stop-color="#ffbc61" stop-opacity="0"/></linearGradient></defs>' + ''.join(groups) + '</svg>'
(ROOT / 'static/branding/ytr-logo-layered.svg').write_text(svg, encoding='utf-8')
(ROOT / 'templates/home/partials/hero_logo_art.html').write_text(svg, encoding='utf-8')
print(f'Layered transparent SVG: {len(svg):,} bytes')
