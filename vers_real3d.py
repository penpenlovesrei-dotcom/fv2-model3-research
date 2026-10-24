"""Convertit un decor Dreamcast au format Real3D du Model 3.

Les deux formats decrivent la meme chose autrement :

                      Dreamcast (PowerVR2)        Model 3 (Real3D)
    groupement        ruban de triangles          polygones independants
    sommet            32 octets, flottants        4 mots, virgule fixe
    position          3 x float32                 3 x 24 bits, 13.11
    normale           3 x float32 unitaires       3 octets, (2b+1)/255
    coordonnees       2 x float32, 0 a 1          2 x 16 bits, en 1/8 texel
    etat              mots TA pre-cuits           7 mots d'en-tete par polygone

**L'ECHELLE EST LA MEME**, ce qui evite le piege principal. Mesure : sur les
17 champs de camera de l'enregistrement de `TEST`, 12 sont identiques au bit
pres entre les deux versions (5,0 ; 3,0 ; 0,3 ; 1,0 ; 0,8 ; 0,00408). Seul le
recul differe, 2,70 contre 2,80. Aucune mise a l'echelle n'est donc appliquee,
et ce script n'en propose pas.

**LA VIRGULE FIXE EST DU 13.11, PAS DU 17.7.** `r3d_scene.cpp` :

    vertex_scale = board.stepping > 0x10 ? 1.0f / 2048.0f : 1.0f / 128.0f;

Fighting Vipers 2 est Step 2.0, donc 2048 : portee +-4096 unites, resolution
1/2048. Le commentaire d'en-tete du fichier decrit le cas Step 1.0 ; s'y fier
donnerait un decor seize fois trop grand.

**LES RUBANS DEVIENNENT DES POLYGONES PARTAGEANT LEURS SOMMETS.** Le mot 0 de
l'en-tete porte en bits 0-3 les sommets repris du polygone precedent. Un ruban
se traduit donc : premier triangle complet (7 + 12 mots), puis un seul sommet
par triangle (7 + 4 mots), en reprenant les sommets 1 et 2 -- masque 0b0110.
C'est exactement la continuite du ruban, et ca divise le volume par deux.

Quand la suite se rompt (un triangle degenere ecarte), le masque retombe a 0 et
le triangle repart avec ses trois sommets.

**CE QUI N'EST PAS FAIT ET QU'IL FAUT SAVOIR.** Les textures sont placees dans
une planche et converties en texels 16 bits, mais les **niveaux de detail ne
sont pas generes** : seul le niveau 0 est ecrit. Et la planche est ecrite a
part -- ce script ne touche a aucune ROM, il produit des octets.

Usage :
    py -3 vers_real3d.py TEST                 -> real3d/TEST/
    py -3 vers_real3d.py TEST --anneau        avec la replication des emetteurs
    py -3 vers_real3d.py TEST --anneau --cam identite    pour l'injection additive
    py -3 vers_real3d.py TEST --base 0x60000  adresse de depart en mots
"""

import math
import pathlib
import struct
import sys

ICI = pathlib.Path(__file__).parent
sys.path.insert(0, str(ICI))
import export_decor as E
import rubans_dc as R
import textures_dc as T

# Step 2.0 : voir r3d_scene.cpp
CAMERA = "camera"   # "camera" | "identite" | "permutation" (--cam)
ECHELLE_SOMMET = 2048.0        # 13.11
ECHELLE_NORMALE = 4194304.0    # 2.22
ECHELLE_UV = 8.0               # les coordonnees sont en 1/8 de texel

# LES MORCEAUX D'UNE PAROI QUI CASSE : quel groupe porte quel identifiant
# d'objet. Le dessin du jeu lit l'identifiant en `+0xE` de chaque entree de
# morceau et va chercher `[0x8C1C03EC + 4 + id*4]` ; les quatre qui dessinent
# quelque chose tombent sur les quatre premiers groupes de l'entree MDL. Les
# autres identifiants sont des terminateurs.
MORCEAUX = {0: 5, 1: 6, 2: 7, 3: 8}

# Formats de texture du Model 3, d'apres l'en-tete de r3d_raster.cpp :
# 0 RGB5 plus un bit de transparence, 7 RGBA4.
FORMAT_RGB5 = 0
FORMAT_RGBA4 = 7

PLANCHE_L, PLANCHE_H = 2048, 1024


def float16(v):
    """Le flottant 16 bits du Real3D, tel que le decode r3d_scene.cpp."""
    a = (v << 15) & 0xFFFFFFFF
    e = (a & 0x7E000000) >> 25
    e += 127 if e <= 31 else 127 - 64
    bits = (a & 0x80000000) | (e << 23) | ((a & 0x1FFFFFF) >> 2)
    return struct.unpack("<f", struct.pack("<I", bits))[0]


def vers_float16(f):
    """L'inverse. Verifie contre le decodeur : 0,2051 rend 0xF690, qui est
    exactement la valeur lue dans les noeuds du jeu."""
    if f <= 0:
        return 0
    bits = struct.unpack("<I", struct.pack("<f", float(f)))[0]
    E, m = (bits >> 23) & 0xFF, bits & 0x7FFFFF
    if E >= 127:
        e = E - 127
    elif E >= 95:
        e = E - 63
    else:
        return 0
    if e > 63:
        e, m = 63, 0x7FFFFF
    return ((e & 0x3F) << 10) | ((m >> 13) & 0x3FF)


def noeud(enfant_mots, frere_mots, rayon, dernier):
    """Les dix mots d'un noeud de culling, pour le Step 2.0.

    `node_shift = board.stepping > 0x10 ? 2 : 0` : un noeud fait DIX mots sur
    Step 2.0, pas huit. Les deux mots supplementaires sont en 1 et 2, et le
    reste glisse d'autant.

    La forme est celle que le jeu emploie, relevee dans la RAM de culling
    d'une sauvegarde d'etat : mot 0 a `0x12`, soit le type 2 plus le bit 4 qui
    met une TRANSLATION dans les mots 4 a 6 au lieu d'une matrice. La
    translation est nulle ici : la geometrie est deja en coordonnees du monde.

    Le rayon est donc compte depuis l'ORIGINE et non depuis le centre du
    groupe -- c'est conservateur, pas optimal, mais juste.
    """
    n = [0] * 10
    n[0] = 0x12
    n[7] = (enfant_mots & 0xFFFFFF) | (1 << 24)   # bits 24-26 = 1 : un modele
    n[8] = 0x01000000 if dernier else (frere_mots & 0xFFFFFF)
    r = vers_float16(rayon)
    n[9] = (r << 16) | r
    return n


def matrices(recul=24.0, hauteur=4.0, pique=12.0):
    """La table de matrices : douze flottants chacune, translation en tete puis
    la 3x3 PAR RANGEES. `mult_matrix` de r3d_scene.cpp :

        m[0]=s[3] m[4]=s[4] m[8]=s[5]  m[12]=s[0]
        m[1]=s[6] m[5]=s[7] m[9]=s[8]  m[13]=s[1]
        m[2]=s[9] m[6]=s[10] m[10]=s[11] m[14]=s[2]

    Les deux premieres sont relevees dans la table du jeu (0x802A80) et non
    inventees : la 0 est la matrice de base que le viewport applique toujours,
    une permutation d'axes, et elle est reprise telle quelle. La 1 porte le
    recul de camera : le jeu y met (0, -0,6, -3,1), mais ce recul-la cadre un
    ring de rayon 1,3 et pas un decor de rayon 10, donc on le recalcule.
    """
    m0 = [0.0, 0.0, 0.0,
          0.0, 0.0, -1.0,
          1.0, 0.0, 0.0,
          0.0, -1.0, 0.0]
    if CAMERA == "identite":
        # Pour l'injection ADDITIVE : on ne veut plus de camera a nous. Avec la
        # matrice 1 a l'identite, les modeles sortent en coordonnees de MONDE,
        # et c'est le port qui les compose avec la matrice de camera du jeu
        # (`Viewport::root`) pour les poser dans sa scene.
        return m0 + [0.0, 0.0, 0.0,
                     1.0, 0.0, 0.0,
                     0.0, 1.0, 0.0,
                     0.0, 0.0, 1.0]
    if CAMERA == "permutation":
        # La meme chose, mais en passant par la permutation d'axes que le
        # viewport du jeu applique toujours : a essayer si le decor arrive
        # couche.
        return m0 + m0
    return m0 + matrice_camera(recul, hauteur, pique)


def matrice_camera(recul, hauteur, pique_deg):
    """La matrice 1 : ou se tient la camera, et de combien elle pique.

    Le jeu y met (0, -0,6, -3,1) -- un recul de 3,1 pour un ring de rayon 1,3.
    Le decor d'entrainement fait pres de 10 unites de rayon, et le champ
    horizontal vaut 45 degres (0,382683 = sin 22,5), donc il faut reculer de
    rayon / tan(22,5) = rayon / 0,4142 pour le cadrer entier.

    Le pique est une rotation autour de X, posee dans la 3x3 par rangees.
    """
    a = math.radians(pique_deg)
    c, s = math.cos(a), math.sin(a)
    return [0.0, -hauteur, -recul,
            1.0, 0.0, 0.0,
            0.0, c, -s,
            0.0, s, c]


def table_lod():
    """Quatre couples (taille de suppression, facteur de melange), releves
    dans la table du jeu. Le dernier couple a une taille nulle, donc
    `lod_scale >= lod_del(3)` passe toujours et rien n'est supprime."""
    return [0.05, 1000.0, 0.025, 1000.0, 0.015, 10000.0, 0.0, 100000.0]


def couleur_sommet(b, off):
    """Pour une partie a ColType 1 : (normale, ombre) d'un sommet.

    IL N'Y A PAS DE SOURCE LUMINEUSE POUR CES PARTIES. Le PCW de l'en-tete
    (+0x00) porte le ColType en bits 4-5, et il partage l'archive sans une
    exception sur 374 016 sommets :

        ColType 1  (PCW&0xFF = 0x1c, 0x1d, 0x9c)   10 875 sommets
            +0x0C  normale empaquetee, 3 octets signes /127, 4e octet nul
            +0x10  couleur de base    ARGB8888
            +0x14  couleur d'offset   ARGB8888, toujours EGALE a la precedente
        ColType 2 et 3  (0x2c, 0x2d, 0xac, 0x3c, 0x3d, 0xbc)
            +0x0C  normale, trois flottants, unitaire a 99,99 %

    Mesure : 0,00 % de normales unitaires en ColType 1 contre 100,00 % de
    « deux ARGB egaux », et l'inverse exact en ColType 2 et 3. La couleur est
    donc PEINTE dans le sommet : l'ombre du sol est dans la donnee, pas
    calculee. Alpha vaut 255 partout, 95,12 % des couleurs sont exactement
    neutres (R = G = B) et 97,5 % le sont a huit niveaux pres -- un scalaire
    les porte sans perte visible, ce que demande le Model 3.

    CE QUI ETAIT FAUX AVANT. On prenait pour ambiante le dernier triplet du
    bloc de neuf flottants en +0x28. Ce bloc est `alpha | Face Color ARGB |
    Face Offset Color ARGB`, et les deux couleurs de face ne servent QU'AUX
    ColType 2 et 3 -- en ColType 1 elles sont mortes, le sommet les remplace.
    Le sol porte 1,5/1,6/1,63 : de la donnee morte, au-dessus de 1, qui saturait
    tout et rendait le sol blanc.
    """
    bx, by, bz, _ = struct.unpack_from("<4b", b, off + 0x0C)
    c = struct.unpack_from("<I", b, off + 0x10)[0]
    r, v, bl = (c >> 16) & 255, (c >> 8) & 255, c & 255
    return (bx / 127.0, by / 127.0, bz / 127.0), (r * 299 + v * 587 + bl * 114) // 1000


def face_color(b, en):
    """La Face Color d'une partie, en octets -- utile aux ColType 2 et 3.

    Les neuf flottants de +0x28 : alpha, puis deux quadruplets ARGB. Le second
    a toujours un alpha nul, c'est la couleur d'OFFSET ; le premier est la
    Face Color. En ColType 2 et 3 le sommet ne porte qu'une intensite et c'est
    elle que la machine module -- mais cette intensite, la Dreamcast la calcule
    au vol depuis la normale, et le vecteur de lumiere vit en RAM (aucune
    constante unitaire n'est chargee pres d'un FIPR dans tout l'executable).
    Faute de l'avoir, on rend ces parties A PLAT a leur Face Color.
    """
    f = struct.unpack_from("<9f", b, en["offset"] + 0x28)
    return tuple(max(0, min(255, int(round(x * 255.0)))) for x in f[2:5])


def viewport(premier_noeud, base_mat, base_lod, ambiante=0.0,
             largeur=495.75, hauteur=384.0):
    """Les 0x28 mots d'un viewport, copies de celui que le jeu pose en
    0x800000 -- frustum symetrique a 45 degres (0,382683 = sin 22,5), plein
    ecran, lumiere en face, pas de brouillard.

    Seuls trois mots changent : l'enfant, la table de matrices et celle des
    niveaux de detail. Le viewport suivant est coupe (0x01000000) pour que la
    scene ne contienne que celle-ci.
    """
    v = [0] * 0x28
    v[0x00] = 0x10                       # priorite 2, pas desactive
    v[0x01] = 0x01000000                 # pas de viewport suivant
    v[0x02] = premier_noeud & 0xFFFFFF   # bits 24-26 a 0 : un noeud de culling
    v[0x03] = _f(423.362457)             # cota
    v[0x04], v[0x05], v[0x06] = _f(1.0), _f(-0.0), _f(0.0)
    v[0x07] = _f(1.0)                    # intensite du soleil
    v[0x08], v[0x09] = _f(1.207107), _f(1.559180)   # cv, cw
    v[0x0A], v[0x0B] = _f(0.5), _f(0.5)             # io, jo
    for i, c in enumerate((0.382683, 0.923880, 0.305386, 0.952229,
                           0.382683, -0.923880, 0.305386, -0.952229)):
        v[0x0C + i] = _f(c)
    v[0x14] = (int(hauteur * 4) << 16) | int(largeur * 4)
    v[0x16] = base_mat & 0xFFFFFF
    v[0x17] = base_lod & 0xFFFFFF
    v[0x1A] = 0                          # coin haut gauche
    v[0x1D] = v[0x1E] = 0x00100640
    v[0x1F], v[0x21] = _f(0.125), _f(8.0)
    # AMBIANTE NULLE, SOLEIL A UN. Le rendu calcule
    #     li = soleil * intensite + ambiante
    # et, sur un polygone a ombrage fixe, `soleil` est l'octet du sommet. Avec
    # 1 et 0 on obtient donc li = octet / 255 exactement : le gris peint dans
    # la donnee Dreamcast arrive a l'ecran sans rien y ajouter. Toute ambiante
    # non nulle ECLAIRCIRAIT le sol par-dessus sa propre ombre.
    amb = max(0, min(255, int(round(ambiante * 255.0))))
    v[0x24] = amb << 8                   # ambiante, bits 8-15
    v[0x25] = 0                          # pas de brouillard
    return v


def _f(x):
    return struct.unpack("<I", struct.pack("<f", float(x)))[0]


def racine(enfant_noeud, matrice=1):
    """Le noeud racine : il applique la matrice de camera et donne la chaine.

    Forme relevee sur le noeud que le jeu pose en 0x800030 : type 1, matrice 1
    dans le mot 3, rayons satures. L'enfant est ici un NOEUD DE CULLING
    (bits 24-26 a 0) et non une liste de pointeurs, ce qui revient au meme et
    evite une indirection.
    """
    n = [0] * 10
    n[0] = 0x00000001
    n[3] = matrice & 0xFFF
    n[7] = enfant_noeud & 0xFFFFFF
    n[8] = 0x01000000
    n[9] = 0x7FFF7FFF
    return n


def fixe24(valeur, echelle):
    """Un mot dont les 24 bits de poids fort portent `valeur * echelle`."""
    v = int(round(valeur * echelle))
    v = max(-(1 << 23), min((1 << 23) - 1, v))
    return (v << 8) & 0xFFFFFF00


def octet_normale(n):
    """L'inverse de byte_to_float : (2b + 1) / 255."""
    b = int(round((n * 255.0 - 1.0) / 2.0))
    return max(-128, min(127, b)) & 0xFF


def code_taille(px):
    """La taille se code n avec 32 << n, et le rendu rabat n >= 6 sur 32."""
    n = 0
    while (32 << n) < px and n < 5:
        n += 1
    return n


# ------------------------------------------------------------ les textures

# Les deux tables du rendu : le niveau n vit a (MIP_X[n], MIP_Y[n]) dans la
# planche, et la place de la texture y est decalee de n vers la droite.
MIP_X = (0, 1024, 1536, 1792, 1920, 1984, 2016, 2032, 2040, 2044, 2046, 2047)
MIP_Y = (0, 512, 768, 896, 960, 992, 1008, 1016, 1020, 1022, 1023)


def texel(r, g, b, a, fmt):
    if fmt == FORMAT_RGBA4:
        return ((r >> 4) << 12) | ((g >> 4) << 8) | ((b >> 4) << 4) | (a >> 4)
    return (0 if a < 128 else 0x8000) | ((r >> 3) << 10) | ((g >> 3) << 5) | (b >> 3)


def reduit(pix, w, h):
    """Un niveau de moitie, par moyenne de quatre texels."""
    nw, nh = max(1, w // 2), max(1, h // 2)
    out = []
    for y in range(nh):
        for x in range(nw):
            q = [pix[(2 * y + dy) * w + (2 * x + dx)]
                 for dy in (0, 1) for dx in (0, 1)
                 if (2 * y + dy) < h and (2 * x + dx) < w]
            out.append(tuple(sum(c[k] for c in q) // len(q) for k in range(4)))
    return out, nw, nh


def planche(indice_mdl):
    """Place les textures de l'entree dans une planche et les convertit.

    Rend (liste de placements, planche 2048x1024 en texels 16 bits). Le rangeur
    est un simple etagere : les textures sont posees de gauche a droite, et on
    descend d'une rangee quand la largeur est pleine. Les positions sont en
    multiples de 32 parce que l'en-tete ne sait pas dire autre chose.
    """
    tex, k, liste = T.textures_de_lentree(indice_mdl)
    if k is None:
        return [], None
    to = T.afs("TEX_DAT.AFS")[1][k][0]
    sheet = bytearray(PLANCHE_L * PLANCHE_H * 2)
    places = []
    x = y = rangee = 0
    for i, d in enumerate(liste):
        w, h = d["w"], d["h"]
        if x + w > PLANCHE_L:
            x = 0
            y += rangee
            rangee = 0
        n = T.taille_stockee(w, h, d["stockage"])
        brut = tex[to + d["off"]: to + d["off"] + n]
        pix = T.decode(brut, d) if len(brut) == n else None
        transparente = bool(pix) and sum(1 for q in pix if q[3] < 255) * 100 > len(pix)
        fmt = FORMAT_RGBA4 if transparente else FORMAT_RGB5
        if pix and y + h <= PLANCHE_H:
            # Le niveau 0, puis TOUS LES NIVEAUX DE DETAIL. Le rendu les
            # echantillonne -- `lod = -log2(wi * wi * a[10])`, borne par
            # `floor(log2(min(w,h))) - 1` -- et une planche qui n'a que le
            # niveau 0 rend du vide des que la surface s'eloigne. C'etait la
            # cause du bariolage a l'ecran.
            niveaux = max(0, int(math.log2(min(w, h))) - 1)
            cur, cw, ch = pix, w, h
            for n in range(niveaux + 1):
                if n:
                    cur, cw, ch = reduit(cur, cw, ch)
                ox, oy = MIP_X[n] + (x >> n), MIP_Y[n] + (y >> n)
                if ox + cw > PLANCHE_L or oy + ch > PLANCHE_H:
                    break
                for py in range(ch):
                    base = ((oy + py) * PLANCHE_L + ox) * 2
                    for px in range(cw):
                        t = texel(cur[py * cw + px][0], cur[py * cw + px][1],
                                  cur[py * cw + px][2], cur[py * cw + px][3], fmt)
                        sheet[base + px * 2] = t & 0xFF
                        sheet[base + px * 2 + 1] = t >> 8
        places.append({"i": i, "x": x, "y": y, "w": w, "h": h,
                       "format": fmt, "page": 0, "transparente": transparente})
        x += w
        rangee = max(rangee, h)
    return places, bytes(sheet)


# ----------------------------------------------------------- la conversion

# L'INTENSITE DE BROUILLARD, bits 11-15 du mot 6. Le rendu en fait
# `fog_intensity = ((h[6] >> 11) & 0x1F) / 16`, donc 16 vaut 1,0 : brouillard
# plein. Sans ces bits, AUCUN brouillard ne s'applique, meme si le viewport en
# porte un -- et ils etaient a zero sur les 3840 en-etes de TEST.
#
# Plein, parce que la Dreamcast fogge tout le decor : la table de 128 entrees
# du PowerVR2 part de 255 et descend de 6,4 par pas jusqu'a zero au 40e, et les
# 40 entrees non nulles relevees dans la sauvegarde couvrent exactement cette
# rampe. La couleur visee est FOG_COL_RAM = 0x00101010.
BROUILLARD = 16


# LA BASE DE LOD. Le mot 5 porte sur 24 bits la base dont le rendu tire le
# niveau de mip : `niveau = -log2(base / distance^2)`, donc une base GRANDE
# garde les niveaux nets. On la met au maximum, et ce n'est pas un reglage au
# juge : les SEPT textures de TEST sont stockees en VQ SANS mipmaps -- 6144
# octets pour une 128x128, soit 2048 (livre de codes) + 128*128/4 pile, la
# forme mipmappee en demanderait 7509. La Dreamcast echantillonne donc
# toujours le niveau 0, a toute distance. Toute selection de niveau que nous
# faisons est une perte par rapport a elle, et c'est ce qui rendait le
# cylindre plus flou que sur console.
#
# On garde malgre tout la chaine de mips dans la planche : une planche qui n'a
# que le niveau 0 rend du vide des que la surface s'eloigne (voir planche()),
# bug deja corrige une fois. On ecrit les niveaux, on ne les choisit plus.
#
# 0xFFFFFF n'est pas une valeur inventee : elle apparait dans la VROM de la
# borne elle-meme, dont la distribution de ce champ va de 7 a 0xFFFFFF
# (mediane 1743, 3e quartile 6543, sur 484839 polygones releves).
def entete(place, normale, dernier, miroir_u, miroir_v, lod=0xFFFFFF,
           ombrage_fixe=False, couleur=None):
    """Les sept mots d'un polygone.

    DEUX REGIMES, selon le ColType de la partie Dreamcast d'origine.

    `ombrage_fixe` (ColType 1) : le Model 3 a exactement le pendant du sommet
    peint. On pose le bit 5 du mot 1 et on EFFACE le bit 3, car le rendu lit
    `fixed_shading = (h[1] & 0x20) && !smooth_shading` ; on pose aussi le bit 7
    du mot 0, qui fait lire l'octet d'ombre NON SIGNE (`(d[0] & 0xFF) / 255`)
    au lieu de signe. Ce meme bit 7 allume le speculaire, mais son intensite
    est dans les bits 26-31 du mot 0, laisses nuls : il n'ajoute rien.

    Sinon (ColType 2 et 3) : on pose le bit 16 du mot 6, « pas d'eclairage »,
    et la couleur du polygone porte la Face Color. Faute du vecteur de lumiere
    de la Dreamcast, mieux vaut un a-plat juste qu'un ombrage invente.
    """
    nx, ny, nz = normale
    h = [0] * 7
    h[0] = 0                                   # le masque est pose par l'appelant
    h[1] = fixe24(nx, ECHELLE_NORMALE) | 0x02  # bit 1 : couleur dans le mot 4
    if ombrage_fixe:
        h[0] |= 0x80                           # bit 7 : l'octet d'ombre est non signe
        h[1] |= 0x20                           # bit 5 : ombrage fixe (bit 3 efface)
    else:
        h[1] |= 0x08                           # bit 3 : normales par sommet
    h[1] |= 0x10                               # bit 4 : double face
    if dernier:
        h[1] |= 0x04                           # bit 2 : dernier polygone
    h[2] = fixe24(ny, ECHELLE_NORMALE)
    h[2] |= (1 if miroir_v else 0) | ((1 if miroir_u else 0) << 1)
    h[3] = fixe24(nz, ECHELLE_NORMALE)
    # La couleur du polygone occupe les bits 8-31 du mot 4 : le rendu la lit
    # en `h[4] >> 24, >> 16, >> 8`, les sept bits bas restant a l'adresse de
    # texture. Blanc par defaut, pour que la texture passe telle quelle.
    r, v_, bl = couleur if couleur else (255, 255, 255)
    col = ((r & 255) << 16 | (v_ & 255) << 8 | (bl & 255)) << 8
    h[6] = 1 << 10                             # texture
    if not ombrage_fixe:
        h[6] |= 1 << 16                        # bit 16 : pas d'eclairage
    if place is None:
        h[4] = col
        h[3] |= 0xC0                           # lissage U et V
        h[6] = (1 << 23) | (h[6] & (1 << 16))  # opaque, et le mot reste non nul
        h[6] |= BROUILLARD << 11
        return h
    xc, yc = place["x"] // 32, place["y"] // 32
    h[3] |= (code_taille(place["w"]) << 3) | code_taille(place["h"])
    h[3] |= 0xC0
    # L'adresse X tient sur SIX bits, et le rendu les recompose ainsi :
    #     m.x = 32 * (((h[4] & 0x1F) << 1) | ((h[5] >> 7) & 1))
    # Les cinq bits du mot 4 sont donc les POIDS FORTS et le bit 7 du mot 5 le
    # poids faible -- l'inverse de ce qu'on suppose en lisant le commentaire.
    h[4] = col | ((place["page"] & 1) << 6) | ((xc >> 1) & 0x1F)
    h[5] = ((lod & 0xFFFFFF) << 8) | (yc & 0x1F) | ((xc & 1) << 7)
    h[6] |= (place["format"] & 7) << 7
    if place["transparente"]:
        # LES BITS 0-2 SONT « TEXTURE ALPHA », et sans eux le rendu fait
        # `t.a = 1` : la texture est bien echantillonnee, mais son alpha est
        # jete, et les faisceaux sortent en barres rouges opaques. Le moteur
        # ne teste que leur non-nullite, pas leur valeur.
        # Mesure sur la planche : la texture du faisceau est en RGBA4 et
        # 65,6 % de ses texels ont un alpha nul, les autres 13, 14 ou 15 --
        # c'est un trait lumineux sur fond vide, il lui faut son alpha.
        h[6] |= 0x7                            # bits 0-2 : alpha de texture
        h[6] |= 1 << 31                        # test de contour
        h[6] |= 0x1F << 18                     # translucidite pleine
    else:
        h[6] |= 1 << 23                        # opaque
    h[6] |= BROUILLARD << 11
    return h


def sommet(x, y, z, nx, ny, nz, u, v, largeur, hauteur, ombre=None):
    """Les quatre mots d'un sommet.

    Les trois octets bas portent la normale -- sauf en ombrage fixe, ou le
    rendu ne lit QUE l'octet bas du premier mot, et comme l'ombre : les deux
    autres restent nuls pour ne rien promettre de faux.
    """
    d = [0, 0, 0, 0]
    if ombre is not None:
        d[0] = fixe24(x, ECHELLE_SOMMET) | (max(0, min(255, int(ombre))))
        d[1] = fixe24(y, ECHELLE_SOMMET)
        d[2] = fixe24(z, ECHELLE_SOMMET)
        cu = max(0, min(0xFFFF, int(round(u * largeur * ECHELLE_UV))))
        cv = max(0, min(0xFFFF, int(round(v * hauteur * ECHELLE_UV))))
        d[3] = (cu << 16) | cv
        return d
    d[0] = fixe24(x, ECHELLE_SOMMET) | octet_normale(nx)
    d[1] = fixe24(y, ECHELLE_SOMMET) | octet_normale(ny)
    d[2] = fixe24(z, ECHELLE_SOMMET) | octet_normale(nz)
    cu = max(0, min(0xFFFF, int(round(u * largeur * ECHELLE_UV))))
    cv = max(0, min(0xFFFF, int(round(v * hauteur * ECHELLE_UV))))
    d[3] = (cu << 16) | cv
    return d


def normale_de_face(p):
    ax, ay, az = (p[1][k] - p[0][k] for k in range(3))
    bx, by, bz = (p[2][k] - p[0][k] for k in range(3))
    nx, ny, nz = ay * bz - az * by, az * bx - ax * bz, ax * by - ay * bx
    n = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / n, ny / n, nz / n) if n > 1e-9 else (0.0, 1.0, 0.0)


def convertit(nom, indice_mdl, anneau=False):
    """Rend (mots, places, bilan)."""
    b, parts = R.entree(indice_mdl)
    places, sheet = planche(indice_mdl)
    grs = R.groupes(b, parts)
    hauteurs = R.__dict__ and (E.hauteurs_du_cluster_externe(b, parts) if anneau else set())

    mots = []
    triangles = []          # (place, miroir_u, miroir_v, [(pos, normale, u, v) x3])
    for gi, g in enumerate(grs):
        for en, rub, som in g["parties"]:
            mobile = en["index_texture"] in E.TEX_EMETTEUR + E.TEX_FAISCEAU
            # LES GROUPES 0 A 3 SONT LES MORCEAUX DE PAROI, et le filtre du ring
            # les ecartait. Lus le 23 octobre 2026 dans la RAM Dreamcast : la
            # table d'objets `0x8C1C03EC` est consultee par le dessin en
            # `[table + 4 + id*4]`, et les enfants des identifiants 5, 6, 7 et 8
            # tombent aux offsets 0, 0x23D0, 0x47A0 et 0x6B70 de l'entree MDL --
            # soit, a l'en-tete de 0x18 pres, les groupes 0, 1, 2 et 3. Les
            # identifiants 2, 3 et 9 sont des terminateurs : ils ne dessinent
            # rien, et `9` est le plus frequent dans la liste de TEST.
            #
            # Leurs tetes sont dispersees et leurs rubans font mille unites : ce
            # n'est pas une erreur. Chaque morceau porte sa propre matrice 3x4
            # (borne : `0x00581A1C + i*0x1B4 + 0xD4`), donc son decalage vit
            # dans son repere local, exactement comme le materiel le pose.
            if anneau and gi not in MORCEAUX and not E.garde(b, en, hauteurs):
                continue
            place = places[en["index_texture"]] if en["index_texture"] < len(places) else None
            # ColType 1 : le sommet porte sa couleur, il n'y a rien a eclairer.
            # ColType 2 et 3 : le sommet porte une normale et la Dreamcast en
            # tire une intensite au vol -- voir couleur_sommet() et face_color().
            peinte = en["coltype"] == 1
            fcol = None if peinte else face_color(b, en)
            flip = (en["tsp"] >> 17) & 3
            mu, mv = bool(flip & 2), bool(flip & 1)
            # Le champ de coordonnee est NON SIGNE sur 16 bits, or les UV
            # de la Dreamcast descendent sous zero -- le cylindre lointain va
            # de -6 a 0 en v. On decale donc la partie entiere d'un nombre
            # PAIR de tuiles : la repetition en miroir a pour periode deux
            # tuiles, donc un decalage pair laisse le motif identique. C'est
            # pour ca qu'on ne decoupe rien ici, contrairement a l'export OBJ :
            # le Real3D sait mirrorer tout seul (bits 0-1 du mot 2).
            us = [v[3] for v in som.values()] or [0.0]
            vs = [v[4] for v in som.values()] or [0.0]
            du = 2 * math.ceil(max(0.0, -min(us)) / 2.0)
            dv = 2 * math.ceil(max(0.0, -min(vs)) / 2.0)
            # La replication aux quatre quadrants est le traitement du RING : ses
            # emetteurs et ses faisceaux ne sont decrits qu'une fois et le jeu les
            # pose aux quatre cotes. Elle ne vaut pas pour les MORCEAUX de paroi,
            # que le jeu place lui-meme par la matrice 3x4 de chaque entree --
            # les repliquer en donnerait seize au lieu de quatre.
            quarts = (0, 1, 2, 3) if (anneau and mobile and gi not in MORCEAUX) else (0,)
            for quart in quarts:
                for code, suite in rub:
                    # On marche sur la SUITE du ruban, pas sur R.triangles() :
                    # celui-ci inverse l'ordre un triangle sur deux pour le sens
                    # d'enroulement, ce qui rompt la continuite dont depend le
                    # partage de sommets. Le masque du Real3D reprend les
                    # sommets dans l'ordre croissant, donc il veut l'ordre
                    # naturel du ruban. Le sens d'enroulement ne se perd pas
                    # pour autant : le polygone est marque double face et sa
                    # normale est posee explicitement.
                    for i in range(len(suite) - 2):
                        tri = (suite[i], suite[i + 1], suite[i + 2])
                        if len(set(tri)) != 3:
                            continue
                        coins = []
                        for off in tri:
                            x, y, z, u, v = som[off]
                            rx, rz = E.tourne(x, z, quart)
                            if peinte:
                                # Ces douze octets ne sont pas une normale
                                # flottante : trois octets signes puis deux
                                # ARGB8888 egaux. L'ancien lecteur les lisait
                                # en flottants, obtenait NaN, et jetait la
                                # couleur en la remplacant par un +Y -- c'est
                                # pour ca que le sol arrivait blanc.
                                (nx, ny, nz), ombre = couleur_sommet(b, off)
                                nx, nz = E.tourne(nx, nz, quart)
                            else:
                                nx, ny, nz = struct.unpack_from("<3f", b, off + 12)
                                ombre = None
                                n = nx * nx + ny * ny + nz * nz
                                if 0.98 <= n <= 1.02:
                                    nx, nz = E.tourne(nx, nz, quart)
                                else:
                                    nx, ny, nz = 0.0, 1.0, 0.0
                            coins.append(((rx, y, rz), (nx, ny, nz),
                                          u + du, v + dv, ombre))
                        triangles.append((place, mu, mv, coins,
                                          (gi, quart), peinte, fcol))

    # UNE LISTE DE POLYGONES PAR GROUPE. Le groupe est l'objet du format
    # Dreamcast (voir rubans_dc.groupes) et devient ici l'unite que designe un
    # noeud de culling. Chaque liste finit par un mot nul : r3d_scene.cpp
    # s'arrete sur `h[6] == 0`.
    par_groupe = {}
    for t in triangles:
        par_groupe.setdefault(t[4], []).append(t)

    # QUEL MODELE EST LE CYLINDRE, et pourquoi on le designe ici.
    #
    # Mesure sur Dreamcast (voir le README) : la routine du decor d'entrainement
    # translate un seul objet de `(0, -hauteur, 0)`, et cet objet porte l'index
    # de texture 2 -- l'enveloppe. Le compteur monte de 1 par image et repasse a
    # 0 au-dela de 500, soit exactement la demi-hauteur du cylindre.
    #
    # La conversion est statique : elle ne peut pas animer. Elle NOMME donc le
    # modele, et le port applique la translation a chaque image. Les modeles
    # sortent dans l'ordre des cles triees, donc le rang d'une cle dans cet
    # ordre EST l'indice du modele.
    ordre = sorted(par_groupe)
    cylindre = [i for i, cle in enumerate(ordre)
                if any(t[0] and t[0]["i"] == 2 for t in par_groupe[cle])]

    mots = []
    listes = []             # (offset en mots depuis base_poly, rayon, nb triangles)
    partages = 0
    for cle in ordre:
        debut = len(mots)
        precedent = None
        lot = par_groupe[cle]
        rayon = 0.0
        for k, (place, mu, mv, coins, _c, peinte, fcol) in enumerate(lot):
            dernier = k == len(lot) - 1
            pos = [c[0] for c in coins]
            for p in pos:
                rayon = max(rayon, math.sqrt(p[0] * p[0] + p[1] * p[1] + p[2] * p[2]))
            sx = sum(c[1][0] for c in coins)
            sy = sum(c[1][1] for c in coins)
            sz = sum(c[1][2] for c in coins)
            ln = math.sqrt(sx * sx + sy * sy + sz * sz)
            nrm = (sx / ln, sy / ln, sz / ln) if ln > 1e-6 else normale_de_face(pos)
            h = entete(place, nrm, dernier, mu, mv,
                       ombrage_fixe=peinte, couleur=fcol)
            neufs = coins
            if precedent is not None and precedent[1] == coins[0] and precedent[2] == coins[1]:
                h[0] |= 0b0110
                neufs = coins[2:]
                partages += 1
            mots.extend(h)
            lw = place["w"] if place else 1
            lh = place["h"] if place else 1
            for (p, nrm_s, u, v, omb) in neufs:
                mots.extend(sommet(p[0], p[1], p[2], nrm_s[0], nrm_s[1], nrm_s[2],
                                   u, v, lw, lh, omb))
            precedent = coins
        # Pas de mot de bourrage : la liste finit sur le BIT 2 DU MOT 1 du
        # dernier polygone, que r3d_scene.cpp lit comme `if (h[1] & 4) break;`.
        # Le test sur `h[6] == 0` n'est qu'un garde-fou, et un unique mot nul
        # ne le declenche pas -- il serait relu comme un en-tete a cheval sur
        # la liste suivante, dont le mot 6 n'est pas nul.
        listes.append((debut, rayon, len(lot)))

    bilan = {"triangles": len(triangles), "partages": partages,
             "mots": len(mots), "octets": len(mots) * 4,
             "groupes": len(listes), "ambiante": 0.0,
             "peintes": sum(1 for t in triangles if t[5]),
             "eclairees": sum(1 for t in triangles if not t[5]),
             "cylindre": cylindre,
             # L'ordre des cles et la boite de chaque groupe, pour nommer les
             # morceaux de paroi au port (voir MORCEAUX et morceaux.txt).
             "ordre": ordre,
             "boites": {cle: (
                 min(c[0][0] for tr in lot for c in tr[3]),
                 max(c[0][0] for tr in lot for c in tr[3]),
                 min(c[0][1] for tr in lot for c in tr[3]),
                 max(c[0][1] for tr in lot for c in tr[3]),
                 min(c[0][2] for tr in lot for c in tr[3]),
                 max(c[0][2] for tr in lot for c in tr[3]))
                 for cle, lot in par_groupe.items() if lot}}
    return mots, listes, places, sheet, bilan, triangles


# ------------------------------------------------------------ verification

def relit(mots, places, depart=0):
    """Relit la liste comme le fait r3d_scene.cpp, pour la comparer a la source."""
    out = []
    prev = [None] * 4
    i = depart
    while i + 7 <= len(mots):
        h = mots[i:i + 7]
        if h[6] == 0:
            break
        i += 7
        quad = bool(h[0] & 0x40)
        compte = 4 if quad else 3
        echelle_uv = 1.0 if (h[1] & 0x40) else 1.0 / 8.0
        largeur = 32 << ((h[3] >> 3) & 7)
        hauteur = 32 << (h[3] & 7)
        v = []
        for k in range(4):
            if h[0] & (1 << k):
                v.append(prev[k])
        while len(v) < compte and i + 4 <= len(mots):
            d = mots[i:i + 4]
            i += 4
            p = tuple(_s24(w) / ECHELLE_SOMMET for w in d[:3])
            u = (d[3] >> 16) * echelle_uv / largeur
            vv = (d[3] & 0xFFFF) * echelle_uv / hauteur
            v.append((p, u, vv))
        if len(v) < compte:
            break
        out.append(v[:compte])
        prev = v[:compte] + [None] * (4 - compte)
        if h[1] & 4:        # bit 2 du mot 1 : dernier polygone de la liste
            break
    return out


def _s24(mot):
    v = (mot >> 8) & 0xFFFFFF
    return v - (1 << 24) if v & (1 << 23) else v


def scene(listes, base_poly, base_cull, base_hi, ambiante=0.0):
    """Assemble la scene entiere : viewport, matrices, LOD, racine, chaine.

    Deux memoires, deux bases. Les modeles vont en RAM de POLYGONES, les
    noeuds et la racine en RAM de CULLING BASSE, le viewport et les deux
    tables en RAM de CULLING HAUTE -- c'est la seule qui soit adressable en
    0x800000, et `viewport(0x800000)` est le point d'entree de la scene.
    """
    noeuds = [0] * 10
    noeuds[:] = racine(base_cull + 10)
    for i, (off, rayon, _n) in enumerate(listes):
        noeuds.extend(noeud(base_poly + off, base_cull + 10 * (i + 2),
                            rayon, i == len(listes) - 1))

    # LE RECUL SE CALCULE SUR LE DECOR UTILE, pas sur ce qui l'entoure. Le
    # decor d'entrainement se mesure ainsi, par groupe :
    #
    #     le sol (texture 0)                      rayon   4,78
    #     le dessous du sol (texture 5)           rayon  10,12
    #     emetteurs et faisceaux du ring          rayon   8,6 a 9,6
    #     QUATRE grappes d'emetteurs lointaines   rayon  ~1 020
    #     l'enveloppe (texture 2)                 rayon   1 000, y de -500 a 500
    #
    # Le lointain n'est donc pas UN groupe mais CINQ, et un percentile a 0,9
    # tombait dessus : la camera se posait a 2 470 unites, dehors et sous le
    # cylindre, et on ne voyait plus rien. Le lointain est a deux ordres de
    # grandeur -- on garde ce qui tient dans dix fois la mediane, ce qui separe
    # 10,12 de 1 000 sans rien regler a la main.
    rayons = sorted(r for _o, r, _n in listes)
    med = rayons[len(rayons) // 2] if rayons else 10.0
    proches = [r for r in rayons if r <= 10.0 * med] or rayons
    utile = max(proches) if proches else 10.0
    recul = max(6.0, utile / 0.4142)
    mat = matrices(recul=recul, hauteur=utile * 0.35, pique=14.0)
    lod = table_lod()
    adr_vp = base_hi
    adr_mat = base_hi + 0x28
    adr_lod = adr_mat + len(mat)
    hi = {}
    for i, m in enumerate(viewport(base_cull, 0x800000 + adr_mat,
                                   0x800000 + adr_lod, ambiante)):
        hi[adr_vp + i] = m
    for i, x in enumerate(mat):
        hi[adr_mat + i] = _f(x)
    for i, x in enumerate(lod):
        hi[adr_lod + i] = _f(x)
    return noeuds, hi, {"viewport": adr_vp, "matrices": adr_mat, "lod": adr_lod}


def parcourt(hi, adr_vp, noeuds, base_cull, mots, base_poly):
    """Marche la scene comme le ferait le moteur, et dit ce qu'elle atteint.

    C'est la preuve que la chaine tient : si un pointeur est faux, un genre
    mal pose ou un frere mal chaine, le compte de modeles atteints le dit.
    """
    def lire_cull(a):
        a &= 0xFFFFFF
        if 0x800000 <= a < 0x840000:
            return lambda i: hi.get((a & 0x3FFFF) + i, 0)
        if a < 0x100000:
            return lambda i: noeuds[a - base_cull + i] if 0 <= a - base_cull + i < len(noeuds) else 0
        return None
    v = lire_cull(0x800000 + adr_vp)
    if v is None:
        return {"erreur": "viewport illisible"}
    atteints = []
    if v(0) & 0x20:
        return {"erreur": "viewport desactive"}
    enfant = v(2)
    if ((enfant >> 24) & 5) != 0:
        return {"erreur": "l'enfant du viewport n'est pas un noeud de culling"}
    a = enfant & 0xFFFFFF
    vus = set()
    pile = [a]
    while pile:
        a = pile.pop()
        if a in vus or len(vus) > 4096:
            continue
        vus.add(a)
        n = lire_cull(a)
        if n is None:
            continue
        w0 = n(0)
        if (w0 & 3) == 0 or (w0 & 0x300) == 0x300:
            continue
        ch = n(7) & 0x7FFFFFF
        genre = (ch >> 24) & 5
        if genre == 1:
            atteints.append(ch & 0xFFFFFF)
        elif genre == 0 and (ch & 0xFFFFFF):
            pile.append(ch & 0xFFFFFF)
        fr = n(8) & 0x1FFFFFF
        if not (fr & 0x1000000) and fr:
            pile.append(fr)
    attendus = {base_poly + off for off, _r, _n in [(o, r, c) for o, r, c in
                [(x[0], x[1], x[2]) for x in []]]}
    return {"modeles": sorted(atteints), "noeuds": len(vus)}


def main(args):
    anneau = "--anneau" in args
    if "--cam" in args:
        globals()["CAMERA"] = args[args.index("--cam") + 1]
    pos = [a for a in args if not a.startswith("--")]
    if not pos:
        raise SystemExit(__doc__)
    nom = pos[0]
    mdl = E.PAR_NOM[nom][0] if nom in E.PAR_NOM else int(nom, 0)
    base_poly = 0x60000
    base_cull = 0x80000
    for drapeau, nom_var in (("--base-poly", "base_poly"), ("--base-cull", "base_cull")):
        if drapeau in args:
            v = int(args[args.index(drapeau) + 1], 0)
            if nom_var == "base_poly":
                base_poly = v
            else:
                base_cull = v
    mots, listes, places, sheet, bilan, triangles = convertit(nom, mdl, anneau)

    # LA CHAINE DE NOEUDS DE CULLING. Un noeud par groupe, chaines par le mot
    # frere ; le dernier porte 0x01000000, que r3d_scene.cpp lit comme
    # « pas de frere ». Les adresses sont ABSOLUES et en mots, dans deux
    # espaces distincts : culling() et model() lisent le meme nombre dans deux
    # memoires differentes.
    base_hi = 0x8000          # au-dessus du mot 0x4DF0 ou s'arrete le jeu
    ambiante = bilan["ambiante"]
    noeuds, hi, adr = scene(listes, base_poly, base_cull, base_hi, ambiante)

    dossier = ICI / "real3d" / nom
    dossier.mkdir(parents=True, exist_ok=True)
    brut = struct.pack("<%dI" % len(mots), *mots)
    (dossier / ("%s_polygones.bin" % nom)).write_bytes(brut)
    (dossier / ("%s_noeuds.bin" % nom)).write_bytes(
        struct.pack("<%dI" % len(noeuds), *noeuds))
    hi_max = max(hi) + 1
    bloc_hi = [hi.get(i, 0) for i in range(base_hi, hi_max)]
    (dossier / ("%s_culling_haut.bin" % nom)).write_bytes(
        struct.pack("<%dI" % len(bloc_hi), *bloc_hi))
    # Les memes, sous les noms fixes que lit l'injection de l'emulateur
    # (src/video/r3d_inject.h de fv2-recomp, variable VF3_SCENE).
    (dossier / "polygones.bin").write_bytes(brut)
    (dossier / "noeuds.bin").write_bytes(
        struct.pack("<%dI" % len(noeuds), *noeuds))
    (dossier / "culling_haut.bin").write_bytes(
        struct.pack("<%dI" % len(bloc_hi), *bloc_hi))
    if sheet:
        (dossier / "planche.bin").write_bytes(sheet)
    if sheet:
        (dossier / ("%s_planche.bin" % nom)).write_bytes(sheet)

    # CE QUI S'ANIME, pour le port. Une ligne par modele a bouger :
    #     <indice> <dx> <dy> <dz> <periode>
    # Le port translate le modele de (dx, dy, dz) * h, ou h monte de 1 par image
    # et repasse a 0 au-dela de la periode. Les valeurs viennent de la routine
    # Dreamcast 0x8C048878 : translation (0, -hauteur, 0), hauteur bornee a 500.
    # On designe le modele par SA TEXTURE, pas par son rang : rien ne garantit que
    # le rendu construise les modeles dans l'ordre de la conversion, et c'est pour
    # avoir suppose le contraire que le cylindre ne bougeait pas.
    lignes = ["# texX texY dx dy dz periode pas copies  (voir le README : l'animation du ring)"]
    for p in places:
        if p["i"] == 2 and bilan.get("cylindre"):
            # Le pas et le nombre de copies viennent de la table de constantes de
            # 0x8C048B84 : la routine d'origine dessine le meme objet a +-500, +-1000,
            # +-1500, +-2000 et +-2500, soit onze exemplaires espaces de 500.
            lignes.append("%d %d 0 -1 0 500 500 5" % (p["x"], p["y"]))
    (dossier / "anime.txt").write_text("\n".join(lignes) + "\n", encoding="ascii")

    # LES MORCEAUX DE PAROI, pour le port. Une ligne par modele de morceau :
    #     <identifiant> <xmin> <xmax> <ymin> <ymax> <zmin> <zmax>
    # Le jeu lit l'identifiant en +0xE de chaque entree de morceau et dessine
    # l'objet correspondant ; 9 est un terminateur et ne dessine rien. On
    # designe le modele par sa BOITE et non par son rang, pour la meme raison
    # que l'animation le designe par sa texture : rien ne garantit que le rendu
    # construise les modeles dans l'ordre de la conversion.
    lm = ["# id xmin xmax ymin ymax zmin zmax  (voir le README : la destruction des murs)"]
    for cle in bilan.get("ordre", []):
        gi = cle[0] if isinstance(cle, tuple) else cle
        if gi not in MORCEAUX:
            continue
        pts = bilan["boites"].get(cle)
        if not pts:
            continue
        lm.append("%d %.4f %.4f %.4f %.4f %.4f %.4f" % ((MORCEAUX[gi],) + pts))
    (dossier / "morceaux.txt").write_text("\n".join(lm) + "\n", encoding="ascii")

    print("%s : entree MDL %d%s" % (nom, mdl, "  (--anneau)" if anneau else ""))
    print("  %d triangle(s), dont %d reprenant deux sommets du precedent (%.1f %%)"
          % (bilan["triangles"], bilan["partages"],
             100.0 * bilan["partages"] / bilan["triangles"] if bilan["triangles"] else 0))
    print("  %d mots, %d octets  (%.2f Mio)"
          % (bilan["mots"], bilan["octets"], bilan["octets"] / 1048576))
    print("  sans le partage il en aurait fallu %d" % (bilan["triangles"] * 19 + 1))
    print()
    print("  %d groupe(s), %d noeud(s) de 10 mots (racine comprise) = %d octets"
          % (bilan["groupes"], len(noeuds) // 10, len(noeuds) * 4))
    print("     viewport en culling HAUT au mot %#x (adresse %#x)"
          % (adr["viewport"], 0x800000 + adr["viewport"]))
    print("     table de matrices au mot %#x, table de LOD au mot %#x"
          % (adr["matrices"], adr["lod"]))
    print("     polygones en RAM de polygones a partir du mot %#x" % base_poly)
    print("     noeuds en RAM de culling basse a partir du mot %#x" % base_cull)
    for i, (off, rayon, n) in enumerate(listes[:6]):
        print("     noeud %2d -> modele %#07x, %4d triangle(s), rayon %9.3f "
              "(code %04x, relu %9.3f)"
              % (i, base_poly + off, n, rayon, vers_float16(rayon),
                 float16(vers_float16(rayon))))
    if len(listes) > 6:
        print("     ... et %d autres" % (len(listes) - 6))
    print()
    print("  textures placees dans la planche :")
    for p in places:
        print("     %d : %4dx%-4d en (%4d, %4d)  format %d%s"
              % (p["i"], p["w"], p["h"], p["x"], p["y"], p["format"],
                 "  transparente" if p["transparente"] else ""))
    print()
    # LA PREUVE : on relit ses propres mots comme le fait le moteur, et on
    # compare a la source. Une erreur de virgule fixe, de masque de partage ou
    # d'echelle de coordonnees se voit ici et nulle part ailleurs.
    par_groupe = {}
    for t in triangles:
        par_groupe.setdefault(t[4], []).append(t)
    relu = []
    relus = 0
    pire_p = pire_uv = 0.0
    manques = 0
    for (debut, _r, _n), cle in zip(listes, sorted(par_groupe)):
        bloc = relit(mots, places, debut)
        relu.extend(bloc)
        relus += len(bloc)
        for src, dst in zip(par_groupe[cle], bloc):
            if dst is None or any(x is None for x in dst):
                manques += 1
                continue
            for (p0, _n2, u, v, _o), (p1, u1, v1) in zip(src[3], dst):
                for k in range(3):
                    pire_p = max(pire_p, abs(p0[k] - p1[k]))
                pire_uv = max(pire_uv, abs(u - u1), abs(v - v1))
    print("  verification par relecture : %d polygone(s) relus sur %d emis"
          % (relus, bilan["triangles"]))
    print("     ecart maximal sur une position : %.6f unite  (le pas de la"
          " virgule fixe 13.11 vaut %.6f)" % (pire_p, 1.0 / ECHELLE_SOMMET))
    print("     ecart maximal sur une coordonnee de texture : %.6f" % pire_uv)
    if manques:
        print("     %d polygone(s) non relus" % manques)
    # Un OBJ reconstruit a partir des mots RELUS, pas de la source : c'est le
    # bout en bout, Dreamcast -> Real3D -> relecture -> image.
    chemin_obj = dossier / ("%s_relu.obj" % nom)
    with open(chemin_obj, "w", encoding="ascii", newline=chr(10)) as f:
        f.write("# relu depuis %s_polygones.bin%s" % (nom, chr(10)))
        n = 0
        for poly in relu:
            if any(x is None for x in poly):
                continue
            for (pp, _u, _v) in poly:
                f.write("v %.6f %.6f %.6f%s" % (pp[0], pp[1], pp[2], chr(10)))
            n += len(poly)
            f.write("f %d %d %d%s" % (n - 2, n - 1, n, chr(10)))
    print("  %s" % chemin_obj)
    print()
    # LA PREUVE DE LA SCENE : on la marche comme le moteur, depuis le viewport.
    marche = parcourt(hi, adr["viewport"], noeuds, base_cull, mots, base_poly)
    attendus = sorted(base_poly + off for off, _r, _n in listes)
    if "erreur" in marche:
        print("  parcours de la scene : %s" % marche["erreur"])
    else:
        trouves = sorted(marche["modeles"])
        print("  parcours de la scene depuis le viewport : %d noeud(s) visite(s), "
              "%d modele(s) atteint(s) sur %d attendus%s"
              % (marche["noeuds"], len(trouves), len(attendus),
                 "  -- TOUS" if trouves == attendus else "  -- DIVERGENCE"))
    print()
    print("  %s" % (dossier / ("%s_polygones.bin" % nom)))
    return mots, places


if __name__ == "__main__":
    main(sys.argv[1:])
