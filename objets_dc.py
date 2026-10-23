"""Sort la LISTE D'OBJETS d'un decor Dreamcast, depuis une sauvegarde d'etat.

POURQUOI PAS DEPUIS LE DISQUE. La table des fiches de decor n'est pas dans
`1ST_READ.BIN` -- elle est batie a l'execution, comme la hauteur de l'ascenseur
du ring (voir `etat_flycast.py`). On la lit donc dans la RAM d'une sauvegarde,
ou elle se trouve en `0x8C117638`, vingt-sept fiches de `0x70` octets.

CE QU'EST CETTE LISTE. Le champ `+0x24` d'une fiche pointe un bloc dont le
mot 0 mene a trente-deux paires de demi-mots : un identifiant d'objet et un
index de matrice. Quand une paroi casse, le jeu aligne trente-deux morceaux le
long du mur et dessine, pour chacun, l'objet `[0x8C1C03EC + 4 + id*4]`.

Les identifiants qui ne dessinent rien sont des TERMINATEURS : leur objet a un
enfant dont le genre vaut `0xFFFFFFFF`. Sur le decor d'entrainement, `9` est un
terminateur et revient vingt-quatre fois -- il ne reste que **huit** morceaux
reellement dessines, aux positions 0, 4, 10, 12, 18, 22, 26 et 28.

POURQUOI LE PORT EN A BESOIN. La borne porte bien les trente-deux entrees et
leur matrice, mais la liste d'objets de son `TEST` est du remplissage : sa
propre table de sons relue en demi-mots, qui donne des identifiants de 160 et
161 et des index de matrice de 11 784. Lui laisser cette liste fait dessiner au
jeu des objets inexistants avec des matrices prises hors du bloc.

Usage :
    py -3 objets_dc.py TEST            la sauvegarde la plus recente
    py -3 objets_dc.py TEST <etat.state>
"""

import pathlib
import struct
import sys

import etat_flycast as E

TABLE_FICHES = 0x8C117638
TAILLE_FICHE = 0x70
TABLE_OBJETS = 0x8C1C03EC
RAM = 0x8C000000

ICI = pathlib.Path(__file__).resolve().parent
ETATS = pathlib.Path(r"C:\Users\frede\Documents\Dreamcast\data")


def _ram(chemin):
    mem, base, _ = E.decoupe(str(chemin))
    return mem[base:base + 0x1000000]


def _u32(ram, a):
    return struct.unpack_from("<I", ram, a - RAM)[0]


def _u16(ram, a):
    return struct.unpack_from("<H", ram, a - RAM)[0]


def _dedans(a):
    return (a >> 24) == 0x8C


def nom_fiche(ram, i):
    p = _u32(ram, TABLE_FICHES + i * TAILLE_FICHE + 4)
    o = p - RAM
    return ram[o:ram.index(b"\x00", o)].decode("latin1")


def dessine(ram, ident):
    """Un identifiant dessine-t-il quelque chose, ou est-ce un terminateur ?"""
    p = _u32(ram, TABLE_OBJETS + 4 + ident * 4)
    if not _dedans(p):
        return False
    enfant = _u32(ram, p + 4)
    return _dedans(enfant) and _u32(ram, enfant) != 0xFFFFFFFF


def liste(ram, i):
    """Les trente-deux (identifiant, index de matrice) de la fiche i."""
    bloc = _u32(ram, TABLE_FICHES + i * TAILLE_FICHE + 0x24)
    lst = _u32(ram, bloc)
    return [(_u16(ram, lst + k * 4), _u16(ram, lst + k * 4 + 2)) for k in range(32)]


def main(args):
    if not args:
        raise SystemExit(__doc__)
    cible = args[0]
    if len(args) > 1:
        etat = pathlib.Path(args[1])
    else:
        jeux = sorted(ETATS.glob("Fighting Vipers 2*.state"),
                      key=lambda p: p.stat().st_mtime, reverse=True)
        if not jeux:
            raise SystemExit("aucune sauvegarde d'etat de Fighting Vipers 2")
        etat = jeux[0]
    print("sauvegarde : %s" % etat.name)
    ram = _ram(etat)

    i = next((k for k in range(27) if nom_fiche(ram, k) == cible), None)
    if i is None:
        raise SystemExit("decor %r absent de la table" % cible)
    ids = liste(ram, i)
    vrais = [k for k, (x, _m) in enumerate(ids) if dessine(ram, x)]

    lignes = [
        "# La liste d'objets du decor %s, relevee sur Dreamcast." % cible,
        "# Une ligne par entree de morceau : <rang> <identifiant> <matrice>",
        "# Un identifiant dont l'objet a un enfant de genre 0xFFFFFFFF est un",
        "# TERMINATEUR et ne dessine rien.",
        "# Releve depuis %s" % etat.name,
    ]
    for k, (x, m) in enumerate(ids):
        lignes.append("%d %d %d%s" % (k, x, m, "" if dessine(ram, x) else "   # terminateur"))

    dossier = ICI / "real3d" / cible
    dossier.mkdir(parents=True, exist_ok=True)
    (dossier / "objets.txt").write_text("\n".join(lignes) + "\n", encoding="ascii")

    print("%s : fiche %d" % (cible, i))
    print("  identifiants : %s" % " ".join(str(x) for x, _ in ids))
    print("  %d morceau(x) dessine(s) sur 32, aux rangs %s"
          % (len(vrais), " ".join(str(k) for k in vrais)))
    print("  %s" % (dossier / "objets.txt"))


if __name__ == "__main__":
    main(sys.argv[1:])
