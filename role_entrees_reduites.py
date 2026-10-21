"""A quoi sert la troisieme entree, plus petite, de chaque combattant.

    py -3 role_entrees_reduites.py [premier] [dernier]

Le README donnait son role pour inconnu. La question se tranche sans ouvrir
une seule image : **une texture est son contenu**, donc deux entrees qui
partagent leurs textures au pixel pres habillent le meme personnage de la meme
facon, et celle qui a moins de parties est la moins detaillee.

Le depart est une mesure faite sur la version arcade : un combattant qui perd
son armure fait apparaitre des textures que le modele habille ne montre jamais
-- peau, sous-vetement, torse. **Un modele sans armure apporte donc des
textures a lui.** Un modele de moindre detail n'en apporte aucune. C'est ce
test que ce script applique a toutes les entrees.

Pour chaque entree il imprime :

    parties          le compte d'etats du Tile Accelerator, qui est le compte
                     de parties du modele
    meilleur parent  l'entree, plus detaillee, avec qui elle partage le plus
    partage          la part de ses textures qui sont AUSSI dans ce parent
    propres          combien de ses textures n'existent dans aucune autre
                     entree de personnage -- c'est le nombre qui tranche

Aucune dependance hors de textures_dc.py.
"""

import collections
import hashlib
import re
import subprocess
import sys

import textures_dc as T


def parties_par_entree():
    """Le compte de parties, lu dans le profil d'afs.py (colonne 'etats TA')."""
    sortie = subprocess.run([sys.executable, "afs.py", "profil",
                             "dreamcast/MDL_DAT.AFS", "78"],
                            capture_output=True, text=True).stdout
    out = {}
    for ligne in sortie.splitlines():
        m = re.match(r"\s*\[\s*(\d+)\]\s+0x[0-9a-f]+\s+(\d+)\s+\S+\s+(\d+)", ligne)
        if m:
            out[int(m.group(1))] = (int(m.group(2)), int(m.group(3)))
    return out


def jeux(premier, dernier):
    mdl, me = T.afs("MDL_DAT.AFS")
    tex, te = T.afs("TEX_DAT.AFS")
    app = T._appariement()
    out = {}
    for i in range(premier, dernier + 1):
        k, liste = app.get(i, (None, []))
        if k is None or not liste:
            continue
        to, ts = te[k]
        ent = tex[to:to + ts]
        ens = set()
        for d in liste:
            t = T.taille_stockee(d["w"], d["h"], d["stockage"])
            m = ent[d["off"]:d["off"] + t]
            if len(m) < t:
                continue
            pix = T.decode(m, d)
            ens.add(hashlib.md5(b"".join(bytes(p) for p in pix)).hexdigest())
        if ens:
            out[i] = ens
        print("  entree %2d : %2d textures" % (i, len(ens)), flush=True)
    return out


def main(premier, dernier):
    parts = parties_par_entree()
    J = jeux(premier, dernier)

    print()
    print("entree  parties  textures   meilleur parent  partage   propres")
    reduites = []
    for i in sorted(J):
        pi = parts.get(i, (0, 0))[1]
        meilleur, score = None, 0
        for j in sorted(J):
            if j == i or parts.get(j, (0, 0))[1] <= pi:
                continue
            c = len(J[i] & J[j])
            if c > score:
                meilleur, score = j, c
        propres = J[i] - set().union(*[J[j] for j in J if j != i])
        txt = "%6d  %7d  %8d" % (i, pi, len(J[i]))
        if meilleur is None:
            print(txt + "        --              --   %7d" % len(propres))
        else:
            part = 100 * score // len(J[i])
            print(txt + "   %13d  %6d%%   %7d" % (meilleur, part, len(propres)))
            if part >= 90:
                reduites.append((i, meilleur, part, len(propres), pi,
                                 parts.get(meilleur, (0, 0))[1]))

    print()
    print("Les entrees dont 90 %% ou plus des textures viennent d'une entree")
    print("plus detaillee, et qui n'en apportent aucune en propre :")
    for i, j, part, pr, pi, pj in reduites:
        verdict = "moindre detail" if pr == 0 else "%d textures a elle" % pr
        print("   %2d (%3d parties)  <-  %2d (%3d parties)   %3d%%   %s"
              % (i, pi, j, pj, part, verdict))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 16,
         int(sys.argv[2]) if len(sys.argv) > 2 else 76)
