"""Un apercu de toutes les entrees de personnage sur UNE image.

    py -3 apercu_entrees.py [premier] [dernier]

`planche_dc.py` sort une planche par entree, ce qui est juste mais demande
d'ouvrir cinquante images pour repondre a « laquelle est Kuhn ? ». Ici chaque
entree donne une rangee de six vignettes et son numero, et tout tient sur une
feuille.

Le choix des six n'est pas l'ordre du tableau : on prend les plus grandes,
parce qu'un combattant porte ses textures de corps en grand et ses details en
petit, et que ce sont les grandes qui se reconnaissent.

Ecrit le 2026-10-21, pour trouver les entrees de Kuhn -- l'androide gris et or
dont la version arcade n'a aucune texture, son corps entier etant son armure.
"""

import pathlib
import sys

from PIL import Image, ImageDraw

import textures_dc as T

ICI = pathlib.Path(__file__).parent
COTE, PAR_ENTREE, MARGE = 72, 6, 2


def vignettes(indice, mdl, me, tex, te):
    k, liste = T._appariement().get(indice, (None, []))
    if k is None or not liste:
        return k, []
    to, ts = te[k]
    brut = tex[to:to + ts]
    # Les plus grandes d'abord : ce sont celles qui se reconnaissent.
    gros = sorted(liste, key=lambda d: -(d["w"] * d["h"]))[:PAR_ENTREE]
    out = []
    for d in gros:
        try:
            pix = T.decode(brut, d)
        except Exception:
            continue
        # decode rend une liste de [r, g, b, a] ; putdata veut des n-uplets.
        im = Image.new("RGBA", (d["w"], d["h"]))
        im.putdata([tuple(p) for p in pix])
        fond = Image.new("RGB", im.size, (70, 70, 76))
        fond.paste(im, (0, 0), im)
        out.append(fond.resize((COTE, COTE), Image.NEAREST))
    return k, out


def main(premier, dernier):
    mdl, me = T.afs("MDL_DAT.AFS")
    tex, te = T.afs("TEX_DAT.AFS")
    rangees = []
    for i in range(premier, dernier + 1):
        try:
            k, vs = vignettes(i, mdl, me, tex, te)
        except Exception as e:
            print("  MDL %2d : %s" % (i, e))
            continue
        if vs:
            rangees.append((i, k, vs))
            print("  MDL %2d -> TEX %s : %d vignettes" % (i, k, len(vs)))

    if not rangees:
        print("rien a montrer")
        return
    larg = 44 + PAR_ENTREE * (COTE + MARGE)
    haut = len(rangees) * (COTE + MARGE) + MARGE
    toile = Image.new("RGB", (larg, haut), (22, 22, 24))
    d = ImageDraw.Draw(toile)
    y = MARGE
    for i, k, vs in rangees:
        d.text((4, y + COTE // 2 - 6), "%d" % i, fill=(235, 235, 240))
        x = 44
        for v in vs:
            toile.paste(v, (x, y))
            x += COTE + MARGE
        y += COTE + MARGE
    sortie = ICI / "textures_dc" / ("apercu_%d_%d.png" % (premier, dernier))
    sortie.parent.mkdir(exist_ok=True)
    toile.save(sortie)
    print("-> %s  %dx%d" % (sortie, toile.width, toile.height))


if __name__ == "__main__":
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 16
    b = int(sys.argv[2]) if len(sys.argv) > 2 else 76
    main(a, b)
