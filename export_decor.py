"""Sort un decor Dreamcast en OBJ + MTL + textures, par la lecture exacte.

La GEOMETRIE n'est pas reconstituee : `rubans_dc.py` lit les rubans exactement
(pavage a 100 %), donc plus de symetrie d'ordre 4, plus de fermeture de boucles
d'aretes, plus de raccordements inventes.

DEUX CHOSES, en revanche, ne se lisent PAS dans l'entree MDL et sont des choix
explicites, signales comme tels :

1. LE MODE D'ADRESSAGE DE TEXTURE. Le mot TSP de chaque partie porte les bits
   « Flip UV » en 18-17 et « Clamp UV » en 16-15. Mesure sur le decor
   d'entrainement : les parties a flip=2 ont u qui monte a 2,0 voire 9,95, les
   parties a flip=0 ont u et v dans [0,1]. Ce sont donc des modes
   d'ADRESSAGE -- repetition en miroir -- et non un sens de pose.

   On ne peut pas cuire le miroir dans les UV : 49,9 % des triangles concernes
   sont a cheval sur une tuile, et les replier les deformerait. Le mode est
   donc porte par le NOM DU MATERIAU (`_mir` ou `_cla`), et
   `importer_blender.py` le pose sur le noeud d'image.

2. L'INSTANCIATION DES EMETTEURS (option `--anneau`). Le fichier contient cinq
   assemblages d'emetteurs : quatre superposes a un seul coin, en (-6, -6), aux
   hauteurs 0,36 / 1,24 / 2,12 / 3,00 -- et quatre autres a des angles
   irreguliers (15 deg, 141 deg, 220 deg, 225 deg) dont un au centre du ring.
   Les en-tetes de partie de ces cinq assemblages sont IDENTIQUES au cadre
   englobant pres : rien dans la partie ne dit lesquels sont dessines. La
   selection se fait au-dessus, dans la structure de groupe qu'on n'a pas
   etablie.

   `--anneau` reproduit ce que le jeu montre : on garde le seul assemblage
   exterieur et on le replique par rotations de 90 deg. C'est un CHOIX DE
   MODELISATION, pas une lecture du fichier.

   Le critere n'est pas code en dur : les textures 3 et 4 sont employees par
   exactement les 56 parties des cinq assemblages et par rien d'autre, ce qui
   les identifie ; on prend le groupe de hauteurs du cluster le plus
   excentre, et on jette les autres.

Usage :
    py -3 export_decor.py TEST                -> export_decor/TEST/
    py -3 export_decor.py TEST --anneau       emetteurs et lasers sur 4 coins
    py -3 export_decor.py 75                  par indice MDL
    py -3 export_decor.py --tous [--anneau]   les treize decors
    py -3 export_decor.py TEST --sans-texture
"""

import math
import pathlib
import struct
import sys

ICI = pathlib.Path(__file__).parent
sys.path.insert(0, str(ICI))
import rubans_dc as R
import textures_dc as T

NL = chr(10)

# rang dans la table de ressources de scene -> (nom interne, MDL, TEX)
DECORS = [
    ("TEST", 75, 112), ("WESTERN", 76, 113), ("AC_CARRIER", 0, 0),
    ("ROOM_00", 60, 89), ("GREAT_BM", 35, 58), ("FURNACE", 34, 56),
    ("STORE", 68, 100), ("HANGAR", 39, 62), ("CAPSULE", 22, 23),
    ("DAM", 26, 33), ("TOWER", 74, 111), ("BUILDING", 19, 20),
    ("MUSEUM", 55, 78),
]
PAR_NOM = {n: (m, t) for n, m, t in DECORS}
PAR_MDL = {m: (n, t) for n, m, t in DECORS}

# les textures des assemblages d'emetteurs, et celle des faisceaux
TEX_EMETTEUR = (3, 4)
TEX_FAISCEAU = (1,)


def mode_adressage(tsp):
    """Rend 'mir' si une repetition en miroir est active, 'cla' sinon."""
    return "mir" if (tsp >> 17) & 3 else "cla"


def _miroir(t):
    """Replie une coordonnee quelconque dans [0,1] par repetition en miroir."""
    t = t - 2.0 * math.floor(t / 2.0)      # dans [0,2)
    return 2.0 - t if t > 1.0 else t


def _coupe(poly, axe, ligne):
    """Coupe un polygone UV en deux le long de u=ligne ou v=ligne.

    Sutherland-Hodgman, applique deux fois : une fois pour garder ce qui est
    avant la ligne, une fois pour ce qui est apres. Position et coordonnees de
    texture sont interpolees ensemble, donc la decoupe ne deforme rien.
    """
    def cote(s):
        return s[3 + axe] - ligne

    def garde(signe):
        out = []
        n = len(poly)
        for i in range(n):
            a, c = poly[i], poly[(i + 1) % n]
            da, dc = cote(a) * signe, cote(c) * signe
            if da >= -1e-9:
                out.append(a)
            if (da > 1e-9) != (dc > 1e-9) and abs(dc - da) > 1e-12:
                f = da / (da - dc)
                out.append(tuple(a[k] + (c[k] - a[k]) * f for k in range(5)))
        return out if len(out) >= 3 else []

    return garde(-1.0), garde(1.0)


def plie_sur_les_tuiles(tri, miroir):
    """Rend des triangles dont les UV tiennent dans [0,1].

    Pour un materiau en MIROIR, un triangle qui enjambe une limite de tuile ne
    peut pas voir ses UV repliees telles quelles -- ca le deformerait. On le
    DECOUPE donc sur les lignes entieres de u et de v, puis on replie chaque
    morceau, qui tient alors dans une seule tuile. Mesure sur le decor
    d'entrainement : 49,9 % des triangles concernes enjambent une limite.

    Pour un materiau en bords tenus, il n'y a rien a decouper : on ecrete.
    """
    if not miroir:
        return [tuple(s[:3] + (min(1.0, max(0.0, s[3])), min(1.0, max(0.0, s[4])))
                      for s in tri)]
    morceaux = [list(tri)]
    for axe in (0, 1):
        suivant = []
        for poly in morceaux:
            vals = [s[3 + axe] for s in poly]
            lo, hi = math.floor(min(vals)), math.ceil(max(vals))
            bouts = [poly]
            for ligne in range(lo + 1, hi):
                encore = []
                for p in bouts:
                    a, c = _coupe(p, axe, float(ligne))
                    encore += [x for x in (a, c) if x]
                bouts = encore
            suivant += bouts
        morceaux = suivant
    out = []
    for poly in morceaux:
        plie = [s[:3] + (_miroir(s[3]), _miroir(s[4])) for s in poly]
        for i in range(1, len(plie) - 1):
            out.append((plie[0], plie[i], plie[i + 1]))
    return out


def boite(b, offset):
    cx, cy, cz, r = struct.unpack_from("<4f", b, offset + 0x10)
    return cx, cy, cz, r


def hauteurs_du_cluster_externe(b, parts):
    """Les hauteurs de l'assemblage d'emetteurs le plus excentre.

    Les emetteurs se reconnaissent a leur texture (3 ou 4) ; on prend le rayon
    XZ du centre de leur boite, on garde ceux du cluster le plus lointain, et
    on rend l'ensemble de leurs hauteurs arrondies.
    """
    rayons = []
    for en, _, _ in parts:
        if en["index_texture"] in TEX_EMETTEUR:
            cx, cy, cz, _ = boite(b, en["offset"])
            rayons.append((math.hypot(cx, cz), cy))
    if not rayons:
        return set()
    rmax = max(r for r, _ in rayons)
    seuil = rmax * 0.85
    return {round(cy, 2) for r, cy in rayons if r >= seuil}


def garde(b, en, hauteurs):
    """Faut-il garder cette partie quand --anneau est demande ?"""
    if en["index_texture"] not in TEX_EMETTEUR + TEX_FAISCEAU:
        return True
    _, cy, _, _ = boite(b, en["offset"])
    return any(abs(cy - h) < 0.05 for h in hauteurs)


def tourne(x, z, quart):
    """Rotation de quart * 90 degres autour de l'axe Y."""
    if quart == 0:
        return x, z
    if quart == 1:
        return -z, x
    if quart == 2:
        return -x, -z
    return z, -x


def textures(dossier, indice_mdl, prefixe):
    tex, k, liste = T.textures_de_lentree(indice_mdl)
    if k is None:
        return []
    to = T.afs("TEX_DAT.AFS")[1][k][0]
    noms = []
    for i, d in enumerate(liste):
        n = T.taille_stockee(d["w"], d["h"], d["stockage"])
        brut = tex[to + d["off"]: to + d["off"] + n]
        nom = "%s_tex%02d.png" % (prefixe, i)
        transparente = False
        if len(brut) == n:
            pix = T.decode(brut, d)
            T.png(dossier / nom, d["w"], d["h"], pix)
            transparente = sum(1 for q in pix if q[3] < 255) * 100 > len(pix)
        noms.append((nom, transparente))
    return noms


def ecris(dossier, nom, indice_mdl, avec_textures=True, anneau=False):
    dossier.mkdir(parents=True, exist_ok=True)
    b, parts = R.entree(indice_mdl)
    noms_tex = textures(dossier, indice_mdl, nom) if avec_textures else []

    # Le critere d'emetteur (textures 3 et 4, et rien d'autre) a ete MESURE sur
    # le decor d'entrainement, ou il couvre exactement les 56 parties des cinq
    # assemblages. Rien ne dit qu'il vaut ailleurs, et l'appliquer au hasard
    # jetterait de la geometrie legitime. On refuse donc, plutot que d'abimer.
    if anneau and nom != "TEST":
        print("   --anneau ignore pour %s : le critere d'emetteur est mesure "
              "sur TEST seulement" % nom)
        anneau = False
    hauteurs = hauteurs_du_cluster_externe(b, parts) if anneau else set()
    quarts = (0, 1, 2, 3) if anneau else (0,)

    lignes_v, lignes_vt = [], []
    index = {}
    faces = {}
    jetees = 0
    # un OBJET par GROUPE : c'est le niveau au-dessus de la partie, etabli par
    # la mesure des ecarts (voir rubans_dc.groupes). Blender les importe alors
    # comme des objets nommes, qu'on peut isoler et cacher un par un.
    grs = R.groupes(b, parts)
    appartenance = {}
    for ig, g in enumerate(grs):
        for en, _, _ in g["parties"]:
            appartenance[en["offset"]] = ig
    for num, (en, rub, som) in enumerate(parts):
        mobile = en["index_texture"] in TEX_EMETTEUR + TEX_FAISCEAU
        if anneau and not garde(b, en, hauteurs):
            jetees += 1
            continue
        mode = mode_adressage(en["tsp"])
        mat = "tex%02d_%s" % (en["index_texture"], mode)
        miroir = mode == "mir"
        for quart in (quarts if (anneau and mobile) else (0,)):
            for code, suite in rub:
                for tri in R.triangles(suite):
                    brut = []
                    for off in tri:
                        x, y, z, u, v = som[off]
                        rx, rz = tourne(x, z, quart)
                        brut.append((rx, y, rz, u, v))
                    for morceau in plie_sur_les_tuiles(brut, miroir):
                        coins = []
                        for x, y, z, u, v in morceau:
                            cle = (round(x, 5), round(y, 5), round(z, 5),
                                   round(u, 5), round(v, 5))
                            if cle not in index:
                                lignes_v.append("v %.6f %.6f %.6f" % (x, y, z))
                                lignes_vt.append("vt %.6f %.6f" % (u, 1.0 - v))
                                index[cle] = len(lignes_v)
                            coins.append(index[cle])
                        if len(set(coins)) == 3:
                            cle_f = (appartenance.get(en["offset"], 0), quart, mat)
                            faces.setdefault(cle_f, []).append(coins)

    chemin = dossier / ("%s.obj" % nom)
    mtl = "%s.mtl" % nom
    with open(chemin, "w", encoding="ascii", newline=NL) as f:
        f.write("# %s, entree MDL %d de MDL_DAT.AFS%s" % (nom, indice_mdl, NL))
        f.write("# geometrie lue exactement : %d partie(s)%s" % (len(parts), NL))
        if anneau:
            f.write("# --anneau : %d partie(s) jetee(s), emetteurs repliques "
                    "sur 4 quarts (CHOIX, pas une lecture)%s" % (jetees, NL))
        f.write("mtllib %s%s" % (mtl, NL))
        f.write(NL.join(lignes_v) + NL)
        f.write(NL.join(lignes_vt) + NL)
        nf = 0
        courant = None
        for cle in sorted(faces):
            ig, quart, mat = cle
            etiquette = "%s_grp%02d" % (nom, ig) + ("_q%d" % quart if quart else "")
            if etiquette != courant:
                f.write("g %s%s" % (etiquette, NL))
                courant = etiquette
            f.write("usemtl %s%s" % (mat, NL))
            for coins in faces[cle]:
                f.write("f " + " ".join("%d/%d" % (i, i) for i in coins) + NL)
                nf += 1

    with open(dossier / mtl, "w", encoding="ascii", newline=NL) as f:
        f.write("# le suffixe du nom porte le mode d'adressage lu dans le TSP :%s" % NL)
        f.write("#   _mir  repetition en MIROIR (bits Flip UV du PowerVR2)%s" % NL)
        f.write("#   _cla  bords tenus (Clamp UV)%s" % NL)
        f.write("# importer_blender.py le pose sur le noeud d'image.%s%s" % (NL, NL))
        for mat in sorted({m for _, _, m in faces}):
            idx = int(mat[3:5])
            f.write("newmtl %s%s" % (mat, NL))
            f.write("Kd 1 1 1%s" % NL)
            if idx < len(noms_tex):
                nom_png, transp = noms_tex[idx]
                f.write("map_Kd %s%s" % (nom_png, NL))
                if transp:
                    f.write("map_d %s%s" % (nom_png, NL))
            f.write(NL)

    print("%-12s MDL %2d : %d partie(s), %d sommet(s), %d face(s)%s"
          % (nom, indice_mdl, len(parts), len(lignes_v), nf,
             "  (--anneau : %d jetee(s))" % jetees if anneau else ""))
    print("             %s" % chemin)
    return chemin


def main(args):
    avec = "--sans-texture" not in args
    anneau = "--anneau" in args
    tous = "--tous" in args
    positionnels = [a for a in args if not a.startswith("--")]
    base = ICI / "export_decor"
    if tous:
        cibles = [(n, m) for n, m, _ in DECORS]
    elif positionnels:
        a = positionnels[0]
        if a in PAR_NOM:
            cibles = [(a, PAR_NOM[a][0])]
        else:
            i = int(a, 0)
            cibles = [(PAR_MDL.get(i, ("MDL%02d" % i,))[0], i)]
    else:
        raise SystemExit(__doc__)
    for nom, mdl in cibles:
        ecris(base / nom, nom, mdl, avec, anneau)


if __name__ == "__main__":
    main(sys.argv[1:])
