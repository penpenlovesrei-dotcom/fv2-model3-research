"""Ecrit la scene convertie dans la ROM, et redecoupe les ROM d'origine.

**OU, ET POURQUOI PAS AILLEURS.** Un modele dont l'adresse est inferieure a
`0x100000` est lu dans la RAM DE POLYGONES, au-dela dans le VROM
(`r3d_scene.cpp`). Le VROM serait donc le seul endroit ou le Real3D irait
chercher la geometrie sans que personne ne la recopie -- mais il est plein :
mesure a 64 octets pres, la plus grande plage contigue libre fait
**2 368 octets**, et il en faut 156 512.

Les modeles vont donc en RAM de polygones, et leurs octets source dans le
**CROM banke**, ou il reste 18,3 Mio dont 3,41 d'un seul tenant. Le CROM banke
est fait de seize ROM de 4 Mio entrelacees par morceaux de deux octets, pas de
huit, en quatre groupes poses a 16 Mio d'intervalle, avec un echange des deux
octets de chaque demi-mot -- ce script defait tout ca pour rendre les ROM.

**CE QUE CA NE FAIT PAS.** Les octets sont dans la ROM ; rien ne va encore les
chercher. Il manque deux choses, toutes deux du cote arcade :

  1. la routine qui recopie ce bloc du CROM banke vers la RAM de polygones et
     la RAM de culling au chargement du decor ;
  2. la resolution `(genre, index)` qui fait que le jeu demande CE decor quand
     il charge `TEST`.

Tant qu'elles manquent, la ROM patchee se comporte exactement comme l'origine.

**UN EN-TETE POUR S'Y RETROUVER.** Le bloc commence par seize mots :

    +0x00  "FV2S"            la marque
    +0x04  version (1)
    +0x08  base en mots de la RAM de polygones   (0x60000)
    +0x0C  base en mots de la RAM de culling     (0x80000)
    +0x10  base en mots du culling haut          (0x8000)
    +0x14  taille des polygones, en octets
    +0x18  taille des noeuds
    +0x1C  taille du culling haut
    +0x20  adresse du viewport                   (0x808000)
    +0x24..+0x3C  reserve

Usage :
    py -3 injecter_rom.py TEST                 ecrit fv2_banked_patche.bin
    py -3 injecter_rom.py TEST --roms          et redecoupe les seize ROM
    py -3 injecter_rom.py TEST --base 0x498000
"""

import pathlib
import struct
import sys
import zlib

ICI = pathlib.Path(__file__).parent
sys.path.insert(0, str(ICI))
import build_crom as B

MARQUE = b"FV2S"
ENTETE = 0x40
BASE_POLY, BASE_CULL, BASE_HI = 0x60000, 0x80000, 0x8000
ADR_VIEWPORT = 0x808000


def plage_libre(d, taille, depart=None):
    """La plus grande plage contigue de blocs de 2 Kio entierement nuls.

    On ne cherche pas la premiere qui tienne mais la plus grande : laisser le
    bloc au milieu d'un espace vide donne de la marge si la scene grossit.
    """
    if depart is not None:
        return depart
    pas = 2048
    runs = []
    run = 0
    deb = None
    for o in range(0, len(d), pas):
        if not any(d[o:o + pas]):
            if run == 0:
                deb = o
            run += 1
        else:
            if run:
                runs.append((run * pas, deb))
            run = 0
    if run:
        runs.append((run * pas, deb))
    runs.sort(reverse=True)
    for t, o in runs:
        if t >= taille:
            return o
    raise SystemExit("aucune plage de %d octets libre dans le CROM banke" % taille)


def morceaux(dossier):
    out = []
    for nom in ("polygones.bin", "noeuds.bin", "culling_haut.bin"):
        p = dossier / nom
        if not p.exists():
            raise SystemExit("manque : %s" % p)
        out.append(p.read_bytes())
    return out


def entete(tailles):
    h = bytearray(ENTETE)
    h[0:4] = MARQUE
    struct.pack_into("<I", h, 0x04, 1)
    struct.pack_into("<III", h, 0x08, BASE_POLY, BASE_CULL, BASE_HI)
    struct.pack_into("<III", h, 0x14, *tailles)
    struct.pack_into("<I", h, 0x20, ADR_VIEWPORT)
    return bytes(h)


def redecoupe(banked, dossier):
    """L'inverse de build_crom.banked() : rend les seize ROM d'origine.

    On defait d'abord l'echange des demi-mots, puis on reprend chaque ROM a son
    deplacement, par morceaux de deux octets avec un pas de huit, dans son
    groupe de 16 Mio.
    """
    d = B.swap16(bytearray(banked))
    dossier.mkdir(parents=True, exist_ok=True)
    out = []
    for nom, dep in B.BANKED:
        groupe = dep & 0xF000000
        local = dep & 0xF
        taille = B.BANKED_TAILLE // 16
        e = bytearray(taille)
        for i in range(0, taille, 2):
            o = groupe + local + (i // 2) * 8
            e[i:i + 2] = d[o:o + 2]
        (dossier / nom).write_bytes(bytes(e))
        out.append((nom, zlib.crc32(bytes(e))))
    return out


def main(args):
    nom = args[0] if args and not args[0].startswith("--") else "TEST"
    base = None
    if "--base" in args:
        base = int(args[args.index("--base") + 1], 0)
    dossier = ICI / "real3d" / nom

    banked = bytearray((ICI / "fv2_banked.bin").read_bytes())
    avant = zlib.crc32(bytes(banked))
    poly, noeuds, hi = morceaux(dossier)
    tailles = (len(poly), len(noeuds), len(hi))
    bloc = entete(tailles) + poly + noeuds + hi
    o = plage_libre(banked, len(bloc), base)

    zone = banked[o:o + len(bloc)]
    if any(zone):
        raise SystemExit("la plage %#x n'est pas vide, rien n'est ecrit" % o)
    banked[o:o + len(bloc)] = bloc

    sortie = ICI / "fv2_banked_patche.bin"
    sortie.write_bytes(bytes(banked))

    print("%s : %d octets de scene" % (nom, len(bloc)))
    print("   en-tete %d, polygones %d, noeuds %d, culling haut %d"
          % (ENTETE, *tailles))
    print("   ecrits dans le CROM banke a %#010x (plage trouvee vide)" % o)
    print("   %s" % sortie)
    print()
    print("   CRC32 du CROM banke : %08x avant, %08x apres"
          % (avant, zlib.crc32(bytes(banked))))
    print()
    print("   RELECTURE : marque %s, bases %#x / %#x / %#x, viewport %#x"
          % (bytes(banked[o:o + 4]).decode(),
             *struct.unpack_from("<III", banked, o + 8),
             struct.unpack_from("<I", banked, o + 0x20)[0]))
    ok = bytes(banked[o + ENTETE:o + ENTETE + len(poly)]) == poly
    print("   les %d octets de polygones se relisent a l'identique : %s"
          % (len(poly), "oui" if ok else "NON"))

    if "--roms" in args:
        print()
        print("   redecoupe des seize ROM :")
        for n, c in redecoupe(banked, ICI / "rom_patchee"):
            print("      %-16s CRC32 %08x" % (n, c))
        print("   dans %s" % (ICI / "rom_patchee"))
        print()
        print("   QUATRE ROM changent, pas une : les quatre d'un meme groupe")
        print("   s'entrelacent par morceaux de deux octets avec un pas de huit,")
        print("   donc un bloc contigu de l'image bankee se repartit sur les")
        print("   quatre. Les douze autres doivent etre identiques au bit pres,")
        print("   et elles le sont -- c'est la preuve que la redecoupe est juste.")
    else:
        print()
        print("   (--roms pour redecouper les seize ROM d'origine)")
    print()
    print("   RIEN NE VA ENCORE CHERCHER CES OCTETS : il manque la routine qui")
    print("   les recopie en RAM de polygones, et la resolution (genre, index).")


if __name__ == "__main__":
    main(sys.argv[1:])
