"""Make a made-up one-page typed price list, then a 'scanned' image-only PDF of it.
Run: python make_scan.py sample
Writes source-text.txt (the real text), scan.png and scanned-original.pdf (image only)."""
import sys, os, random
import fitz
import numpy as np
from PIL import Image, ImageFilter

out = sys.argv[1]
os.makedirs(out, exist_ok=True)
random.seed(7)
np.random.seed(7)

W, H = 612, 792
doc = fitz.open()
pg = doc.new_page(width=W, height=H)
truth = []

def text(x, y, s, size=10.5, bold=False, center=False):
    font = 'cobo' if bold else 'cour'
    if center:
        w = fitz.get_text_length(s, fontname=font, fontsize=size)
        x = (W - w) / 2
    pg.insert_text((x, y), s, fontname=font, fontsize=size)
    truth.append(s)

y = 72
text(0, y, 'HARBOR LANE HARDWARE CO.', 15, True, True); y += 18
text(0, y, '412 Wharf Street - Port Ellery - Tel. 555-0148', 10, False, True); y += 30
text(0, y, 'SPRING PRICE LIST - EFFECTIVE MARCH 1, 1998', 12, True, True); y += 28
para = ['Prices below apply to counter and phone orders placed',
        'between March 1 and May 31, 1998. Contractor accounts',
        'receive the discount shown in Section 2. All prices are',
        'per unit unless noted.']
for s in para:
    text(72, y, s); y += 14
y += 14
text(72, y, '1. FASTENERS AND FITTINGS', 11, True); y += 12

cols = [72, 150, 372, 462, 540]
rows = [('Item No.', 'Description', 'Unit', 'Price'),
        ('HL-1021', 'Wood screws, #8 x 1-1/4", zinc', 'Box of 100', '$4.95'),
        ('HL-1034', 'Machine bolts, 3/8" x 2", hex', 'Box of 25', '$6.40'),
        ('HL-1052', 'Flat washers, 3/8", steel', 'Box of 100', '$3.15'),
        ('HL-1107', 'Copper elbow, 1/2", 90°', 'Each', '$0.89'),
        ('HL-1118', 'PVC coupling, 3/4", Sch. 40', 'Each', '$0.42'),
        ('HL-1203', 'Hose clamp, 1-1/4", stainless', 'Each', '$1.10'),
        ('HL-1240', 'Picture hanger kit, 30 pc.', 'Kit', '$2.75'),
        ('HL-1306', 'Drywall anchors, #6, plastic', 'Bag of 50', '$3.60')]
rh = 18
top = y
for i, r in enumerate(rows):
    yy = top + i * rh
    for j in range(4):
        pg.draw_rect(fitz.Rect(cols[j], yy, cols[j + 1], yy + rh), color=(0, 0, 0), width=0.7)
        s = r[j]
        fs = 9.5
        font = 'cobo' if i == 0 else 'cour'
        if j == 3:
            w = fitz.get_text_length(s, fontname=font, fontsize=fs)
            x = cols[4] - 6 - w
        else:
            x = cols[j] + 5
        pg.insert_text((x, yy + 12.5), s, fontname=font, fontsize=fs)
    truth.append(' '.join(r))
y = top + len(rows) * rh + 28
text(72, y, '2. ORDERING TERMS', 11, True); y += 18
terms = ['1) Phone orders received by 2:00 p.m. ship the same',
         '   business day.',
         '2) Orders over $50.00 ship free within the county.',
         '3) Contractor accounts receive 8% off list prices on',
         '   orders of $100.00 or more.',
         '4) Returns are accepted within 30 days with the',
         '   original receipt.']
for s in terms:
    text(72, y, s); y += 14
text(0, H - 60, 'Prices subject to change without notice.    Page 1 of 1', 9, False, True)

meta = {k: '' for k in ('author', 'creator', 'producer', 'title', 'subject', 'keywords')}
with open(os.path.join(out, 'source-text.txt'), 'w', encoding='utf-8') as f:
    f.write('\n'.join(t.strip() for t in truth) + '\n')

# 'scan': 200 dpi gray, slight tilt, noise, specks, soft blur, lower contrast
pix = pg.get_pixmap(dpi=200, colorspace=fitz.csGRAY)
img = Image.frombytes('L', (pix.width, pix.height), pix.samples)
img = img.rotate(0.6, resample=Image.BICUBIC, expand=False, fillcolor=255)
a = np.asarray(img).astype(np.float32)
a = 30 + a * (225 - 30) / 255.0             # paper not pure white, ink not pure black
a += np.random.normal(0, 9, a.shape)        # sensor noise
for _ in range(260):                         # dust specks
    yy, xx = np.random.randint(0, a.shape[0]), np.random.randint(0, a.shape[1])
    a[yy:yy + 2, xx:xx + 2] -= np.random.randint(40, 110)
a[:, :18] -= 35                              # dark scanner edge on the left
img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.7))
img.save(os.path.join(out, 'scan.png'))
sdoc = fitz.open()
sp = sdoc.new_page(width=W, height=H)
sp.insert_image(sp.rect, filename=os.path.join(out, 'scan.png'))
sdoc.set_metadata(meta)
sdoc.save(os.path.join(out, 'scanned-original.pdf'), deflate=True)
print('ok', len(truth), 'lines', img.size)
