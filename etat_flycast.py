"""Lit la RAM de la Dreamcast dans une sauvegarde d'etat de Flycast.

POURQUOI. Certaines valeurs ne se lisent pas dans `1ST_READ.BIN` : elles sont
ecrites a l'execution. La hauteur de l'ascenseur du decor d'entrainement, par
exemple, vit en `0x8C110FD4` et aucune donnee du disque ne la porte. Une
sauvegarde d'etat, elle, contient toute la RAM.

LE FORMAT, releve le 2026-10-23.

    +0x00  "FLYSAVE1"
    +0x08  un mot de controle
    +0x0C  zero
    +0x10  largeur de la capture
    +0x14  taille du PNG
    +0x18  le PNG lui-meme
           puis le conteneur RZIP

Le conteneur commence par `#RZIPv`, sa version, la taille de tranche (1 Mio) et
la taille totale decompressee (environ 27 Mio), puis des tranches, chacune
precedee de sa longueur compressee sur quatre octets et deflatee par zlib.

OU EST LA RAM. On ne la cherche pas a un offset suppose : on la TROUVE. Le
programme du jeu est charge en `0x8C010000`, donc les premiers octets de
`1ST_READ.BIN` apparaissent quelque part dans le flux, et leur position moins
0x10000 donne la base. C'est une ancre, pas une convention : si le format de
Flycast change, la recherche echoue franchement au lieu de rendre des octets
faux.

Usage :
    py -3 etat_flycast.py <etat.state> 0x8C110FD4 [0x8C110FD0 ...]
    py -3 etat_flycast.py --tous 0x8C110FD4      toutes les sauvegardes du jeu
    py -3 etat_flycast.py --png <etat.state>     extrait la capture
"""

import pathlib
import struct
import sys
import zlib

BASE_RAM = 0x8C000000
DOSSIER = pathlib.Path(r"C:\Users\frede\Documents\Dreamcast\data")
PROGRAMME = pathlib.Path(__file__).parent / "dreamcast" / "1ST_READ.BIN"


def decoupe(chemin):
    """Rend (octets de RAM, base dans le flux, le PNG) pour une sauvegarde."""
    d = pathlib.Path(chemin).read_bytes()
    if d[:8] != b"FLYSAVE1":
        raise SystemExit("%s n'est pas une sauvegarde Flycast" % chemin)
    png0 = d.find(b"\x89PNG")
    fin = d.find(b"IEND", png0) + 8
    img = d[png0:fin]
    r = d[fin:]
    if r[:5] != b"#RZIP":
        raise SystemExit("le conteneur n'est pas du RZIP")
    out = bytearray()
    q = 20
    while q + 4 < len(r):
        n = struct.unpack_from("<I", r, q)[0]
        if n == 0 or n > len(r) - q:
            break
        try:
            out += zlib.decompress(r[q + 4:q + 4 + n])
        except zlib.error:
            break
        q += 4 + n
    prog = PROGRAMME.read_bytes()[:64]
    i = bytes(out).find(prog)
    if i < 0:
        raise SystemExit("la signature du programme est introuvable : la RAM n'a pas ete localisee")
    return bytes(out), i - 0x10000, img


def lit(mem, base, adresse):
    o = base + (adresse - BASE_RAM)
    u = struct.unpack_from("<I", mem, o)[0]
    f = struct.unpack_from("<f", mem, o)[0]
    return u, f


def main(args):
    if not args:
        raise SystemExit(__doc__)
    if args[0] == "--png":
        mem, base, img = decoupe(args[1])
        nom = pathlib.Path(args[1]).with_suffix(".png").name
        pathlib.Path(nom).write_bytes(img)
        print("capture ecrite : %s (%d octets)" % (nom, len(img)))
        return
    if args[0] == "--tous":
        adrs = [int(a, 0) for a in args[1:]]
        for p in sorted(DOSSIER.glob("Fighting Vipers 2*.state")):
            mem, base, _img = decoupe(p)
            vals = " ".join("%#010x" % lit(mem, base, a)[0] for a in adrs)
            print("   %-30s %s" % (p.stem, vals))
        return
    mem, base, _img = decoupe(args[0])
    print("RAM localisee : la base est a %#x dans le flux" % base)
    for a in args[1:]:
        adresse = int(a, 0)
        u, f = lit(mem, base, adresse)
        print("   %#010x = %#010x   %d   %.5f" % (adresse, u, u, f))


if __name__ == "__main__":
    main(sys.argv[1:])
