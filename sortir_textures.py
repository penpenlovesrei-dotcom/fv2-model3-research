"""Sort les textures d'une entree MDL dans un dossier, une par fichier.

    py -3 sortir_textures.py <mdl> <tex> <dossier> [nom]

`textures_dc.py png` ecrit aussi des fichiers, mais il apparie par indice, ce
qui n'est vrai que pour les entrees 0 a 15 ; au-dela il faut donner les deux
entrees, comme `planche_dc.py` le fait pour les planches.

Chaque texture sort en PNG RGBA sous `<rang>_<w>x<h>_<format>.png`, et un
`textures.csv` donne le tableau de descripteurs tel qu'il est dans l'entree
MDL : rang, taille, format de pixel, format de stockage, offset dans l'entree
TEX. Le rang est ce qui identifie une texture dans le modele -- c'est par lui
que les parties la citent -- donc c'est lui qui commence le nom.
"""

import csv
import pathlib
import sys

import textures_dc as T

PIXEL = {0: "ARGB1555", 1: "RGB565", 2: "ARGB4444"}
STOCKAGE = {1: "brut", 3: "VQ"}


def main(i, k, dossier, nom=""):
    mdl, me = T.afs("MDL_DAT.AFS")
    tex, te = T.afs("TEX_DAT.AFS")
    mo, ms = me[i]
    to, ts = te[k]
    # descripteurs rend (offset du tableau, liste) : le second seul nous sert.
    _, liste = T.descripteurs(mdl[mo:mo + ms], ts)
    brut = tex[to:to + ts]

    out = pathlib.Path(dossier)
    out.mkdir(parents=True, exist_ok=True)
    lignes = []
    for rang, d in enumerate(liste):
        # decode veut le tampon qui COMMENCE a l'offset de la texture, pas
        # l'entree entiere : lui donner le debut de l'entree decode 45 fois la
        # premiere texture, et les fichiers sortent tous pareils. C'est ainsi
        # que T.planche l'appelle, et c'est la seule facon juste.
        taille = T.taille_stockee(d["w"], d["h"], d["stockage"])
        morceau = brut[d["off"]:d["off"] + taille]
        if len(morceau) < taille:
            print("   rang %d : %d octets au lieu de %d, ignore" % (rang, len(morceau), taille))
            continue
        pix = T.decode(morceau, d)
        f = "%02d_%dx%d_%s.png" % (rang, d["w"], d["h"], PIXEL.get(d["pixel"], str(d["pixel"])))
        # T.png veut la liste rendue par decode : un [r, g, b, a] par texel.
        T.png(str(out / f), d["w"], d["h"], pix)
        lignes.append((f, rang, d["w"], d["h"],
                       PIXEL.get(d["pixel"], d["pixel"]),
                       STOCKAGE.get(d["stockage"], d["stockage"]),
                       "0x%X" % d["off"]))
    with open(out / "textures.csv", "w", newline="", encoding="utf-8") as fh:
        e = csv.writer(fh)
        e.writerow(["fichier", "rang", "largeur", "hauteur", "pixel", "stockage", "offset_tex"])
        e.writerows(lignes)
    print("%s : MDL %d x TEX %d, %d textures -> %s" % (nom or "", i, k, len(lignes), out))
    return len(lignes)


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]), sys.argv[3],
         sys.argv[4] if len(sys.argv) > 4 else "")
