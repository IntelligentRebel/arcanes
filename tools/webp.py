#!/usr/bin/env python3
"""Version WebP des grandes planches, celle que le jeu télécharge (trois à quatre fois plus légère que le PNG).
Les PNG de assets/ restent les originaux des outils (build_hd, hd2_add, build_anim, build_fx...) ; à lancer après chacun d'eux :
  python3 tools/webp.py            convertit ce qui a changé
  python3 tools/webp.py --verifie  dit seulement ce qui manque
La transparence est gardée exacte (alpha_quality 100). La signature de chaque original est notée dans assets/webp.json :
tools/build.py refuse de construire quand un original a changé sans sa version WebP."""
import hashlib, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A = lambda *p: os.path.join(ROOT, 'assets', *p)
QUALITY = 90


def sources():
    out = ['hd.png', 'hd2.png', 'fx.png'] + [f for f in os.listdir(A()) if re.match(r'^anim\d*\.png$', f)]
    return sorted(f for f in out if os.path.exists(A(f)))


def digest(p):
    h = hashlib.sha1()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''): h.update(chunk)
    return h.hexdigest()


def stale():
    """Les originaux dont la version WebP manque ou date d'un autre état."""
    known = json.load(open(A('webp.json'))) if os.path.exists(A('webp.json')) else {}
    return [f for f in sources() if known.get(f) != digest(A(f)) or not os.path.exists(A(f[:-4] + '.webp'))]


def main():
    todo = stale()
    if '--verifie' in sys.argv:
        print('à convertir : ' + ', '.join(todo) if todo else 'tout est à jour'); sys.exit(1 if todo else 0)
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    known = json.load(open(A('webp.json'))) if os.path.exists(A('webp.json')) else {}
    for f in todo:
        im = Image.open(A(f)).convert('RGBA'); dst = A(f[:-4] + '.webp')
        im.save(dst, 'WEBP', quality=QUALITY, alpha_quality=100, method=6)
        back = Image.open(dst).convert('RGBA')
        if back.size != im.size or back.getchannel('A').tobytes() != im.getchannel('A').tobytes(): sys.exit(f + ' : la transparence a changé')
        known[f] = digest(A(f))
        print('%s %.1f Mo -> %.1f Mo' % (f, os.path.getsize(A(f)) / 1e6, os.path.getsize(dst) / 1e6), flush=True)
    json.dump({k: known[k] for k in sorted(known) if k in sources()}, open(A('webp.json'), 'w'), indent=1)


if __name__ == '__main__': main()
