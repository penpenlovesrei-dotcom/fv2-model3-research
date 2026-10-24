"""Trouve, dans deux sauvegardes Dreamcast, ce qui porte l'inclinaison de la manche 2.

LA QUESTION. A la manche 2 du decor d'entrainement, toute la scene penche :
plancher, cordes et barres ensemble. Soit la camera roule, soit une rotation est
posee sur l'objet de decor hors de sa routine -- celle-ci, desassemblee en
entier, n'en contient aucune.

COMMENT ON TRANCHE SANS DEVINER. Un repere orthonorme non incline porte quelque
part le vecteur « haut » (0, 1, 0). S'il s'incline a la manche 2, ses trois
flottants changent ensemble, et leur adresse ne change pas. On cherche donc :

  1. dans une sauvegarde de la MANCHE 1, tous les triplets de flottants alignes
     qui valent (0, 1, 0) a la tolerance pres ;
  2. a ces MEMES adresses dans une sauvegarde de la MANCHE 2, ceux qui ne valent
     plus (0, 1, 0) mais restent unitaires -- donc tournes, pas effaces.

Un vecteur qui reste de norme 1 en s'inclinant est une rotation ; un qui part a
zero est une donnee effacee. La distinction evite les faux positifs.

On croise ensuite avec la seconde sauvegarde de chaque manche : un candidat qui
ne se comporte pas pareil sur les deux paires est du bruit.
"""
import math
import struct
import sys
from array import array

sys.path.insert(0, ".")
import etat_flycast


def lire(chemin):
    mem, base, _img = etat_flycast.decoupe(chemin)
    return mem, base


def triplets_verticaux(mem, base, taille, tol=0.02):
    """Les adresses ou trois flottants alignes valent (0, 1, 0)."""
    f = array("f")
    f.frombytes(mem[base:base + taille])
    if sys.byteorder != "little":
        f.byteswap()
    trouves = []
    n = len(f)
    for i in range(n - 2):
        y = f[i + 1]
        if not (1.0 - tol < y < 1.0 + tol):
            continue
        x, z = f[i], f[i + 2]
        if abs(x) < tol and abs(z) < tol:
            trouves.append(i)
    return f, trouves


def lit3(f, i):
    return f[i], f[i + 1], f[i + 2]


def norme(v):
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def main(m1, m1b, m2, m2b, taille=0x1000000):
    print("manche 1 : %s" % m1)
    mem, base = lire(m1)
    f1, cands = triplets_verticaux(mem, base, taille)
    print("   %d triplets valent (0, 1, 0)" % len(cands))

    print("manche 2 : %s" % m2)
    mem2, base2 = lire(m2)
    f2 = array("f")
    f2.frombytes(mem2[base2:base2 + taille])

    # Ceux qui se sont INCLINES en restant unitaires.
    penches = []
    for i in cands:
        v = lit3(f2, i)
        nv = norme(v)
        if not (0.97 < nv < 1.03):
            continue
        if v[1] > 0.995:          # toujours vertical : rien a dire
            continue
        if abs(v[1]) < 0.2:       # bascule complete : plus probablement autre chose
            continue
        penches.append((i, v, math.degrees(math.acos(max(-1.0, min(1.0, v[1]))))))
    print("   %d se sont inclines en restant unitaires" % len(penches))

    # Croisement avec la seconde sauvegarde de chaque manche.
    memb, baseb = lire(m1b)
    f1b = array("f"); f1b.frombytes(memb[baseb:baseb + taille])
    mem2b, base2b = lire(m2b)
    f2b = array("f"); f2b.frombytes(mem2b[base2b:base2b + taille])

    print()
    print("   adresse      manche 1              manche 2              angle   confirme")
    retenus = 0
    for i, v, ang in penches:
        a = etat_flycast.BASE_RAM + i * 4
        v1b, v2b = lit3(f1b, i), lit3(f2b, i)
        droit_aussi = abs(v1b[0]) < 0.05 and v1b[1] > 0.99 and abs(v1b[2]) < 0.05
        penche_aussi = 0.97 < norme(v2b) < 1.03 and v2b[1] < 0.995
        ok = droit_aussi and penche_aussi
        if not ok:
            continue
        retenus += 1
        print("   %08x  (%6.3f %6.3f %6.3f)  (%6.3f %6.3f %6.3f)  %5.1f   oui" %
              (a, 0.0, 1.0, 0.0, v[0], v[1], v[2], ang))
        if retenus >= 40:
            print("   (arrete a 40)")
            break
    if retenus == 0:
        print("   AUCUN candidat confirme sur les deux paires.")


if __name__ == "__main__":
    d = "C:/Users/frede/Documents/Dreamcast/data/"
    main(d + "Fighting Vipers 2_3.state", d + "Fighting Vipers 2_4.state",
         d + "Fighting Vipers 2_1.state", d + "Fighting Vipers 2_2.state")
