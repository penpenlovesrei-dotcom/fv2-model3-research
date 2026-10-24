# Le cylindre du décor TEST : la solution, lue dans le code Dreamcast

À coller dans une session qui travaille sur le portage du décor d'entraînement
de *Fighting Vipers 2*. Tout ce qui suit est **lu dans le binaire Dreamcast**,
pas déduit d'observations.

---

## Le comportement à reproduire

Le cylindre qui entoure le ring d'entraînement se comporte différemment selon la
parité de la manche. Sa routine de mise à jour, `decor_TEST_maj` en
**`0x8C048878`** (champ `+0x18` de la fiche de décor `0x8C117638`, fiche 0),
contient **une branche** sur le drapeau de manche :

```
si [0x8C110FD0] == 0 :                  <- manche PAIRE
    0x8C0BAED0( 14564 )                  rotation fixe
    0x8C0BAE10( [0x8C288528] )           rotation animée
    0x8C0BB1F0( 0, +hauteur, 0 )         translation
sinon :                                  <- manche IMPAIRE
    0x8C0BB1F0( 0, -hauteur, 0 )         translation seule, rien d'autre
```

`[0x8C110FD0]` vaut `[0x8C1E6354] & 1`, c'est-à-dire **le numéro de manche**
(1-based) et son bit 0. Vérifié sur sauvegardes : drapeau 1 à la manche 1,
drapeau 0 à la manche 2.

## Les deux rotations, axes compris

Les deux fonctions prennent un **angle binaire** (`fsca FPUL, dr4`, donc
65536 = 360°) et transforment deux vecteurs par `xmtrx`. L'axe se lit dans ces
vecteurs :

| fonction | `fv0` | `fv4` | axe |
|---|---|---|---|
| `0x8C0BAE10` | `(cos, 0, -sin)` | `(sin, 0, cos)` | **Y** |
| `0x8C0BAED0` | `(cos, sin, 0)` | `(-sin, cos, 0)` | **Z** |

## Les deux valeurs

- **`14564` unités = 80,00 degrés exactement.** Constante du bassin littéral en
  `0x8C04890E`, chargée par `mov.w 0x8c04890e, r4`.
- **`[0x8C288528]`**, incrémenté de **46 par image** par la courbe de hauteur en
  `0x8C048B26`. Soit **0,2527 degré par image**, un tour complet en **1425
  images = 23,75 secondes**.

## La hauteur, pour mémoire

Entier en `0x8C110FD4`, `+1` par image, remis à zéro au-delà de **500**. Le
cylindre fait 1000 de haut (de -500 à +500), donc un cycle complet en 500
images. La translation est `(0, ±hauteur, 0)`, le signe venant du même drapeau.

## Le repère : il n'y a rien à convertir

`vers_real3d.py` et `export_decor.py` lisent tous deux `som[off]` et n'appliquent
que `tourne(x, z, quart)`, une rotation en quarts de tour autour de Y pour la
réplication de l'arène. **Pas d'échelle, pas de permutation d'axes.** Le repère
du port est donc celui des données modèle de la Dreamcast, et les axes Y et Z
ci-dessus s'y appliquent tels quels.

La boîte englobante du décor converti vaut `x` et `z` de -1000 à +1000, `y` de
-500 à +500 : l'axe du cylindre est **Y**.

## L'ordre de composition

Les deux rotations post-multiplient `xmtrx` **avant** la translation. Le produit
appliqué au modèle est donc :

```
Rz(80°) . Ry(angle) . T(0, hauteur, 0)
```

Côté port, avec une matrice en colonnes (`m[col*4 + ligne]`) :

```c
const double A = double(tic) * 46.0 * 2.0 * M_PI / 65536.0;   // la rotation animee
const double Z = 14564.0      * 2.0 * M_PI / 65536.0;         // les 80 degres
const double ca = cos(A), sa = sin(A), cz = cos(Z), sz = sin(Z);
const double R[3][3] = {
    {  ca * cz,  ca * sz,  -sa },   // colonne 0
    { -sz,       cz,        0.0 },  // colonne 1
    {  sa * cz,  sa * sz,   ca  },  // colonne 2
};
```

et la composition `modele = R * (T * modele)`, **uniquement sur le modèle animé**
(celui que `anime.txt` désigne par sa texture), pas sur toute la scène injectée.

---

## Les pièges, pour ne pas les refaire

Quatre jours ont été perdus sur ce point. Les erreurs, nommées :

1. **`0x8C1C03A0` n'est PAS l'angle du cylindre**, et la matrice de
   `0x8C1C03AC` n'est pas la sienne. Elles appartiennent à autre chose. Un
   relevé sur sauvegardes y montre des valeurs qui *semblent* corréler avec la
   manche — c'est une coïncidence sur un échantillon de cinq.

2. **Ne pas conclure « il n'y a pas de condition de manche »** parce que deux
   sauvegardes de manche 2 montrent un angle nul : elles montraient la mauvaise
   variable.

3. **Appliquer la rotation à tous les modèles injectés incline le ring** et les
   combattants se retrouvent debout sur un sol penché. Elle ne concerne que le
   cylindre : la liste de dessin Dreamcast ne dessine qu'un objet,
   `[0x8C1C03EC + 0x14]`, quinze fois.

4. **Si le rendu donne « une sorte de déformation »**, ce n'est pas un signe à
   retourner : c'est le modèle entier qui est faux. Tout remettre à l'initial et
   repartir du code.

## Comment vérifier sans lancer le jeu

- Les axes se lisent dans les deux fonctions de rotation, au désassembleur.
- Les valeurs se lisent dans les bassins littéraux.
- Le drapeau et la hauteur se lisent dans n'importe quelle sauvegarde Flycast
  avec `etat_flycast.py` : `0x8C1E6354` (manche), `0x8C110FD0` (drapeau),
  `0x8C110FD4` (hauteur), `0x8C288528` (l'angle).
- Deux sauvegardes de la **même session** donnent une vitesse exacte : le
  compteur `0x8C288528` avance de 46 par image, donc il compte les images
  lui-même.

## Outil

`1ST_READ.BIN` est importé en binaire brut dans Ghidra, qui n'en désassemble que
32,4 %. `0x8C048878` tombe dans le reste et `functions_create` y échoue avec
« Function body must contain the entrypoint » : il n'y a pas d'instruction à
l'entrée. Il faut **forcer** le désassemblage — voir `ghidra/FV2DCForcer.java`,
qui efface la plage et y applique un `DisassembleCommand` explicite.
