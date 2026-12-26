"""python3 test/tile.py out name name …: several .shots/ pictures on one sheet, labelled."""
import sys
from PIL import Image, ImageDraw
D = __file__.rsplit('/', 2)[0] + '/.shots/'
out, names = sys.argv[1], sys.argv[2:]
cols = 2 if len(names) < 7 else 3
w = 1600 // cols
ims = [Image.open(f'{D}{n}.png').convert('RGB') for n in names]
h = round(w * ims[0].height / ims[0].width)
S = Image.new('RGB', (w * cols, h * -(-len(ims) // cols)))
for i, (m, n) in enumerate(zip(ims, names)):
    m = m.resize((w, h))
    ImageDraw.Draw(m).text((6, 4), n, fill=(255, 230, 0))
    S.paste(m, (i % cols * w, i // cols * h))
S.save(f'{D}{out}.png')
