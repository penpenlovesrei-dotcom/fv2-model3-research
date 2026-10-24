# Fighting Vipers 2 (Sega Model 3) — notes de rétro-ingénierie

Documentation de découvertes sur la version **arcade** de *Fighting Vipers 2*
(Sega Model 3, Step 2.0, 1998), obtenues sous l'émulateur
[Supermodel](https://github.com/trzy/Supermodel), avec les outils qui ont
servi à les établir.

L'essentiel de ce qui suit ne figure ni sur The Cutting Room Floor, ni dans
les bases de codes de triche, ni dans les guides de la version Dreamcast.

---

## Sommaire

- [Le point de départ : un programme compressé](#le-point-de-départ--un-programme-compressé)
- [Découverte principale : le déblocage prévu par Sega](#découverte-principale--le-déblocage-prévu-par-sega)
- [Le roster réel](#le-roster-réel)
- [Débloquer tout le roster](#débloquer-tout-le-roster-un-octet-et-demi)
- [Jouer en anglais](#jouer-en-anglais)
- [Mode Survival](#mode-survival)
- [La table de décors et le décor d'entraînement](#la-table-de-décors-et-le-décor-dentraînement)
- [La résolution des identifiants de ressource](#la-résolution-des-identifiants-de-ressource)
- [Les ressources 2D de la Dreamcast](#les-ressources-2d-de-la-dreamcast-et-lécran-titre-du-19980605)
- [La troisième entrée de chaque combattant](#la-troisième-entrée-de-chaque-combattant--un-modèle-de-moindre-détail)
- [Les outils](#les-outils)
- [La place pour la géométrie](#la-place-pour-la-géométrie--le-vrom-nest-pas-la-bonne-question)
- [Reste à faire](#reste-à-faire)
- [Questions ouvertes](#questions-ouvertes)
- [Portée et limites](#portée-et-limites)

---

## Le point de départ : un programme compressé

La première tentative naturelle — déinterleaver les ROM et chercher du code
PowerPC — ne donne rien. La CROM de *Fighting Vipers 2* ne contient aucune
chaîne lisible et aucun code exploitable, en dehors d'un court amorçage à
l'adresse de boot.

**Le programme est compressé et décompressé en RAM au démarrage** — et il
s'agit de **gzip**, pas de LZSS.

> **Correction du 2026-08-22.** Ces notes ont longtemps dit « LZSS », sur la
> foi de l'entrée `LZSS_INFO` du menu de test interne. L'étiquette de Sega ne
> décrit pas l'algorithme. La CROM commence, à l'offset 0, par un **fichier
> gzip complet** : magie `1f 8b`, méthode 8 (deflate), nom d'origine
> `foo.bin`, compressé le **26 mars 1998 à 16:01:08 UTC** sur un système Unix.
> 897 285 octets qui en donnent 2 701 982.
>
> Trois vérifications concordantes : les tables canoniques de DEFLATE sont
> dans l'amorçage en 16 bits big-endian (`cplens` `0xFFF03604`, `cplext`
> `0xFFF03642`, `cpdist` `0xFFF03680`) et le décompresseur est le
> `huft_build` de zlib ; `zlib.decompressobj(-15)` déroule le flux entier et
> **le CRC32 du pied gzip concorde** ; le contenu obtenu se pose en **RAM à
> l'adresse 0**, identique à 99,9 % à un relevé de RAM en cours de partie.

Deux conséquences pratiques, qui orientent toute la suite :

1. L'objet à analyser est l'**image décompressée**, pas la ROM brute. Chargée
   dans un désassembleur en PowerPC big-endian, base 0, elle donne du code
   lisible — et les adresses documentées par The Cutting Room Floor y tombent
   juste. On l'obtient soit d'un relevé de RAM, soit directement du zip.
2. **Le patch permanent de la ROM est possible.** Il n'y a rien à reverser :
   on décompresse, on modifie, on recompresse avec la bibliothèque standard.
   Le gzip d'origine fait 897 285 octets, celui que produit Python en niveau 9
   pour le même contenu en fait 882 022 — **15 263 octets de marge**, donc un
   patch tient à la même place. Reste une seule marche, ré-entrelacer la CROM
   sur les quatre EPROM pour reconstruire un zip jouable.

### Obtenir l'image RAM

Deux voies, l'une hors ligne, l'autre en direct. Dans les deux cas la RAM est
stockée **mots de 32 bits inversés** : un byte-swap 32 est nécessaire pour
relire du PowerPC big-endian.

**Depuis une sauvegarde d'état Supermodel** (format CBlockFile) : chaque bloc
commence par trois entiers 32 bits little-endian — offset du bloc suivant,
longueur du nom, longueur du commentaire — suivis du nom, du commentaire,
puis des données. Le bloc utile est `"Model 3"`, et **la RAM commence à
l'offset `0x10` du bloc**, pas à son début. Avec ce décalage, l'offset dans
le fichier est directement l'adresse PowerPC.

**Depuis le processus en cours** : la build `0.3a-20251120` x64 conserve un
pointeur vers la base RAM à `Supermodel.exe + 0x65D098`. Attention, Supermodel
**réalloue son pool mémoire après le chargement des ROM** — un outil qui lit
ce pointeur une seule fois au démarrage obtient une base périmée et écrit
dans le vide, sans qu'aucune erreur ne le signale.

---

## Découverte principale : le déblocage prévu par Sega

*Fighting Vipers 2* contient un mécanisme complet de déblocage progressif des
personnages cachés, jamais documenté pour la version arcade.

### La manipulation

Sur l'écran de sélection, curseur du joueur 1 sur **Emi** (la première case) :

> **pousser vers le haut, maintenir, puis basculer en diagonale haut-gauche**

Un second point d'entrée équivalent existe depuis la **case 10** — le slot
sans personnage, en fin de rangée — avec un mouvement haut puis haut-droite.

La manipulation n'est valide que **tôt dans le décompte** de l'écran de
sélection : le code exige que le compteur soit encore au-dessus d'un seuil.

Le « bouton » du code est en réalité une **direction**. C'est ce qui explique
qu'il soit resté invisible : sur un clavier, maintenir haut et presser gauche
comme deux touches séparées ne vient pas à l'esprit, et le mouvement n'a de
sens qu'au stick. C'est aussi pourquoi il ne valide aucun personnage au
passage.

### La progression, en trois étapes

Le code de déplacement du curseur comporte trois branches, choisies par deux
drapeaux de progression :

| État | Rangée accessible | La manipulation donne |
|---|---|---|
| initial | 0–10 | **Del Sol** |
| premier drapeau posé | 0–11 | rien — Del Sol est acquis |
| les deux drapeaux posés | 0–11 | **Kuhn** |

Une fois débloqué, **Del Sol devient une case permanente**, atteinte en
rebouclant à gauche depuis Emi. **Kuhn ne le devient jamais** : la borne de
rebouclage passe de 10 à 11 mais ne va jamais à 12. Kuhn occupe donc
momentanément la case d'Emi et disparaît dès que le curseur bouge — il est
transitoire par conception, à redéclencher à chaque fois.

Un **verrou à usage unique** neutralise le bloc dès qu'une manipulation a
réussi, ce qui interdit un second déblocage dans la même session.

### Le déblocage de Kuhn est orphelin sur arcade

Le drapeau qui ouvre la troisième étape **n'est écrit nulle part dans la
ROM** : l'analyse ne trouve qu'une seule référence, en lecture, par le code
du curseur. La branche existe, aucun chemin de jeu ne l'active.

C'est très probablement la raison pour laquelle aucun code Kuhn n'a jamais
été documenté sur borne : il n'y en a pas. Le premier drapeau, lui, est bien
écrit, sous condition de seuil sur un compteur.

Sur **Dreamcast**, le déblocage est complet et documenté : battre Mahler au
stage 7 sous un temps donné avec assez de vie ou par Super K.O. ouvre un
stage bonus, où battre Kuhn le débloque. L'hypothèse la plus simple est que
Sega a terminé ce système pour le portage console en laissant la version
arcade à mi-chemin.

### Adresses

| Rôle | Adresse |
|---|---|
| Curseur de sélection, joueur 1 | `0x00279668` |
| Curseur de sélection, joueur 2 | `0x00279669` |
| Verrou du code secret | `0x00279691` |
| Drapeau « Del Sol acquis » | `0x0011F061` |
| Drapeau « Kuhn disponible » | `0x0011F06F` |
| Drapeau désactivant le bloc secret | `0x0011F060` |
| Compteur de l'écran de sélection | `0x00581408` |
| Gestionnaire de déplacement du curseur | `0x0005F340` |

Le compteur affiché à l'écran se déduit du demi-mot en `0x0058140A` décalé de
6 bits vers la droite. Le recharger à une valeur inférieure à 99 une fois
affichée permet de travailler sans être éjecté — **sans jamais le figer** :
le jeu le décrémente lui-même, et l'immobiliser bloque les transitions
d'écran.

---

## Le roster réel

Le jeu manipule **deux numérotations distinctes**, ce qui est une source de
confusion tenace.

**La position du curseur** sur l'écran de sélection : Emi 0, Bahn 1, Picky 2,
Jane 3, etc. La case 10 est un slot aléatoire sans personnage. Del Sol, Kuhn
et BM occupent 11, 12 et 13.

**L'identifiant du personnage en combat**, lisible en `0x007005B8` pour le
joueur 1 et `0x007075B8` pour le joueur 2, qui suit une liste de chaînes
interne :

| | | | |
|---|---|---|---|
| 0 Grace | 1 Bahn | 2 Raxel | 3 Tokio |
| 4 Sanman | 5 Jane | 6 Honey | 7 Picky |
| 8 Mahler | 9 BM | 10 Charlie | 11 Techno |
| 12 Dural | 13 Kuhn | 14 Del Sol | **15 Kuma** |

La conversion entre les deux se fait par une table de 15 octets en
`0x000B16B8`.

Deux enseignements :

**L'identifiant 15 est Kuma**, l'ours du stage bonus — jouable en forçant
l'identifiant, bien que manifestement jamais prévu pour. L'identifiant 16
fige le jeu : la liste des combattants s'arrête là, les entrées suivantes
étant des noms d'animations.

**Dural est l'ancien nom de Kuhn.** Les identifiants 12 et 13 chargent le
même personnage. Kuhn étant l'androïde copieur de la série, il a
vraisemblablement porté le nom du boss de *Virtua Fighter* pendant le
développement, avant d'être renommé — les deux entrées ont subsisté.

**BM n'a pas de nom affichable** : son entrée dans la table d'identifiants de
texte est nulle. Sega ne lui en a jamais attribué, ce qui est cohérent avec
un personnage jamais destiné à être sélectionnable.

---

## Débloquer tout le roster : un octet et demi

Le gestionnaire de curseur possède un mode « roster étendu », où le curseur
reboucle sur 14 au lieu de 10 — rendant Del Sol, Kuhn, BM et Kuma tous
accessibles à la flèche, et **permanents**.

Ce mode est conditionné par la pression simultanée des **deux boutons
opérateur** (Service et Test). Inexploitable à la main, puisque Test ouvre le
menu de service. La variable testée n'est pas un drapeau de progression mais
l'**état brut du port d'entrée matériel**, rafraîchi à chaque image : y
écrire ne sert à rien.

En revanche, la comparaison elle-même se patche :

```
0x0005F3BC :  2C 80 00 C0   (cmpwi r0,192)
           →  2C 80 00 00   (cmpwi r0,0)
```

La condition devient vraie quand aucun bouton opérateur n'est pressé, donc en
permanence.

**Deux précautions indispensables.** Le jeu recharge cette portion de code, il
faut donc réappliquer le patch — mais **uniquement après avoir relu
l'instruction d'origine à l'adresse visée**. Écrire à l'aveugle pendant le
démarrage corrompt une zone pas encore décompressée et fait diverger le
processeur émulé.

Limite connue : au-delà de l'indice 10, les noms et portraits sont faux ou
absents. La routine d'affichage refuse de dessiner au-delà, et sa table de
positions ne compte que 11 entrées.

---

## Jouer en anglais

La ROM disponible est la révision japonaise. Le menu de test affiche bien un
réglage `COUNTRY`, mais **en lecture seule** — contrairement aux autres
réglages de la même page, qui s'éditent normalement.

Le verrou est dans l'interface du menu, pas dans la logique du jeu. La région
est un simple octet :

```
0x00120557 :  0 = Japan   1 = U.S.A.   2 = Export   3 = Asia
```

L'écrire fonctionne, le jeu ne le réécrit pas, et les textes passent en
anglais. Un écran d'avertissement absent de la version japonaise apparaît
alors — preuve d'un vrai changement de région, et pas d'un simple changement
d'étiquette.

La sauvegarde NVRAM ne contient pas ce réglage sous une forme directement
reconnaissable ; le rendre permanent hors émulateur demanderait de décoder
l'encodage de la mémoire de sauvegarde.

---

## Mode Survival

Écrire 1 en **`0x0058145F`** (avec le réglage correspondant à 1 en
`0x00120550`) bascule le jeu en mode Survival — la mention s'affiche en haut
à gauche de l'écran.

Le mode **Versus** n'existe pas comme mode distinct : dans *Fighting Vipers
2*, c'est le mode arcade avec un second joueur qui s'incruste. Il n'y a pas
de mode **Training**.

### Le menu de debug, une mine

Le jeu conserve les tables du menu de test interne de Sega, où chaque entrée
associe un libellé à l'adresse de sa variable. C'est la **documentation
interne des développeurs**, restée dans la ROM : on y récupère leurs propres
noms sans rien deviner — énergie, temps de round, drapeaux de stage bonus,
identifiants de personnages, réglages d'affichage.

Structure d'une entrée, longue de `0x20` octets : pointeur vers le libellé en
tête, adresse de la variable à l'offset `0x0C`, type à l'offset `0x1C`. Quand
l'octet de poids fort du type vaut `0x10`, le champ `0x0C` est un index et non
une adresse.

Le fichier `symbols.csv` fourni ici recense 84 symboles, dont 56 issus de ces
tables.

---

## La table de décors et le décor d'entraînement

Mesuré le 2026-10-20 sur l'image du programme arcade et sur le `1ST_READ.BIN`
de la version Dreamcast, en cherchant les références aux pointeurs de noms de
décors. Cette table n'est documentée nulle part ailleurs.

**27 enregistrements de `0x70` octets**, dans l'ordre de la liste de noms, et
les deux versions la rangent au même endroit logique :

| | arcade | Dreamcast |
|---|---|---|
| table | RAM `0x00075170` | fichier `0x0010763C` |
| noms | `0x000887D9` | `0x000CD1D4` |
| base de chargement | 0 | `0x8C010000` |

Les noms sont les mêmes des deux côtés, dans le même ordre : `TEST`, `WESTERN`,
`AC_CARRIER`, `ROOM_00`, `GREAT_BM`, `FURNACE`, `STORE`, `HANGAR`, `CAPSULE`,
`DAM`, `TOWER`, `BUILDING`, `MUSEUM`, puis `FINISH00` à `FINISH05`, les sept
`ADV_*` de l'attract mode, et `SELECT`.

### Les champs

```
+0x00  pointeur vers le nom
+0x04  pointeur vers une liste d'octets, partagée entre plusieurs décors
+0x08  pointeur vers la liste de ressources — 8 identifiants, voir plus bas
+0x0C ) jusqu'à trois pointeurs de code (arcade : 0x00018424-0x00018CC4).
+0x10 ) TEST n'en a aucun, WESTERN deux, TOWER et BUILDING utilisent +0x0C.
+0x18 ) Candidats pour les objets interactifs et destructibles.
+0x1C  pointeur vers des listes d'octets (arcade 0x001154B0-0x001155CE)
+0x20  pointeur vers un bloc de 0x1F8 octets, un par décor, dans l'ordre
+0x24  identique pour les 27 : un bloc commun
+0x28  identique pour les 27 : le même
+0x2C  5.0f, identique pour les 27
+0x30..+0x48  flottants de caméra (distances et limites)
+0x4C..+0x54  petits flottants, souvent nuls
+0x58  0.0040833f, identique pour les 27
+0x5C  paires de couleurs, très variables
+0x60  un index (0x27-0x3A) en poids fort, 0xFF en poids faible — rôle non établi
+0x64  ARGB : brouillard ou ambiance (TEST : 0xFFAA0000, unique)
+0x68  0x000001FF, ou 0x010001FF pour TOWER et BUILDING
+0x6C  3, identique pour les 27
```

Le bloc de `0x1F8` octets pointé par `+0x20` contient une famille de triplets
de plans normalisés (±0.05, ±1.083, ±0.05) : collision ou cage, **non prouvé**.

### Le champ qui tranche : `+0x08`

La liste de 8 identifiants qu'il pointe est **entièrement audio**. Son
quatrième créneau porte la **musique** du décor, et c'est là, et seulement là,
que les deux versions divergent :

| décor | arcade | Dreamcast |
|---|---|---|
| **TEST** | **`0x00000000` — vide** | **`0x001800F0` — index 24** |
| WESTERN | `0x00A01001` | `0x000100F0` |
| FURNACE | `0x00A01002` | `0x000200F0` |
| AC_CARRIER | `0x00A01003` | `0x000300F0` |
| CAPSULE | `0x00A01004` | `0x000400F0` |
| HANGAR | `0x00A01005` | `0x000500F0` |
| MUSEUM | `0x00A0100A` | `0x000A00F0` |
| BUILDING | `0x00A0100B` | `0x000B00F0` |
| ROOM_00 | `0x00A0100C` | `0x000C00F0` |
| STORE | `0x00A0100D` | `0x000D00F0` |
| DAM | `0x00A0100E` | `0x000E00F0` |
| TOWER | `0x00A01010` | `0x001000F0` |
| GREAT_BM | `0x00A01012` | `0x001200F0` |

Les douze décors de combat portent le même index des deux côtés. L'énumération
complète du genre se lit en clair dans les deux images :

- arcade `0x000EC048` : `00A01000` … `00A01013`, **20 créneaux (0–19)**
- Dreamcast `0x00102420` : `000000F0` … `001800F0`, **25 créneaux (0–24)**

La Dreamcast a donc **ajouté cinq morceaux**, et `TEST` pointe sur le dernier
des cinq. Les trois premiers créneaux de la liste sont identiques dans les 27
enregistrements — des banques d'effets communes — et les créneaux 4 et 5 sont
une paire d'effets propre au décor, nulle pour `TEST`.

**`TEST` est le décor d'entraînement, et il n'existe que sur Dreamcast.**
Cohérent avec le reste de ce qui n'existe que sur console : `EMI` à l'indice 11
à la place de `TECHNO` et `DURAL`, le déblocage de Kuhn complété.

L'arcade porte **tout le reste** du décor : son nom, son enregistrement entier,
ses paramètres de caméra, sa couleur de brouillard, son bloc de `0x1F8`.

---

## La résolution des identifiants de ressource

Le point dur du chantier. Ghidra ne voyait rien : le binaire n'est désassemblé
qu'à 32,4 %, aucune fonction ne référençait ces tables, et la table de décors
n'est pointée par **aucun littéral**. La réponse est venue d'un balayage
d'octets, qui ne cherche pas à prouver que c'est du code — il le lit.

### La disposition, et l'erreur qu'elle a coûtée

Un identifiant de ressource se lit sur **trois champs**, pas deux :

```
 31                    16 15         8 7         0
+------------------------+------------+-----------+
|         index          | sous-genre |   genre   |
+------------------------+------------+-----------+
```

L'énumération des musiques est parfaitement régulière — `000000F0`,
`000100F0`, … `001800F0` — ce qui donne un découpage 16/16 très convaincant et
**faux**. Il tient tant que le sous-genre vaut 0, et il tombe dès `0x000803A9`
et `0x000604A9` : ce ne sont pas deux genres voisins mais **un seul**, `0xA9`,
avec les sous-genres 3 et 4.

Ce qui tranche n'est pas la régularité de la table, c'est le répartiteur.

### Le répartiteur : `0x8C047C9E`

Un argument, l'identifiant. Il extrait le bas octet et compare :

```
extu.b r11,r0        ; r0 = id & 0xFF
cmp/eq #0xA9   ->  0x8C047CCA
cmp/eq #0xFF   ->  0x8C047D44
cmp/eq #0xF0   ->  0x8C047E54
sinon              0x8C047E68   (rien)
```

Trois genres, et trois seulement.

**Genre `0xF0` — musique.** La branche fait `shlr16` puis `extu.b` : l'index
est bien en haut. Elle aboutit à `0x8C0479E8`, qui réserve 284 868 octets,
remet un flottant de volume à zéro, et lit la partition **4** —
`adx_dat.afs`. Les 13 indices employés par la table de décors sont tous des
flux **CRI ADX** valides, 44 100 Hz stéréo, marque `(c)CRI` en place. Celui du
décor d'entraînement, l'index 24, est le plus long de l'archive : 11,97 Mo.

**Genre `0xA9` — effets sonores.** Masque `0x0000FF00` puis `shlr8` : c'est le
sous-genre qui sert. La branche aboutit à `0x8C0C1D20`, qui écrit
l'identifiant dans un anneau de `0xA0800400` à `0xA0800500` et reboucle au
début. C'est la RAM de l'**AICA**, par le bus G2 — une file de commandes vers
le processeur sonore.

**Genre `0xFF`.** Une chaîne de `cmp/eq` sur `id & 0x00FF00FF`, écrite à la
main, un cas par index.

### Le système de fichiers est celui de CRI

Les cinq archives sont des **partitions ADXF**, le système de fichiers de CRI —
« AFS » veut dire *ADX File System*. La bibliothèque laisse ses noms de
fonctions dans ses messages d'erreur, ce qui nomme toute la couche d'un coup :

| | |
|---|---|
| `ADXF_LoadPartition` | `0x8C12BA6A` |
| `ADXF_Open` | `0x8C12BE4E` |
| `ADXF_GetFileRange` | `0x8C12C5E0` |
| table des partitions | `0x8C3DE0B8`, 256 pointeurs indexés par `ptid` |
| nombre de fichiers | `+0x0C` du descripteur de partition |

Versions présentes : `ADXF Ver.5.55 Build:Sep 08 1999` et
`ADXT Ver.5.76 Build:Jan 28 2000`.

L'enregistrement se fait en une boucle, à `0x8C028988`, qui recopie deux
tableaux de cinq mots vers la pile puis appelle `ADXF_LoadPartition` cinq fois.
Les deux tableaux :

| `ptid` | nom, `0x8C0CD278` | entrées utiles, `0x8C0CD28C` | mesuré dans l'archive |
|---|---|---|---|
| 0 | `mot_dat.afs` | 1 | — |
| 1 | `mdl_dat.afs` | 77 | 78 entrées |
| 2 | `tex_dat.afs` | 114 | 115 entrées |
| 3 | `snd_dat.afs` | 35 | — |
| 4 | `adx_dat.afs` | 25 | 26 entrées |

L'écart d'une unité n'est pas une erreur : **la dernière entrée de chaque
archive est un terminateur de taille nulle.** Vérifié sur les trois archives
lisibles. `mdl_dat` porte donc 77 entrées utiles, 0 à 76, et l'entrée 75 du
décor d'entraînement est bien dedans.

Quatre fonctions quasi identiques lisent une partition chacune, et l'immédiat
chargé dans `r4` les nomme :

| site d'appel | `ptid` | archive |
|---|---|---|
| `0x8C029B2E` | 0 | `mot_dat` |
| `0x8C02A750` | **1** | **`mdl_dat`** (fonction `0x8C02A5A8`) |
| `0x8C02B6BA` | **2** | **`tex_dat`** |
| `0x8C0474FA` | 3 | `snd_dat` |

Sega a aussi laissé le vidage de debug de la table : la chaîne de format
`"%2d:%d %08X %08X %4d [%s]\n"` à `0x8C0CD544`, chargée par l'instruction à
`0x8C02BA9A`, avec `"File Open Error"` juste au-dessus.

### Quelle entrée porte quel décor, mesuré avant de le lire

Le code ne le dit pas, alors on l'a mesure. `retrouver.py` retrouve une texture
dumpee d'emulateur parmi les 3 709 du disque par signature ; une seule texture
ne tranche pas, parce qu'un ciel ou un sol sert a plusieurs decors et tombe a
l'ecart 0,0 dans deux entrees. `decor_vers_entree.py` fait donc **voter tout un
dossier de dump** : chaque image vote pour chaque source ou elle se retrouve a
l'ecart minimal, et l'entree qui porte le decor rafle les voix.

| relevé | entrée MDL | entrée TEX | voix | nom interne probable |
|---|---|---|---|---|
| Great Museum | **55** | 78 | 50 / 50 | `MUSEUM` |
| Serpent's Cage | **68** | 100 | 19 / 19 | `CAPSULE` |
| Hanger of the Dark Royal | **39** | 62 | 17 / 17 | `HANGAR` |
| Training Zone | **75** | 112 | 7 / 7 | `TEST` |
| Deck of the Dark Royal | **0** | 0 | 7 / 7 | `AC_CARRIER` |
| Terror Furnace | **34** | 56 | 3 / 3 | `FURNACE` |
| Cross River Damsite | **26** | 33 | 2 contre 1 | `DAM` |
| The Great B.M | **33** | 55 | 1 | `GREAT_BM` |
| Old Armstone Town | **76** | 113 | 1 | `WESTERN` |

Les cinq premieres lignes sont unanimes et sans concurrente. Le decor
d'entrainement ressort a MDL 75 / TEX 112 **independamment** de la premiere
mesure, qui avait pris un autre chemin : c'est ce qui valide la methode. Les
trois dernieres lignes tiennent a une ou deux images -- plausibles, pas
etablies.

La colonne « nom interne » est une lecture, pas une mesure : le binaire ne
porte que les noms internes (`0x8C0DD1D4`, douze octets par creneau, dans
l'ordre de la table de decors), et les noms d'affichage sont des textures.

**Les decors ne sont donc pas les entrees 0 a 15**, comme je l'avais suppose.
Ils sont disperses : 0, 26, 33, 34, 39, 55, 68, 75, 76.

Recoupement independant : l'en-tete d'une entree MDL porte en `+0x00` sa classe,
`1` pour un decor et `-1` pour un personnage. Sur les 77 entrees utiles, 43 sont
de classe decor et 34 de classe personnage -- et **les neuf entrees retrouvees
ci-dessus sont toutes de classe decor**, sans exception.

Quatre decors manquent -- `ROOM_00`, `STORE`, `TOWER`, `BUILDING` -- et il reste
exactement quatre releves sans correspondance : Marble Arena, Neo Armstone City
Tower, Secret Chemical Plant, The Skies of Armstone. Les trois premiers n'ont
pas de texture Dreamcast dans le relevé, le quatrieme en a treize qui ne sont
pas sur ce disque : ce sont des textures de la version arcade.

### La table qui manquait : `0x8C118294`

Elle est dans le code, et elle donne la reponse en clair. **35 enregistrements
de `0x34` octets**, juste apres la table de decors :

| champ | contenu |
|---|---|
| `+0x00` u32 | indice d'entrée dans `mdl_dat.afs` |
| `+0x04` u32 | indice d'entrée dans `tex_dat.afs` |
| `+0x08` u32 | une taille |
| `+0x0C`, `+0x10` | deux pointeurs, zone `0x8C112xxx` |
| `+0x30` u32 | `0xFFFFFFFF`, ou `0xFFFF00xx` pour les treize premiers |

Le rang est l'index de la table de décors, et les blocs se lisent :

- **0 à 12** : les treize décors réels
- **13 à 18** : `FINISH00` à `FINISH05`, soit MDL 28 à 33, consécutifs
- **19 à 26** : les sept `ADV_*` et `SELECT` — les paires `_2` tombent bien par deux
- **27 à 34** : huit scènes au-delà de la table de décors

| rang | nom interne | MDL | TEX |
|---|---|---|---|
| 0 | `TEST` | **75** | 112 |
| 1 | `WESTERN` | **76** | 113 |
| 2 | `AC_CARRIER` | **0** | 0 |
| 3 | `ROOM_00` | **60** | 89 |
| 4 | `GREAT_BM` | **35** | 58 |
| 5 | `FURNACE` | **34** | 56 |
| 6 | `STORE` | **68** | 100 |
| 7 | `HANGAR` | **39** | 62 |
| 8 | `CAPSULE` | **22** | 23 |
| 9 | `DAM` | **26** | 33 |
| 10 | `TOWER` | **74** | 111 |
| 11 | `BUILDING` | **19** | 20 |
| 12 | `MUSEUM` | **55** | 78 |

### Pourquoi elle etait invisible, et ce qui l'a rendue visible

La table n'est atteinte que par adresse calculée, et l'index arrive dans une
variable en RAM. Les vingt-cinq références à l'installateur de créneau
(`0x8C02A2A0`) sont **toutes** des `COMPUTED_CALL`. Ghidra ne pouvait donc pas
les montrer tant que les littéraux n'étaient pas typés : c'est en posant les
noms établis par le balayage d'octets que le graphe s'est refermé et que les
appels ont apparu.

L'enchaînement se lit alors d'un coup. Le chargeur de créneau
(`0x8C02A39E`) fait trois choses et rien d'autre : il pose un drapeau dans un
tableau de mots indexé par le créneau, appelle `0x8C02985E` avec le créneau
**plus cinq** — le même décalage que les `add #-5` du répartiteur de ressource
— puis passe la main au chargeur de modèle. Et son appelant lui donne
`base + index * 0x34`, où `base` est cette table.

### Les deux mesures se recoupent

Les neuf décors avaient été appariés **avant**, par signature de texture, sans
toucher au code. Sept tombent exactement sur la diagonale rang = index du
décor : `TEST` 75/112, `WESTERN` 76/113, `AC_CARRIER` 0/0, `FURNACE` 34/56,
`HANGAR` 39/62, `DAM` 26/33, `MUSEUM` 55/78.

Et sur les **26 paires MDL ↔ TEX** que l'appariement par pavage exact couvrait,
la table du jeu n'en contredit **aucune**. L'heuristique de pavage est donc
validée sur tout son domaine.

Deux corrections, toutes les deux de mon côté :

- Serpent's Cage est `STORE`, pas `CAPSULE` — c'était une lecture de nom, pas
  une mesure, et elle était fausse.
- Mon résultat le plus faible, une seule image pour The Great B.M, donnait
  MDL 33. La table place MDL 33 en `FINISH05` et `GREAT_BM` au rang 4, donc
  MDL 35. L'image tombe pourtant à l'écart 0,0 sur MDL 33, la suivante à 205 :
  ce n'est pas une égalité mal tranchée, la texture vit vraiment là. Elle vient
  donc probablement de la scène de fin et pas du décor — mais avec une seule
  image, ça ne se tranche pas.

**La leçon.** La mesure a trouvé la réponse la première, et le code l'a
confirmée puis corrigée là où la mesure était la plus mince. Aucune des deux
n'aurait suffi : neuf voix de texture ne donnent pas la structure de la table,
et la table seule ne dit pas lequel de ses rangs est quel décor visible.

### Ce qui reste inconnu

**Ce que porte le champ `+0x08` de la table de ressources de scène**, et à quoi
servent ses deux pointeurs vers la zone `0x8C112xxx`. La taille ne correspond
ni à celle de l'entrée MDL ni à celle de l'entrée TEX.

**Qui écrit l'index de scène** en RAM (`0x8C1F56CF` sur le chemin de
`0x8C034D1C`). L'appariement décor → entrée est établi, mais le pas d'avant —
ce qui décide du rang — ne l'est pas.

### Trois leçons de méthode

**Une table de noms ne dit rien du contenu.** Les listes de noms des deux
versions sont identiques nom pour nom, ce qui a d'abord fait conclure qu'aucun
décor n'était exclusif. C'est faux : une liste de noms énumère les créneaux
*prévus*, pleins ou vides. Il faut suivre chaque enregistrement jusqu'à sa
charge utile.

**Les identifiants de ressource ne sont pas des adresses.** Les `0x00A0xxxx`
déroulés comme des modèles Real3D avec `model3d.py` échouent dès le premier
polygone, sur la norme de la normale de face.

**Une régularité n'est pas un format.** L'énumération des musiques se découpe
en 16/16 sans la moindre fausse note, et ce découpage est faux. Le champ ne
s'est montré que dans le `extu.b` du répartiteur. Une table qui confirme une
hypothèse sur tous ses éléments peut n'en confirmer qu'un cas particulier :
c'est le code qui dit le format, pas les données.

---

## Les ressources 2D de la Dreamcast, et l'écran-titre du 1998.06.05

Le port Dreamcast dessine tout son habillage — logos, menus, bannières,
police, staff roll — par un seul couple de fonctions et deux niveaux de
tables. Le mécanisme se lit entièrement dans `1ST_READ.BIN`, et il livre au
passage l'appariement MDL ↔ TEX que l'on obtenait jusqu'ici par la taille.

### L'enregistrement de ressource : 16 octets, et l'indice en clair

À la suite de chaque tableau de descripteurs de texture, dans la zone
`0x8C0E4000`–`0x8C0E9000`, se trouvent des enregistrements de 16 octets :

```
+0x00  u32  indice de l'entrée dans TEX_DAT.AFS
+0x04  u32  pointeur vers le tableau de descripteurs de texture
+0x08  u32  pointeur vers la liste de motifs
+0x0C  u32  mot de fin
```

**36 enregistrements**, et le premier champ est l'indice TEX écrit en clair.
Il remplace l'appariement par pavage de tailles : plus besoin de parcourir les
entrées MDL dans l'ordre en prenant la première entrée TEX encore libre, ni de
craindre le piège des deux costumes de même taille. La vérification est
immédiate — les six enregistrements de la banque `0x8C0E4A9C` portent 24, 25,
26, 28, 27, 29 ; les cinq de `0x8C0E4CC0` portent 101, 103, 102, 105, 104.

Il nomme aussi les banques que l'heuristique de taille laissait sans entrée :

| banque | entrées TEX |
|---|---|
| `0x8C0E64FC` | 81, 82, 83, 84, 85 |
| `0x8C0E6B14` | 57 |
| `0x8C0E7900` | 49 |
| `0x8C0E7C2C` | 93 |

### La liste de motifs : des enregistrements de 10 octets

Le pointeur `+0x08` mène à une liste de **motifs**, chacun un rectangle
découpé dans une des textures de la banque :

```
+0x00  u16  rang du descripteur dans le tableau de la banque
+0x02  u16  x
+0x04  u16  y
+0x06  u16  largeur
+0x08  u16  hauteur
```

Un motif se désigne par son **rang dans la liste**, pas par son adresse.

Ce qui établit le pas de 10 — et non 8 ou 16 — n'est pas la régularité
apparente mais le pavage : pour l'entrée TEX 16, la liste va de `0x8C0E5808`
à `0x8C0E5BC8`, soit 960 octets, **exactement 96 enregistrements**, et les
96 rectangles tombent dans les bornes du descripteur qu'ils citent, sans une
seule exception. Pour l'entrée TEX 97 : 1 220 octets, 122 enregistrements,
zéro hors bornes.

L'entrée TEX 16 est tout l'habillage de la façade :

| rangs | descripteur | contenu |
|---|---|---|
| 0–2, 9 | 2 | `Presented by SEGA`, AM2, ADX, `Copyright © 1996,1998 CRI` |
| **3–8** | **6–11** | **le logo de l'écran-titre, mosaïque 3×2 de tuiles 256×256** |
| 10–18 | 18 | `ARCADE`, `V.S.`, `INTERNET`, `RANDOM NETWORK`, `SURVIVAL`, `TRAINING VS`, `OPTIONS` |
| **19–25** | **12–17** | **un second logo, inerte — voir plus bas** |
| 26–29 | 1 | bannières `RANKING`, `VICTORY STREAK`, `SURVIVAL MODE`, `BEST TIME` |
| 30–95 | 0, 3, 4, 5 | la police, les noms du roster, le staff roll |

### Les deux fonctions

| adresse | rôle |
|---|---|
| `0x8C02A23A` | `charge_ressource(enregistrement)` — pose la ressource **courante** |
| `0x8C029598` | `dessine(rang, x, y)` — le rang est dans **R4**, x dans R5, y dans R6 |

`dessine` ne reçoit pas la ressource : elle travaille sur celle que le dernier
`charge_ressource` a posée. Toute lecture de ces appels doit donc suivre
l'**ordre d'exécution**, pas seulement le graphe.

L'établissement tient en une fonction, `0x8C019CBC` :

```
mov.l #0x8C0E5BC8,R4 ; jsr @Rn      charge la ressource de l'écran-titre
mov #3,R4 ; jsr @Rn   (x=0,   y=0)
mov #4,R4 ; jsr @Rn   (x=256, y=0)
mov #5,R4 ; jsr @Rn   (x=512, y=0)
mov #6,R4 ; jsr @Rn   (x=0,   y=256)
mov #7,R4 ; jsr @Rn   (x=256, y=256)
mov #8,R4 ; jsr @Rn   (x=512, y=256)
```

Six rangs, six positions : la mosaïque 3×2 de 768×512 du logo. Les positions
recoupent le découpage des tuiles, obtenu séparément par le décodage des
textures.

### Le logo « 1998.06.05 SPECIAL VERSION »

Les descripteurs **12 à 17** de la banque `0x8C0E56C8` décrivent six tuiles de
256×256 en ARGB1555 non compressé, à `0x615800`–`0x6B5800` de `TEX_DAT.AFS`,
786 432 octets en tout. Assemblées, elles donnent un second écran-titre :
le même logo `FV2 / FIGHTING VIPERS 2` sur fond rouge au lieu de noir, sans le
`™`, et portant deux lignes supplémentaires — **`1998.06.05  SPECIAL VERSION`**.

C'est l'écran-titre de la version événementielle de juin 1998 de la borne
Model 3, resté entier sur le disque Dreamcast de 2001.

Ce n'est pas du rebut collé après le tableau. Les six descripteurs sont dans
l'unique tableau de l'entrée 16, qui pave l'entrée à l'octet près
(2 566 144 = 2 566 144), donc les tuiles sont téléversées en VRAM avec les
autres à chaque affichage de la façade. Et elles ont leurs **motifs déclarés**,
rangs 19 à 25, au même format et avec le même découpage plein cadre que les
six du logo retail.

**Rien ne les dessine.** Le relevé est complet, et il est fermé par trois
mesures qui ne laissent pas d'angle mort :

*Les sites qui touchent la ressource.* Le littéral `0x8C0E5BC8` apparaît
**exactement 11 fois** dans le fichier, et Ghidra les voit toutes : il n'existe
aucun pool caché dans la partie non désassemblée. Treize sites s'en servent,
tous lus. Sept ne font qu'un `f(1, ressource)` d'enregistrement. Les six
autres dessinent, et voici tous les rangs qu'elles demandent :

| fonction | rangs |
|---|---|
| `0x8C019CBC`, `0x8C01CBC8` | 3, 4, 5, 6, 7, 8 |
| `0x8C019D18` | 17, 18 |
| `0x8C01CC28` | 0, 1, 83, puis une table (ci-dessous) |
| `0x8C0A6874` | 26, 27, 28, 29, 31, 33 |

*L'aiguillage de l'écran-titre.* `0x8C020C24` est une machine à états : une
chaîne de `cmp/eq` sur un état lu en RAM, cases 0 à 7 et 11 à 15. Quatre
états — **0, 3, 5 et 7** — entrent dans le bloc du logo, et les quatre
chargent la **même adresse constante** depuis le pool, `0x8C019CBC`, suivie
d'un `jsr`. Le dessineur n'est pas choisi par un index dans une table de
variantes, ni par un drapeau : il n'existe aucun créneau où une version
spéciale pourrait se brancher. Le trou des états 8, 9 et 10 n'est pas une
amputation — ils sont traités par un aiguillage voisin de la même famille.

*Le seul rang calculé.* Dans `0x8C01CC28`, la branche `param ≥ 16` lit son
rang par `mov.w @(R0,R10),R4`, ce que le décompilateur rend relatif au cadre
de pile. La base n'est pas en RAM : le prologue recopie **trois tables
statiques de 20 octets** sur la pile, par trois appels au `memcpy` du jeu.

| source | rôle | contenu |
|---|---|---|
| `0x8C0CCC74` | rang | 79, 80, 81, 82, 84, 85, 86, 87, 88, 89 |
| `0x8C0CCC4C` | x | 185, 170, 170, 170, 172, 172, 172, 173, 172, 129 |
| `0x8C0CCC60` | y | 212, 187, 158, 137, 152, 152, 152, 168, 57, 212 |

Les rangs 79 à 89 pointent les descripteurs 3, 4 et 5 : les planches du
**staff roll**. Aucune valeur entre 19 et 25.

Enfin, aucune chaîne : `1998.06.05`, `19980605`, `SPECIAL`, `EVENT`,
`LIMITED`, `GABBA`, et leurs équivalents japonais `特別版`, `スペシャル`,
`イベント`, balayés en latin-1, UTF-16LE et Shift-JIS sur les
**721 012 628 octets** de l'image `.cdi` entière, bourrage compris — zéro
occurrence. Ce n'était pas une piste sérieuse : les archives AFS n'ont aucun
bloc de noms (le mot qui suit la table vaut `(0, 0)`), aucune texture du
disque ne porte de nom, et tout le texte à l'écran est en image.

**Conclusion.** L'image, ses six descripteurs et ses sept motifs sont sur le
disque, complets et conformes. L'ordre de les dessiner a été retiré, et il
n'en reste aucune trace exécutable. Douze octets séparent les deux
écrans-titres : les six immédiats `mov #3..8,R4` de `0x8C019CBC` et les six de
`0x8C01CBC8`.

---

## La troisième entrée de chaque combattant : un modèle de moindre détail

Chaque combattant occupe plusieurs entrées de `MDL_DAT.AFS`, et l'une d'elles est
nettement plus petite que les autres. Son rôle était porté ici comme non tranché —
armure brisée ou niveau de détail. **C'est un niveau de détail**, et la mesure ne
demande pas d'ouvrir une seule image.

### Le test, et d'où il vient

Une texture est son contenu : deux entrées qui partagent leurs textures au pixel près
habillent le même personnage de la même façon. Reste à distinguer « moins détaillé »
de « sans armure », et c'est la version arcade qui donne le départage.

Sur la borne, Honey débarrassée de son armure fait apparaître **21 textures que le
modèle habillé ne montre jamais** — peau, sous-vêtement, torse (mesuré sur le portage
`Desktop\fv2-recomp`, en forçant `flag0` à 0x0F et en capturant le round suivant).

**Un modèle sans armure apporte donc des textures à lui. Un modèle de moindre détail
n'en apporte aucune.** Le nombre qui tranche est donc celui des textures propres, pas
celui des parties.

### Ce que donnent les 52 entrées appariées

| entrée | parties | textures | parent | ses parties | partagées | propres |
|---|---|---|---|---|---|---|
| 18 Bahn | 201 | 48 | 16 | 282 | 83 % | 4 |
| 25 Charlie | 147 | 42 | 23 | 226 | **100 %** | **0** |
| 38 Grace | 185 | 51 | 36 | 336 | 96 % | 2 |
| 42 Honey | 123 | 32 | 40 | 227 | **100 %** | **0** |
| 47 Jane | 141 | 32 | 45 | 232 | **100 %** | **0** |
| 54 Mahler | 98 | 25 | 52 | 200 | **100 %** | **0** |
| 59 Picky | 158 | 46 | 57 | 251 | 84 % | 7 |
| 63 Raxel | 145 | 30 | 61 | 266 | 93 % | 1 |
| 71 Emi | 146 | 45 | 69 | 367 | 97 % | 1 |

Neuf entrées, toutes entre 83 % et 100 % de textures reprises d'une entrée deux fois
plus détaillée, et **de 0 à 7 textures en propre**. Quatre n'en ont aucune. Aucune ne
s'approche des 21 que l'arcade fait apparaître quand l'armure tombe.

Le compte de parties va dans le même sens : 123 contre 227 pour Honey, 98 contre 200
pour Mahler, 146 contre 367 pour Emi. Une armure arrachée retire quelques pièces ; ici
c'est la moitié du modèle qui disparaît, textures inchangées.

### Ce que cela ne dit pas

**Dix entrées n'ont pas d'appariement TEX** (19, 22, 28, 29, 30, 35, 56, 60, 74, 77) et
sont restées hors de la mesure. B.M., Kuhn, Sanman, Del Sol et Tokio n'ont donc pas de
troisième entrée *dans ce relevé* ; la leur est peut-être parmi celles-là. Le pavage
exact ne les couvre pas, et l'enregistrement de ressource à 16 octets n'en parle pas
non plus — il ne décrit que les banques 2D.

**Les 1 à 7 textures propres de cinq d'entre elles** n'ont pas été regardées une par
une. Elles peuvent être un détail cuit pour le modèle réduit, ou une texture que le
parent n'échantillonne pas dans la capture. Rien ici ne le dit.

`role_entrees_reduites.py` refait toute la mesure.

---

## Le format de ruban, lu exactement

Le point qui bloquait l'export. L'ancien lecteur lisait le compte de l'en-tete
juste a **96,8 %**, et les 3,2 % d'echecs desordonnaient le sol et laissaient
des trous qu'il fallait reboucher a la main. Ce n'est plus une heuristique.

### Ce que contient une zone de rubans

Elle commence en `+0x50` et sa taille est annoncee en `+0x4C`. On y marche
d'element en element :

| element | taille | contenu |
|---|---|---|
| en-tête de ruban | 8 | `(code, compte)` |
| sommet | 32 | position 3f, puis `u` et `v` en `+0x18` et `+0x1C` |
| **renvoi** | 8 | `(0x5F……, ………)` |

**Le compte de l'en-tête compte les sommets ET les renvois.** C'est tout le
malentendu : un ruban annonce 18 et n'en stocke que 16, parce que deux de ses
éléments sont des renvois.

Le renvoi se reconnaît au **haut octet `0x5F`** de son premier mot. Le
marqueur est sûr : `0x5F000000` vaut 9,2·10¹⁸ en flottant, et les positions
tiennent dans ±2000 — aucun sommet ne peut être pris pour un renvoi.

Sa cible se lit dans les **24 bits de poids faible du second mot**, en entier
signé, comptés à reculons depuis la **fin** de l'enregistrement :

```
cible = adresse_du_renvoi + 8 + s24(second mot)
```

et elle tombe sur le début d'un sommet déjà stocké **n'importe où dans la
partie** — pas seulement dans le ruban courant.

### Les trois preuves

| contrainte | résultat |
|---|---|
| pavage exact des zones | **15 559 / 15 559** — 100,0 % |
| renvois résolus sur un sommet stocké | **141 909 / 141 909** — 100,000 % |
| normales unitaires | 370 392 / 374 016 — 99,03 % |

Trois contraintes indépendantes, sur les 77 entrées utiles de l'archive. Le
0,97 % de normales non unitaires n'est pas un défaut : ce sont les parties à
ColType 1, où les douze octets du milieu portent deux mots de couleur au lieu
d'une normale. Position et coordonnées de texture sont aux mêmes offsets dans
les deux formes, donc la géométrie se lit uniformément.

### Ce qui était faux, et pourquoi le sol se désordonnait

L'ancien lecteur avançait de 32 octets par sommet en balayant par mots de 4
jusqu'au suivant. Il sautait donc **par-dessus les renvois**, et arrivé au bout
de son compte il allait prendre des sommets du ruban **suivant**. D'où les
mauvais raccordements.

Deux lectures de ces notes étaient fausses, et le pavage les a écartées :

- Les « écarts de 40 et 48 octets entre sommets consécutifs, donc des mots
  d'état intercalés » sont simplement `32 + 8` et `32 + 16` : un sommet suivi
  d'un ou deux renvois.
- L'hypothèse du « ruban continué » — bit 5 du code, donc compte − 2 — ne
  gagne **rien** au test du pavage : 76,9 % avec elle comme sans elle. Elle
  rendait compte de l'écart de 2 par coïncidence, parce que beaucoup de rubans
  portent exactement deux renvois.

### Ce que ça change pour l'export

`export_decor.py` ne reconstitue plus rien. Ni symétrie d'ordre 4, ni
réplication de quart, ni fermeture de boucles d'arêtes, ni rejet de
prototypes : ces rustines compensaient les rubans ratés. Les treize décors
sortent avec **toutes leurs parties pavées exactement**.

| décor | MDL | parties | sommets | faces |
|---|---|---|---|---|
| TEST | 75 | 80 | 2 065 | 1 872 |
| WESTERN | 76 | 369 | 4 202 | 3 116 |
| AC_CARRIER | 0 | 318 | 4 563 | 3 347 |
| ROOM_00 | 60 | 58 | 1 979 | 1 119 |
| GREAT_BM | 35 | 152 | 2 887 | 2 467 |
| FURNACE | 34 | 293 | 4 911 | 2 980 |
| STORE | 68 | 221 | 3 962 | 2 537 |
| HANGAR | 39 | 513 | 4 722 | 3 076 |
| CAPSULE | 22 | 584 | 4 970 | 2 865 |
| DAM | 26 | 202 | 5 784 | 3 640 |
| TOWER | 74 | 340 | 5 090 | 2 768 |
| BUILDING | 19 | 354 | 6 355 | 3 468 |
| MUSEUM | 55 | 338 | 4 814 | 3 407 |



### La structure de groupe, au-dessus de la partie

Les parties d'un meme objet sont **contigues** : la zone de rubans de l'une
finit exactement ou commence l'en-tete de la suivante. Un ecart marque donc une
frontiere, et il n'y a aucune table d'offsets a chercher. Juste avant la
premiere partie d'un groupe, **24 octets** :

| champ | contenu |
|---|---|
| `+0x00` u32 | `1`, toujours |
| `+0x04` u32 | genre : `1`, `3` ou `5` |
| `+0x08` 3f | centre de la sphere englobante du **groupe** |
| `+0x14` f | son rayon |

et, sauf pour le premier groupe, **8 octets de lien** avant ce bloc :
`-0x08` vaut 0, `-0x04` porte `N`.

**Verification sur les 77 entrees utiles : 6 388 groupes, et les 24 octets qui
precedent chacun ont cette forme sans exception** — mot0 vaut 1 partout, le
genre ne prend que 1 (3 645 fois), 3 (2 734) ou 5 (9). La sphere du noeud
contient bien celles de ses parties.

`N` vaut zero pour le premier d'une **fratrie** et se repete ensuite. Sur le
decor d'entrainement : 202 pour les quatre emetteurs superposes du coin, 8 pour
les quatre faisceaux, et zero partout ailleurs. C'est la marque d'instances
repetees d'un meme objet.

Le decor d'entrainement se decoupe ainsi en **seize groupes** : quatre
assemblages emetteur + long faisceau, quatre emetteurs superposes au coin
(-6, -6), le sol, cinq parties sous le sol, une surface plate, quatre
faisceaux le long d'une arete, et le cylindre lointain.

**Ce que le groupe ne dit toujours pas : lesquels sont dessines.** Les quatre
assemblages places a des angles irreguliers portent le meme genre et la meme
forme de noeud que celui du coin, et `N` ne les separe pas non plus — le
premier emetteur du coin porte `N = 0` comme eux. La selection se fait encore
plus haut, ou a l'execution.

L'export s'en sert pour ce qu'elle donne vraiment : **un objet nomme par
groupe** dans l'OBJ, donc des emetteurs qu'on peut isoler et cacher un par un
dans Blender.

### Le mode d'adressage de texture, et ce qui ne se lit pas

Le mot TSP de chaque partie porte les bits **Flip UV** en 18-17 et **Clamp UV**
en 16-15. Sur le décor d'entraînement, la mesure est franche :

| bits | parties | plage de `u` |
|---|---|---|
| `flip=2`, `clamp=1` | 33 | 0 → **2,001**, et 0 → 9,95 pour les faisceaux |
| `flip=0`, `clamp=3` | 46 | 0 → 1,000 |

Ce ne sont donc pas des sens de pose mais des **modes d'adressage** : le bit 18
met `u` en répétition **miroir**. La texture 3 est employée dans les deux modes
— 8 parties en `clamp`, 16 en `mir` — et c'est ce qui fait qu'une tuile sur
deux paraît à l'envers quand on ignore le bit.

Replier les coordonnees telles quelles deformerait les **49,9 %** de triangles
qui enjambent une limite de tuile. L'export les **decoupe** donc sur les lignes
entieres de `u` et de `v`, puis replie chaque morceau, qui tient alors dans une
seule tuile. Toutes les coordonnees ecrites sont dans `[0,1]` : le miroir est
cuit dans la geometrie, et l'OBJ est juste sans aucun reglage dans Blender.
C'est ce qui compte, parce qu'un mode d'adressage pose a la main se perd au
premier reimport.

### Ce que l'entrée MDL ne dit pas : l'instanciation

Le décor d'entraînement contient **cinq** assemblages d'émetteurs : quatre
superposés à un seul coin, en (−6, −6), aux hauteurs 0,36 / 1,24 / 2,12 / 3,00
— et quatre autres à des angles irréguliers (15°, 141°, 220°, 225°), dont un au
centre du ring. Les en-têtes de partie de ces cinq assemblages sont
**identiques au cadre englobant près** : rien dans la partie ne dit lesquels
sont dessinés. La sélection se fait au-dessus, dans la structure de groupe
qu'on n'a pas établie.

Même chose pour les faisceaux : huit parties de texture 1 longent une arête du
carré sur 11,93 unités, huit autres filent jusqu'à `x = 1024`.

L'option `--anneau` d'`export_decor.py` reproduit ce que le jeu montre — on
garde le seul assemblage extérieur et on le réplique par rotations de 90° — et
c'est un **choix de modélisation, pas une lecture**. Le critère n'est pas codé
en dur : les textures 3 et 4 couvrent exactement les 56 parties des cinq
assemblages et rien d'autre, ce qui les identifie. Il a été mesuré sur `TEST`
seulement, donc l'option se refuse sur les autres décors plutôt que d'y jeter
de la géométrie légitime.

### Ce qui reste inconnu

**Le premier mot d'un renvoi.** Son haut octet vaut toujours `0x5F` et ses
24 bits de poids faible sont un multiple de 64, mais aucune convention
d'offset ne les fait tomber sur un sommet — 23 % au mieux, contre 100 % pour
le second mot. Il ne sert pas à la géométrie.

**Le groupement des parties.** Elles ne s'enchaînent pas par la taille de
zone : une chaîne s'arrête après six parties en moyenne, donc il existe une
structure de groupe au-dessus qu'on n'a pas établie. Le balayage par motif
reste sûr — les 15 559 parties qu'il trouve pavent toutes leur zone à l'octet
près, ce qu'un faux positif ne ferait pas.


### Le comportement du decor : ce qui est donnee, ce qui est code

Avant de convertir le decor d'entrainement vers le Model 3, il faut savoir ce
qu'il y a a reprendre. Mesure faite des deux cotes.

**Le bloc de `+0x20` n'est pas une collision propre a chaque decor.** Sur les
27 scenes de la Dreamcast, celui de `TEST` est identique a 502 octets sur 504 a
celui que partagent `GREAT_BM`, `FURNACE`, `CAPSULE`, `DAM`, `TOWER`,
`BUILDING`, les six `FINISH`, les sept `ADV_*` et `SELECT`. Seuls six decors en
ont un sur mesure : `WESTERN`, `AC_CARRIER`, `ROOM_00`, `STORE`, `HANGAR`,
`MUSEUM` (27 a 68 % d'identite). `TEST` prend donc le bloc **par defaut**.

Cote arcade, meme repartition — et le bloc de `TEST` y est le defaut dont une
section a ete ecrasee par une rampe de remplissage `0,01 ; 0,02 ; … 0,24`
(416 octets sur 504 identiques au defaut). Il n'y a donc **rien a extraire de
la Dreamcast** : l'arcade porte deja ce bloc, en vingt et un exemplaires.

Ce que le bloc EST reste non prouve : une famille de triplets de plans
normalises (±0,05, ±1,083, ±0,05). Cage ou collision, ca se tranchera par la
mesure en jeu, pas par la lecture.

**Les animations sont du code, pas de la donnee.** Chaque decor porte en
`+0x14` une fonction de mise a jour. Celle de `TEST` est `0x8C048878`, et c'est
la plus lourde des dix-sept : elle sauve `r8`-`r14` **et** `fr12`-`fr15`, lit un
compteur, teste un bit, appelle une fonction qui rend un flottant, et compare a
une table de flottants. C'est la que vivent la destruction des lasers et la
montee du ring.

**Et l'arcade a le meme crochet** : seize fonctions de decor au meme champ,
avec le creneau de `TEST` a zero. Il y a donc une place prete a recevoir une
fonction PowerPC — mais c'est une reimplementation, pas une extraction.

---

## Les outils

Scripts Python, sans dépendance, pour Windows.

| Fichier | Rôle |
|---|---|
| `mem.py` | lire et écrire la RAM Model 3 du processus en cours |
| `play.py` | lance le jeu en forçant personnage et/ou région |
| `roster.py` | applique et maintient le déblocage du roster complet |
| `extract_ram.py` | extrait l'image RAM d'une sauvegarde d'état |
| `dump_state.py` | énumère et extrait les blocs d'une sauvegarde d'état |
| `symbols.py` | reconstruit la carte de symboles depuis l'image RAM |
| `gzip_crom.py` | extrait et réinjecte le programme, qui est un fichier gzip |
| `displaylist.py` | décode la liste d'affichage : quels éléments sont dessinés |
| `dl_watch.py` | surveille des éléments graphiques en continu |
| `build_crom.py` | ré-entrelace les ROM du zip en CROM et en VROM, et redécoupe une CROM patchée en EPROM |
| `decors.py` | la table de décors des deux versions, et ce qui les sépare |
| `model3d.py` | déroule un modèle Real3D depuis le VROM, et dit si une adresse en est un |
| `cdi.py` | ouvre l'image Dreamcast et en sort les fichiers |
| `afs.py` | lit les archives AFS de la version Dreamcast |
| `nuage.py` | rend un nuage de points des modèles Dreamcast, sans décodeur |
| `textures_dc.py` | décode les textures Dreamcast — VQ, twiddle, trois formats de pixel — et apparie les entrées MDL et TEX |
| `geometrie_dc.py` | sort la géométrie d'une entrée MDL en OBJ, avec ses deux formes de sommet |
| `retrouver.py` | retrouve une texture extraite parmi les 3 700 du disque, par signature |
| `fermer_trous.py` | referme les boucles d'arêtes de bord d'un OBJ, et répète aux quatre quadrants |
| `rendu_dessus.py` | rastérise un OBJ vu de dessus — juger une extraction sans ouvrir Blender |
| `rendu_face.py` | le même, vu de face |
| `planche_dc.py` | planche contact de toutes les textures d'une entrée |
| `sortir_textures.py` | sort les textures d'une entrée dans un dossier, une par fichier |
| `apercu_entrees.py` | toutes les entrées de personnage sur une image, pour identifier |
| `role_entrees_reduites.py` | à quoi sert la troisième entrée, plus petite, de chaque combattant |
| `desas_sh4.py` | désassembleur SH-4 : lit une adresse sans demander que ce soit du code |
| `tables_sh4.py` | quatre découvreurs — qui charge un littéral, qui saute ici, les tables de `BRAF`, et le graphe d'appels remonté |
| `decor_vers_entree.py` | fait voter un dossier de dump pour trouver l'entrée MDL d'un décor |
| `rubans_dc.py` | le format de ruban, lu exactement — en-tête, sommet, renvoi |
| `export_decor.py` | sort un décor en OBJ + MTL + textures ; `--anneau` réplique les émetteurs |
| `vers_real3d.py` | convertit un décor au format Real3D du Model 3, et se relit pour le prouver |
| `importer_blender.py` | à lancer DANS Blender : pose les modes d'adressage et la transparence |
| `gdb_flycast.py` | client GDB distant pour Flycast, en bibliothèque standard |

Cinq lanceurs `.cmd` enchaînent ce qu'il faut, sans ligne à recopier :
**Reconstruire les ROM arcade**, **Ouvrir le disque Dreamcast**,
**Table des décors**, **Profil des modèles Dreamcast**,
**Sonder le binaire Dreamcast**. Les chemins par défaut
du zip MAME et de l'image Dreamcast se surchargent par les variables
d'environnement `FV2_ZIP` et `FV2_CDI`.

`symbols.csv` est réinjectable dans un projet Ghidra pour retrouver les noms
d'origine plutôt que des étiquettes automatiques.


---

## La conversion au format Real3D

Les deux formats disent la meme chose autrement :

| | Dreamcast (PowerVR2) | Model 3 (Real3D) |
|---|---|---|
| groupement | ruban de triangles | polygones independants |
| sommet | 32 octets, flottants | 4 mots, virgule fixe |
| position | 3 x float32 | 3 x 24 bits, **13.11** |
| normale | 3 x float32 unitaires | 3 octets, `(2b+1)/255` |
| coordonnees | 2 x float32 | 2 x 16 bits **non signes**, en 1/8 texel |
| etat | mots TA pre-cuits | 7 mots d'en-tete par polygone |

### Trois pieges, et comment ils se levent

**L'echelle.** Elle est la meme des deux cotes, ce qui evite le piege
principal. Mesure : sur les 17 champs de camera de l'enregistrement de `TEST`,
**12 sont identiques au bit pres** entre les deux versions (5,0 ; 3,0 ; 0,3 ;
1,0 ; 0,8 ; 0,00408). Seul le recul differe, 2,70 contre 2,80. Aucune mise a
l'echelle n'est donc appliquee.

**La virgule fixe est du 13.11, pas du 17.7.** `r3d_scene.cpp` :

```c
vertex_scale = board.stepping > 0x10 ? 1.0f / 2048.0f : 1.0f / 128.0f;
```

Fighting Vipers 2 est Step 2.0, donc 2048 : portee +-4096 unites, resolution
1/2048. Le commentaire d'en-tete du meme fichier decrit le cas Step 1.0 ; s'y
fier donnerait un decor seize fois trop grand.

**Les coordonnees de texture sont non signees**, or celles de la Dreamcast
descendent sous zero -- le cylindre lointain va de -6 a 0 en `v`. On decale donc
la partie entiere d'un nombre **pair** de tuiles : la repetition en miroir a
pour periode deux tuiles, donc un decalage pair laisse le motif identique. Il
n'y a rien a decouper ici, contrairement a l'export OBJ, parce que le Real3D
sait mirrorer tout seul (bits 0-1 du mot 2 de l'en-tete).

### Les rubans deviennent des polygones qui partagent leurs sommets

Le mot 0 de l'en-tete porte en bits 0-3 les sommets repris du polygone
precedent. Un ruban se traduit donc : premier triangle complet, puis **un seul
sommet** par triangle, en reprenant les sommets 1 et 2 (masque `0b0110`).

Sur le decor d'entrainement, **83,9 %** des 3 184 triangles reprennent deux
sommets : 39 129 mots au lieu de 60 497, soit **156 516 octets** contre 241 988.

Il faut pour cela marcher sur la suite du ruban et non sur une liste de
triangles deja orientee : l'orientation alterne dans un ruban, et l'inversion
rompt la continuite dont depend le partage. Le sens ne se perd pas pour autant,
le polygone etant marque double face avec sa normale posee explicitement.

### La preuve : la relecture

Le script relit ses propres mots comme le fait `r3d_scene.cpp` et compare a la
source. Une erreur de virgule fixe, de masque de partage ou d'echelle de
coordonnees ne se verrait nulle part ailleurs.

| | ecart maximal | pas de quantification |
|---|---|---|
| position | **0,000244** unite | 0,000488 (13.11) |
| coordonnee de texture | **0,000486** | 0,000488 (1/8 texel sur 256) |

Les deux sont **au plancher** : l'arrondi est optimal, la conversion est exacte
a la precision du format. Et l'OBJ reconstruit a partir des mots relus rend la
meme image que l'export direct.

### Les noeuds de culling

Un noeud ne fait pas huit mots mais **dix** sur ce materiel. `r3d_scene.cpp` :

```c
node_shift = board.stepping > 0x10 ? 2 : 0;
```

Les deux mots supplementaires sont en 1 et 2 — une echelle et un decalage de
planche de texture — et tout le reste glisse d'autant. Le commentaire d'en-tete
decrit la disposition du Step 1.0.

La forme employee n'est pas deduite du commentaire mais **relevee dans la RAM
de culling d'une sauvegarde d'etat**, ou 21 829 noeuds designent un modele :

| mot | contenu | valeur posee |
|---|---|---|
| 0 | `0x12` | type 2, plus le bit 4 : une **translation** en mots 4-6, pas une matrice |
| 1, 2 | echelle, planche | 0 |
| 3 | matrice, niveau de detail | 0 |
| 4-6 | translation | 0, 0, 0 — la geometrie est deja en coordonnees du monde |
| 7 | enfant | adresse du modele, **bits 24-26 a 1** |
| 8 | frere | le noeud suivant, ou `0x01000000` pour le dernier |
| 9 | rayons | melange en haut, culling en bas, en flottants 16 bits |

Le rayon etant compte depuis l'origine et non depuis le centre du groupe, il
est conservateur et non optimal — mais juste, et le decor est statique.

**Le flottant 16 bits** se verifie contre son decodeur : l'encodeur rend
`0xF690` pour 0,2051, qui est **exactement** une des valeurs lues dans les
noeuds du jeu.

**La liste de polygones ne finit pas sur un mot nul** mais sur le **bit 2 du
mot 1** du dernier polygone : `if (h[1] & 4) break;`. Le test sur `h[6] == 0`
n'est qu'un garde-fou, et un unique mot nul ne le declenche pas — il serait
relu comme un en-tete a cheval sur la liste suivante, dont le mot 6 n'est pas
nul.

Le decor d'entrainement donne **36 groupes**, donc 36 noeuds de 10 mots, soit
1 440 octets, et 156 512 octets de polygones. Les deux vont dans des memoires
differentes : les modeles en RAM de polygones (base `0x60000`, au-dessus du
mot `0x58FC5` ou s'arrete le jeu), les noeuds en RAM de culling basse (base
`0x80000`, au-dessus de `0x79797`). `culling()` et `model()` lisent le meme
nombre dans deux memoires distinctes.

**La relecture passe toujours** : 3 184 polygones relus sur 3 184 emis, et
l'OBJ reconstruit depuis les mots rend la meme image que l'export direct.

### Le viewport et la table de matrices

Le point d'entree de la scene est `viewport(0x800000)` — la RAM de culling
**haute**, pas la basse. `culling()` fait la correspondance :

```c
if (addr >= 0x800000 && addr < 0x840000) return cull_hi + (addr & 0x3FFFF);
if (addr < 0x100000) return cull_lo + addr;
```

Le viewport pose ici est **copie de celui que le jeu ecrit en `0x800000`**,
releve dans la sauvegarde d'etat : frustum symetrique a 45 degres
(`0,382683 = sin 22,5`), plein ecran 495x384, lumiere en face, pas de
brouillard. Trois mots seulement changent — l'enfant, la table de matrices et
celle des niveaux de detail — et le viewport suivant est coupe a `0x01000000`
pour que la scene ne contienne que celle-ci.

**La table de matrices** tient douze flottants par entree : la translation en
tete, puis la 3x3 **par rangees**. Les deux premieres sont relevees, pas
inventees :

| | translation | rangees |
|---|---|---|
| matrice 0 | (0, 0, 0) | permutation d'axes : (0,0,−1), (1,0,0), (0,−1,0) |
| matrice 1 | **(0, −0,6, −3,1)** | identite |

La 0 est celle que le viewport applique toujours (`mult_matrix(0)`). La 1 est
le **recul de camera**, ce qui recoupe les 2,80 et 3,00 de l'enregistrement de
decor — une confirmation de plus que les deux versions partagent l'echelle.

La **table de niveaux de detail** est elle aussi relevee : quatre couples
(taille de suppression, facteur de melange), dont le dernier a une taille
nulle, donc `lod_scale >= lod_del(3)` passe toujours et rien n'est supprime.

Le **noeud racine** reprend la forme de celui que le jeu pose en `0x800030` :
type 1, matrice 1 dans le mot 3, rayons satures a `0x7FFF7FFF`. Son enfant est
la chaine des noeuds de groupe.

### La scene se parcourt

Le script marche sa propre scene comme le ferait le moteur, en partant du
viewport : **37 noeuds visites, 36 modeles atteints sur 36**. Un pointeur faux,
un genre mal pose dans les bits 24-26 ou un frere mal chaine se verrait la.

La scene complete du decor d'entrainement tient dans trois memoires :

| memoire | contenu | base | taille |
|---|---|---|---|
| RAM de polygones | 36 listes de polygones | mot `0x60000` | 156 512 octets |
| RAM de culling basse | racine + 36 noeuds | mot `0x80000` | 1 480 octets |
| RAM de culling haute | viewport, matrices, LOD | mot `0x8000` | 288 octets |

Les trois bases sont au-dessus de ce que le jeu occupe (`0x58FC5`, `0x79797`,
`0x4DF0`).

### Ce qui n'est pas fait

- **Les niveaux de detail ne sont pas generes** : seul le niveau 0 de chaque
  texture est ecrit dans la planche.
- **Aucune ROM n'est touchee.** Le script produit des octets dans
  `real3d/<NOM>/`, rien d'autre.
- Le placement dans la planche suppose une zone libre ; l'occupation reelle de
  la RAM de textures n'a pas ete relevee.


## L'éclairage : il n'y en a pas, la couleur est peinte dans le sommet

Le décor converti arrivait avec un sol **presque blanc** au lieu du gris de la
Dreamcast. La cause n'était pas un réglage de lumière mal choisi : c'était
d'avoir cherché une lumière là où il n'y en a pas.

**Le PCW décide.** Le premier mot de l'en-tête d'une partie (`+0x00`) est le
*Parameter Control Word* du PowerVR, et ses bits 4-5 portent le `ColType`. Il
partage l'archive en deux familles, sans une exception sur **374 016 sommets** :

| `PCW & 0xFF` | ColType | parties | sommets | normale unitaire | deux ARGB égaux |
|---|---|---|---|---|---|
| `0x1c`, `0x1d`, `0x9c` | **1** | 826 | 10 875 | **0,00 %** | **100,00 %** |
| `0x2c`, `0x2d`, `0xac` | 2 | 7 254 | 204 647 | 99,98 % | 0,00 % |
| `0x3c`, `0x3d`, `0xbc` | 3 | 7 479 | 158 494 | 100,00 % | 0,00 % |

Les douze octets entre la position et les coordonnées de texture ne sont donc
**pas toujours une normale**. En ColType 1 ils valent :

    +0x0C   normale empaquetée, trois octets signés /127, quatrième octet nul
    +0x10   couleur de base    ARGB8888
    +0x14   couleur d'offset   ARGB8888, toujours ÉGALE à la précédente

La normale empaquetée est unitaire à **100,00 %**, l'alpha vaut 255 partout,
**95,12 %** des couleurs sont exactement neutres (R = G = B) et 97,5 % le sont à
huit niveaux près. La luminance couvre toute la plage, du noir au blanc.

Autrement dit : **pour ces parties la Dreamcast ne calcule rien.** L'ombre du
sol est peinte sommet par sommet dans la donnée. Le sol et le dessous du sol du
décor d'entraînement sont tous deux en ColType 1.

**L'erreur précédente, et pourquoi elle était invisible.** Chaque partie porte
en `+0x28` neuf flottants, qui se lisent `alpha | Face Color ARGB | Face Offset
Color ARGB` — le second quadruplet a toujours un alpha nul, ce qui l'identifie.
On en avait tiré une ambiante de viewport. Or ces deux couleurs de face **ne
servent qu'aux ColType 2 et 3** : en ColType 1 le sommet les remplace et elles
sont mortes. Le sol portait `1,5 / 1,6 / 1,63` — de la donnée morte, au-dessus
de 1, qui saturait le terme d'éclairage et blanchissait tout. Et le lecteur de
sommets, lui, lisait ces douze octets en flottants, obtenait `NaN`, et jetait la
couleur en la remplaçant par un `+Y`.

**Le pendant exact sur Model 3.** Le Real3D a l'*ombrage fixe* : un octet
d'intensité par sommet, lu à la place du produit scalaire.

    h[1] bit 5 posé, bit 3 effacé    fixed_shading = (h[1] & 0x20) && !smooth
    h[0] bit 7 posé                  fixed_shade = (d[0] & 0xFF) / 255, NON signé
    h[0] bits 26-31 nuls             le spéculaire qu'allume le bit 7 n'ajoute rien
    viewport : soleil 1, ambiante 0  li = soleil * intensité + ambiante = l'octet

Le gris de la Dreamcast arrive donc à l'écran sans rien y ajouter, et les
sommets partagés le gardent : le moteur copie la structure entière
(`v[j] = prev[i]`), l'ombre comprise.

**Ce qui reste ouvert.** Les parties à ColType 2 et 3 — les émetteurs, les
faisceaux — portent de vraies normales, et la Dreamcast en tire une intensité à
l'exécution. Le vecteur de lumière n'est pas dans l'exécutable : les 61
occurrences de `FIPR` ne chargent aucune constante unitaire, et les globales
qu'elles lisent sont en BSS. Faute de l'avoir, ces parties sont rendues **à
plat** à leur Face Color (bit 16 du mot 6, « pas d'éclairage »). C'est un
a-plat juste plutôt qu'un ombrage inventé — mais c'est une approximation, et la
seule du décor.

Mesure finale sur le décor d'entraînement : 362 polygones en ombrage fixe,
octets d'ombre étalés de 0 à 255, moyenne 92 pour le sol et 52 pour le dessous.

### Trois défauts vus à l'écran, et ce que chacun était

Le décor converti a été affiché dans le port recompilé par un crochet qui
remplace la scène du jeu par celle d'ici. Trois défauts sont apparus, dans cet
ordre, et aucun ne venait de la géométrie.

**Le sol presque blanc.** L'éclairage n'existe pas pour ces parties : voir la
section précédente. La couleur est peinte dans le sommet, et le bloc de
flottants dont on avait tiré une ambiante était de la donnée morte.

**On était dehors, sous le cylindre.** Le recul de caméra se prenait sur un
percentile à 0,9 des rayons de groupe, pour écarter l'enveloppe. Mais le
lointain du décor d'entraînement n'est pas UN groupe, il y en a **cinq** :
l'enveloppe à 1 000 et quatre grappes d'émetteurs à ~1 020. Le percentile
tombait dessus et la caméra se posait à 2 470 unités. Le décor utile se mesure
ainsi, par groupe :

| groupe | contenu | rayon | y |
|---|---|---|---|
| 8 | le sol, texture 0 | 4,78 | ≈ −0,1 |
| 9 | le dessous, texture 5 | 10,12 | −5,48 … 0 |
| 4-7, 11-14 | émetteurs et faisceaux du ring | 8,6 – 9,6 | 0 … 3,4 |
| 0-3 | les quatre grappes lointaines | ≈ 1 020 | ±1,4 |
| 15 | l'enveloppe, texture 2 | 1 000 | ±500 |

On garde désormais ce qui tient dans **dix fois la médiane** des rayons, soit
10,12 : deux ordres de grandeur séparent le décor de ce qui l'entoure, aucun
seuil n'est à régler à la main.

**Les émetteurs empilés d'un seul côté.** La Dreamcast ne stocke qu'un coin et
réplique les trois autres à l'exécution — c'est la chaîne de fratrie décrite
plus haut (`N = 202` pour les émetteurs, `8` pour les faisceaux). Il fallait
convertir avec `--anneau`, qui écarte d'abord les grappes parasites du centre
puis fait tourner le coin extérieur d'un quart de tour quatre fois : les
émetteurs passent de 704 à 1 408 polygones, la scène de 16 à 36 groupes.

**Les faisceaux en barres rouges opaques.** Les **bits 0-2 du mot 6** sont
« texture alpha », et sans eux le rendu fait `t.a = 1` : la texture est bien
échantillonnée, son alpha est jeté. Le moteur ne teste que leur non-nullité.
Mesure sur la planche : la texture du faisceau est en RGBA4 et **65,6 % de ses
texels ont un alpha nul**, les autres 13, 14 ou 15 — un trait lumineux sur fond
vide, qu'on rendait sur fond plein.

Après ces trois corrections, le décor s'affiche : 3 184 polygones relus sur
3 184 émis, 36 modèles atteints sur 36, et le texte de l'écran d'avertissement
se lit **à travers** les faisceaux.

## La place pour la geometrie : le VROM n'est pas la bonne question

Le VROM est plein. Mesure sur les 64 Mio reconstitues : **aucun bloc de 2 Kio
n'est nul**, et a 512 octets il ne reste que 0,10 % de libre. Chercher a y
caser un decor de plus n'a pas d'issue.

Mais la geometrie n'a pas a y aller. `src/video/r3d_scene.cpp` tranche en une
ligne :

```c
return addr < 0x100000 ? poly + addr : vrom + addr;
```

Une adresse de modele fait 24 bits de **mots**, et **en dessous de `0x100000`
elle ne designe pas le VROM mais la RAM de polygones** — 4 Mio de RAM que le
processeur remplit au chargement. Un modele depose la s'adresse exactement
comme un modele de VROM.

Deux consequences. D'abord, les 4 premiers Mio du VROM ne sont **jamais**
atteignables comme donnees de modele : cette plage d'adresses est occupee par
la RAM de polygones. Ensuite, et c'est ce qui compte, il y a de la place
ailleurs.

### Ce qui est libre, mesure sur une sauvegarde d'etat

Le bloc `Real3D` d'une sauvegarde Supermodel porte le pool memoire dans cet
ordre (`Src/Model3/Real3D.cpp`) : culling bas 4 Mio, culling haut 1 Mio,
**RAM de polygones 4 Mio**, RAM de textures 8 Mio, FIFO de textures 1 Mio.

| memoire | taille | dernier mot employe | libre au-dessus |
|---|---|---|---|
| **RAM de polygones** | 4 Mio | `0x58FC5` | **2,6 Mio** |
| culling bas | 4 Mio | `0x79797` | 2,1 Mio |
| culling haut | 1 Mio | `0x4DF0` | 0,9 Mio |
| RAM de textures | 8 Mio | `0x1FEFF7` | serre, voir plus bas |
| VROM | 64 Mio | — | ~0 |
| CROM banke | 64 Mio | — | **18,3 Mio**, dont 3,41 Mio d'un seul tenant |

Donc le chemin est : **la geometrie va en RAM de polygones**, ses noeuds de
culling en RAM de culling basse, et les octets source vivent dans le CROM
banke, ou il reste 18,3 Mio. Le VROM n'est pas touche.

### Ce qui reste serre

La **RAM de textures**. Elle fait 8 Mio, 67 % de ses mots sont non nuls et le
dernier employe est a `0x1FEFF7`, pres du sommet. Les sept textures du decor
d'entrainement pesent 416 Kio en texels 16 bits — deux de 256x256 et cinq de
128x128 — ce qui n'est pas enorme, mais la question n'est pas la capacite,
c'est le **pavage** : il faut des tuiles libres dans la planche.

Nuance qui joue en notre faveur, et qui n'est pas verifiee : les textures sont
chargees par decor, pas une fois pour toutes. Si c'est le cas, le budget a
tenir est celui d'un decor, et le decor d'entrainement est le plus leger des
treize. A mesurer avant de s'en rejouir.

---

## La routine qui recopie un modèle vers le Real3D

Cherchée parce que les octets écrits dans la ROM n'étaient encore allés nulle
part. Elle existe, et le jeu a déjà tout le mécanisme.

**Où est le code.** Le programme de Fighting Vipers 2 n'est pas dans le CROM
sous forme exécutable : c'est **un gzip** posé à l'offset 0 des ROM programme,
que l'amorce décompresse **en RAM à l'adresse 0** (897 285 octets compressés
pour 2 701 982). Tout ce qui suit se lit donc à ces adresses-là, en PowerPC
gros-boutiste — 2 314 `blr` et 1 471 `mflr r0` le confirment, contre zéro dans
l'autre sens.

**Comment un bloc atteint le Real3D.** Vu du PowerPC, `0x8Cxxxxxx` est la RAM
de culling basse, `0x8Exxxxxx` la haute, `0x98xxxxxx` la RAM de polygones, et
`0xC2000000` le port DMA du Real3D (source, destination, puis longueur en mots,
qui déclenche la copie).

    0x008FB0  f(dest, source, n mots)   l'aiguillage : si le Real3D a été
                                        trouvé sur le bus PCI (drapeau en
                                        0x580E88 bit 7) il saute au DMA du
                                        Real3D en 0x009A38, sinon à celui du
                                        pont hôte en 0x007110 (0xC1000000)
    0x008FC8  la même, variante qui attend la fin
    0x008FE0  l'attente : tourne sur 0x581320, efface le bit d'occupation
              en 0x581321, et accumule le temps passé dans 0x580E60

**Deux clients au-dessus.**

`0x032F60(liste, région)` est un **interpréteur de liste**. Il marche sur des
enregistrements `(destination, longueur en mots, puis les mots)`, terminés par
`-1`, et choisit la région selon la destination. Son second argument filtre :
0 ne charge que la RAM basse, 1 que la haute. Deux enveloppes l'appellent,
`0x033088` et `0x0330AC`. Les blocs passent par `0x032E68`, qui les découpe en
tranches de 0x10000 mots via un tampon de transit en **`0x798000`**.

`0x056814(indice de modèle)` est le **chargeur d'un modèle**, et c'est celui
qui répond à la question. Il lit deux tables dans le CROM :

| table | adresse | pas | contenu |
|---|---|---|---|
| A | `0xFFDCB000` | 8 | `+0` longueur en mots, `+4` adresse dans le **CROM banké** |
| B | `0xFFDFA000` | 4 | l'offset des nœuds de culling du modèle |

515 entrées non nulles. **La preuve que la table A est bien `(longueur,
adresse)` : sur les 313 couples d'indices consécutifs, `adresse + longueur × 4`
vaut l'adresse suivante 313 fois sur 313 — 100 %.** Les modèles sont donc posés
bout à bout, de `0xFF002000` à `0xFF3070C0`, soit 3,02 Mio, et chacun fait de
0x4C à 0x16DC mots. Les écarts de la table B sont tous des multiples de 40
octets, soit **dix mots — la taille d'un nœud de culling** à `node_shift = 2`,
exactement celle que notre conversion émet.

Le chargeur assemble les nœuds dans le tampon de transit en les **relocalisant**
par un curseur de RAM de polygones tenu en `0x580D44`, envoie `n × 10` mots de
nœuds vers `0x8C000000 | (offset × 4)`, puis les polygones vers
`0x98000000 | (curseur × 4)` par `0x056A98`, qui découpe en tranches de 0x8000
mots. Au-dessus, une boucle lit une liste d'indices de modèle sur 16 bits,
terminée par une valeur négative.

**Ce que ça change pour le portage.** Le jeu ne charge pas des *scènes* mais
des *modèles*, un par un, en relocalisant leurs nœuds. Notre bloc est
aujourd'hui une scène entière (viewport, nœuds, polygones) à adresses figées :
pour que le jeu aille le chercher tout seul, il faut l'émettre **au format de
la table A** — un modèle par groupe, longueur et adresse dans le CROM banké,
nœuds dans la table B — et non comme un bloc unique. La place est là : les
modèles d'origine s'arrêtent à `0xFF3070C0` et notre bloc est écrit en
`0xFF498000`.

### La liste d'indices de modèles : il n'y en a qu'une, et elle est statique

La boucle qui appelle `0x056814` lit des indices sur 16 bits, terminés par une
valeur négative. On a cherché une liste par décor. **Il n'y en a pas**, et
c'est le résultat : trois fonctions seulement appellent le chargeur de modèle.

    0x0567AC(liste)   met le curseur de RAM de polygones a 0x10000, puis charge
    0x056CCC(liste)   met le curseur a 0, puis charge
    0x056B6x          charge TOUT : il lit le compte en 0xFFDC5000 (5 298) et
                      boucle sur les indices, en sautant les longueurs nulles

`0x0567AC` n'a qu'un appelant, et il lui passe une constante : **`0x00082C00`**,
en RAM, c'est-à-dire dans l'image du programme. Rien n'écrit à cette adresse —
un seul site du programme la compose, celui de l'appel. La liste est donc
**statique** : 450 indices, de 4848 à 5297, soit exactement les derniers de la
table (le compte vaut 5 298). Un balayage de toute l'image à la recherche
d'autres suites d'indices valides terminées par un négatif n'en trouve aucune
autre.

**Ce que la mesure donne alors**, en croisant la table A :

| modèles | où, dans le CROM | taille | chargés par | curseur |
|---|---|---|---|---|
| 4848-5297 (450) | **fixe**, `0xFFA82000`-`0xFFBA5F18` | 1,14 Mio | `0x0567AC` | mot `0x10000` |
| 0-4847 (525 non vides) | **banké**, `0xFF002000`-`0xFF51FEF4` | 5,1 Mio | `0x056CCC` | mot 0, fenêtre de 256 Kio |

Les 450 tiennent largement : 1,14 Mio dans une RAM de polygones de 4 Mio, et il
reste 2,61 Mio après eux. Le plus gros des autres fait 38 Kio, et leur curseur
part de zéro avec 256 Kio devant lui.

**La conclusion.** Le décor ne choisit pas ses modèles : **ils sont tous
résidents**, chargés une fois pour toutes, et le banké ne sert qu'aux
personnages, échangés un par un. La sélection par décor ne se fait donc pas
ici — elle se fait plus haut, dans la **liste de culling** que lit `0x032F60`,
dont les nœuds désignent quels modèles l'arbre atteint.

**Ce qu'il faut faire, du coup.** Pas ajouter une liste : ajouter des entrées
de table. Poser la géométrie du décor d'entraînement comme des modèles —
longueur et adresse dans la table A, nœuds dans la table B —, étendre la liste
statique de `0x00082C00`, et écrire la liste de culling du décor. La place est
là, et au bon endroit : **2,14 Mio libres dans le CROM fixe** entre le dernier
modèle résident (`0xFFBA5F18`) et la table A (`0xFFDCB000`), c'est-à-dire dans
la même région que les autres décors, sans banc à commuter.

Au passage, le bloc écrit aujourd'hui en `0xFF498000` ne mord sur aucun modèle :
sur les 5 298 entrées, **zéro** recouvre ses 158 408 octets. Il tombe dans un
trou de 2 071 616 octets du CROM banké. Mais il est du mauvais côté — c'est la
région des personnages.

### La liste de culling : neuf enregistrements, en 0xFFDF9800

Le pointeur passé à `0x032F60` remonte à `0x03277C`, qui le reçoit en argument
et l'envoie une fois au culling haut puis deux fois au bas. Son seul appelant
lui passe une **constante** : `lis r3,-0x20 ; addi r3,r3,-0x6800`, soit
**`0xFFDF9800`**, dans le CROM fixe, juste avant la table B.

L'interpréteur lit ses deux champs d'en-tête en `lwbrx`, donc **à l'envers des
octets**. Décodée ainsi, la liste tombe juste et se termine proprement sur `-1`
en `0xFFDF9CD8` — 1 244 octets en tout :

| destination | longueur | région | décalage effectif |
|---|---|---|---|
| `0x10` | 0x30 | 0x8E haut | mot 0 |
| `0x410` | 0x50 | 0x8E haut | mot 0x100 |
| `0x1410` | 0x01 | 0x8E haut | mot 0x500 |
| `0x8010` | 0x0C | 0x8E haut | mot 0x2000 |
| `0x80000` | 0x30 | 0x8C bas | mot 0x20000 |
| `0x80400` | 0x50 | 0x8C bas | mot 0x20100 |
| `0x81400` | 0x01 | 0x8C bas | mot 0x20500 |
| `0x88000` | 0x0C | 0x8C bas | mot 0x22000 |
| `0x100000` | 0x0A | 0x8C bas | mot 0x40000 |

Le décalage effectif n'est pas la destination telle quelle : juste avant
l'aiguillage, `addic. r31, r31, -0x10` **retranche 0x10** sur le chemin du
culling haut. Les adresses du Real3D étant en mots, on obtient 0, 0x100, 0x500
et 0x2000.

**La preuve que ce décodage est le bon** : le premier enregistrement est un
viewport, et ses propres pointeurs désignent les trois autres.

    mot 0x16 = 0x00802000   la table de matrices  -> l'enregistrement de 0x0C mots
    mot 0x17 = 0x00800100   la table de LOD       -> celui de 0x50 mots
    mot 0x02 = 0x04800500   le premier noeud      -> celui de 0x01 mot

Trois sur trois. Et le reste du viewport se lit au mot près dans la forme qu'on
avait reconstruite : `0x01` vaut `0x01000000` (pas de viewport suivant), `0x0A`
et `0x0B` valent 0,5, et `0x24` vaut `0x00004C00`, soit une ambiante de 76/255
= **0,298**.

**Le soleil de la borne.** Les mots `0x04`-`0x06` valent
**(0, −0,894427, 0,447214)** — un vecteur unitaire, −2/√5 et 1/√5 — et le mot
`0x07`, son intensité, vaut **0,600000**. C'est la lumière de l'arcade, mesurée
et non devinée. Elle ne remplace pas celle de la Dreamcast, qu'on n'a toujours
pas, mais elle donne un éclairage juste pour la borne.

**Ce que la liste n'est pas.** Elle est statique et unique, comme la liste de
modèles : elle ne décrit aucun décor en particulier. Elle pose le **squelette**
de la scène — le viewport, la table de LOD, la table de matrices — et un unique
mot à l'endroit où commence la liste de nœuds. Les quatre premiers
enregistrements sont recopiés à l'identique dans le culling bas, décalés de
0x20000 mots : c'est le **ping-pong** entre les deux moitiés. Le contenu réel,
lui, est écrit ailleurs, image par image : c'est la liste d'affichage que le
jeu construit en RAM.

### Qui remplit la liste de nœuds : six blocs, au démarrage

Le mot unique que la liste statique pose au mot `0x500` du culling haut n'est
pas rempli image par image comme on le supposait. Les nœuds de **tous** les
modèles sont chargés une fois, au démarrage, par un mécanisme à part.

`0x0330D0(bloc, indice de base)` lit un bloc dont l'en-tête porte **deux fois
le même compte** — et la fonction abandonne si les deux diffèrent, ce qui donne
un contrôle gratuit sur tout décodage. Elle range ensuite `compte` valeurs de
24 bits dans **une table en `0x3003CC`**, indexée par l'indice de modèle : c'est
l'adresse, en mots de RAM de culling, où vivent les nœuds de ce modèle. C'est
exactement la table que relit le chargeur de modèle `0x056814` pour savoir où
poser les siens. Puis elle passe **le reste du bloc** à `0x330AC`, qui l'écrit
comme une liste de culling.

Les blocs sont désignés par une table d'offsets en **`0xFFF10000`**, relatifs à
elle-même, terminée par `-1`, parcourue depuis `0x038C88`. Il y en a six :

| bloc | adresse | indices de modèle | destination | taille |
|---|---|---|---|---|
| 0 | `0xFFF10064` | 0 – 1486 | `0x100040` → mot `0x40010` | 128 Kio |
| 1 | `0xFFF315E0` | 1487 – 2584 | `0x120000` → mot `0x48000` | 541 Kio |
| 2 | `0xFFFB9BF8` | 2585 – 4239 | `0x1A8000` → mot `0x6A000` | 110 Kio |
| 3 | `0xFFFD6F2C` | 4240 – 4609 | `0x1C4000` → mot `0x71000` | 63 Kio |
| 4 | `0xFFFE7024` | 4610 – 4846 | `0x1D4000` → mot `0x75000` | 40 Kio |
| 5 | `0xFFFF1238` | 4847 – 5296 | `0x1E0000` → mot `0x78000` | 24 Kio |

**Trois preuves, et aucune n'est un ajustement.** Les deux comptes de l'en-tête
sont égaux dans les six blocs. Les blocs sont **contigus à l'octet près** : le
`-1` qui termine la liste de l'un tombe quatre octets avant le début du
suivant, six fois. Et dans chaque bloc, **la première adresse de la table vaut
exactement `destination / 4`** — six sur six. Les indices couverts vont de 0 à
5296, pour un compte de 5 298 en `0xFFDC5000`.

Chaque bloc n'a qu'**un seul** enregistrement de liste : la forêt de nœuds du
groupe part d'un bloc, d'un seul tenant. Dans les blocs 2 à 5 les adresses
avancent de dix mots en dix mots — un nœud par modèle ; dans le bloc 0 elles
avancent par multiples de dix, plusieurs nœuds par modèle.

**Ce qu'il reste à trouver.** Tout est résident : les modèles, leurs nœuds, et
la table qui dit où ils sont. Le décor n'est donc choisi qu'au tout dernier
maillon — le contenu du mot `0x800500`, la tête de la liste de nœuds que le
viewport désigne. C'est le seul endroit qui puisse encore varier.

**Ce que ça donne pour l'intégration.** Il ne faut toucher à aucun de ces
mécanismes : il faut les nourrir. Un septième bloc au même format — deux fois
le compte, les adresses de nœuds, puis un enregistrement de liste —, des
entrées dans les tables A et B pour la géométrie, et le décor devient un décor
comme les autres.

### Qui écrit le mot 0x800500 : personne en particulier, et tout le monde

La question était mal posée, et la réponse corrige ce qu'on avait supposé plus
haut. **Rien n'écrit ce mot en particulier** : le culling haut est reconstruit
en entier à chaque image, depuis un miroir en RAM.

**Deux chemins seulement atteignent `0x8E000000`.** Un balayage de tout le
programme ne trouve qu'un `oris` sur `0x8e00`, celui de l'interpréteur de liste
en `0x033020`. Le second chemin est caché dans une astuce.

`0x0053C0` prend **deux** arguments, pas trois : son premier acte est
`mr r5, r4`, qui écrase r5.

    0x0053C0(compte, index)
        destination = 0x8C000000 | (index << 2)
        source      = [0x580F9C] + ((index & ~0x800000) << 2)

Le `rlwinm r4, r4, 0, 9, 7` efface le **bit 23** de l'index, mais pour la source
seulement. Or `0x800000 << 2` vaut `0x2000000`, et `0x8C000000 | 0x2000000`
vaut `0x8E000000` : **le bit 23 de l'index fait basculer la destination du
culling bas vers le haut**, sans que `0x8E` apparaisse nulle part dans le code.
La fonction empile un descripteur de DMA chaîné de trois mots — longueur,
source, destination — dans une liste tenue par un curseur en `0x581074`, que
`0x00541C` referme par `0x98080000`.

**Le miroir.** `[0x580F9C]` est la base, en RAM, d'une copie de la RAM de
culling. Le curseur de fin, `0x580FA4`, est initialisé à **`0x800000`** en
`0x004F70` — c'est-à-dire « culling haut, mot 0 » — et avancé par les
constructeurs de la zone `0x006300`-`0x007000`, vingt-six fonctions qui lisent
la base pour y écrire. Puis, en `0x005080` :

    r4 = 0x800000
    r3 = [0x580FA4] - 0x800000        le nombre de mots ecrits cette image
    bl 0x0053C0

soit : recopier le miroir, du mot 0 jusqu'au curseur, vers le culling haut à
partir du mot 0. **Le viewport, la table de LOD, la table de matrices et la
liste de nœuds sont réécrits ensemble, chaque image.**

**La disposition d'exécution n'est pas celle du démarrage.** En `0x006310`, les
pointeurs du viewport sont rapiécés à `curseur + 0x30` et `curseur + 0x3A` : à
l'exécution les nœuds suivent immédiatement le viewport, alors que la liste
statique du démarrage les posait aux mots `0x100`, `0x500` et `0x2000`. Cette
liste-là n'est donc qu'un **état initial**, pas la disposition réelle.

**Ce que ça veut dire.** Le décor n'est pas choisi par un mot qu'on pourrait
réécrire : il est choisi par ce que le constructeur d'images met dans le
miroir. C'est là, dans `0x006300`-`0x007000`, qu'il faudra entrer pour qu'un
décor nouveau soit atteint — ou bien, plus simplement, ajouter nos modèles aux
tables et laisser le constructeur les référencer comme les autres.

## Où on en est, au 21 octobre 2026

Le décor d'entraînement de la Dreamcast **s'affiche** sur le Model 3 : 3 184
polygones, 36 modèles, sol gris, faisceaux translucides, validé à l'écran. Mais
c'est un **crochet** de l'émulateur qui l'affiche, pas le jeu.

**Ce qui est acquis, avec ses preuves.**

| quoi | où c'est écrit ici | la preuve |
|---|---|---|
| le format de ruban Dreamcast | « Le format de ruban, lu exactement » | 15 559 / 15 559 zones pavées |
| la structure de groupe | idem | 6 388 groupes, forme sans exception |
| la conversion Real3D | « La conversion au format Real3D » | relecture 3 184 / 3 184 au pas de quantification |
| l'éclairage : il n'y en a pas | « L'éclairage vient de la donnée » | 374 016 sommets, aucune exception |
| le chemin de chargement Real3D | « La routine qui recopie un modèle » | table A : 313 / 313 contiguïtés |
| les blocs de nœuds | « Qui remplit la liste de nœuds » | 6 / 6 contiguïtés, 6 / 6 `destination / 4` |
| la liste de culling | « La liste de culling » | les 3 pointeurs du viewport désignent les 3 autres enregistrements |

**La moitié qui manque, et ce qu'elle demande.** Le jeu ne va pas chercher nos
octets. Le relevé du chargement dit pourquoi c'est plus simple qu'on ne
craignait : **tout est résident**. Les 5 297 modèles, leurs nœuds et la table
qui dit où ils sont sont chargés une fois, au démarrage. Il n'y a donc aucun
mécanisme à détourner, seulement à nourrir :

1. émettre la géométrie **au format de la table A** — un modèle par groupe,
   longueur en mots et adresse — au lieu d'un bloc unique à adresses figées ;
2. leurs nœuds dans la table B, et un **septième bloc** au format des six
   autres (deux fois le compte, les adresses, un enregistrement de liste) ;
3. étendre la liste statique de `0x00082C00`.

La place est repérée et au bon endroit : **2,14 Mio libres dans le CROM fixe**
entre le dernier modèle résident (`0xFFBA5F18`) et la table A (`0xFFDCB000`) —
la même région que les autres décors, sans banc à commuter. Le bloc écrit
aujourd'hui en `0xFF498000` ne recouvre aucun modèle (zéro sur 5 298) mais il
est du mauvais côté, dans la région des personnages.

**Les trois autres fils ouverts.** La lumière des parties à ColType 2 et 3,
qui n'est pas dans l'exécutable Dreamcast et vit en RAM — celle de l'arcade,
elle, est mesurée. Les hitbox des lasers. Les deux animations du décor.

**Pour relancer l'affichage** : l'arbre isolé `Desktopv2-recomp-scene` et son
`VOIR LE DECOR CONVERTI.cmd`. Le port ne rend rien tant que sa fenêtre n'a pas
le premier plan — c'est ce qui a fait croire plusieurs fois que le crochet ne
se déclenchait pas.

## Le decor dans le jeu : le forcage du decor, et une erreur de lecture

Mesure le 22 octobre 2026, en faisant tourner le decor `TEST` dans le port.

**L'index du decor courant est l'octet `0x0058FD9F`**, et `TEST` vaut 0. Il
indexe la table des 27 enregistrements de `0x70` octets en `0x00075170`, dont
le `+0x00` pointe le nom : les 27 noms se lisent en clair. Seize sites
l'ecrivent, dont la demonstration d'attract, qui pose ses decors **en dur**
(`0x000B3C4` ecrit 21, `ADV_TOWER`) sans passer par le tireur.

**Le tireur est `0x0007111C`** : il prend un octet du generateur, le reduit
modulo 27, puis filtre par un masque de 27 octets en `0x004836FF` -- zero
autorise. Il n'est appele qu'au demarrage d'un combat, depuis `0x000711E4` et
`0x0007128C`.

Forcer le decor en reposant l'octet a chaque image **ne marche pas** : les
modeles d'un decor sont deja charges quand l'octet dit l'autre, et on obtient
le decor de l'un avec le sol de l'autre. Il faut forcer le CHOIX, une fois, en
patchant le tireur :

    0007111C   stwu r1,-0x20(r1)   ->   li r3,<n>
    00071120   mflr r0             ->   blr

**Ce que `TEST` donne a l'ecran.** Le combat force sur `TEST` donne les
combattants debout, leurs ombres, un plan blanc, et rien d'autre. Le `+0x0C` de
chaque enregistrement pointe huit identifiants de ressource :

|  | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| TEST | a02e08 | a02e0c | a02e05 | **00000000** | 0 | 0 | a10b02 | 0 |
| WESTERN | a02e08 | a02e0c | a02e05 | **a01001** | a02e0d | a02e0e | a10b02 | 0 |
| MUSEUM | a02e08 | a02e0c | a02e05 | **a0100a** | 0 | 0 | a10b03 | 0 |

### CORRECTION du 23 octobre 2026 : ces huit creneaux sont SONORES

Cette page a longtemps dit que le creneau 3 etait « la geometrie propre » et
que le ring absent etait exactement ce zero. **C'est faux**, et la preuve etait
deja dans cette meme page, quelques sections plus haut.

Le repartiteur Dreamcast `0x8C047C9E` extrait le **bas octet** de
l'identifiant et n'accepte que trois genres :

    cmp/eq #0xA9   effets sonores   -> anneau de commandes vers l'AICA
    cmp/eq #0xF0   MUSIQUE          -> 0x8C0479E8, lit adx_dat.afs
    cmp/eq #0xFF   une chaine ecrite a la main

Le creneau 3 de `TEST` sur Dreamcast vaut `0x001800F0` : genre `0xF0`, index
**24**. Et [la resolution des identifiants](#la-résolution-des-identifiants-de-ressource)
dit deja que les treize indices employes par la table des decors sont tous des
flux CRI ADX valides, celui du decor d'entrainement -- l'index 24 -- etant le
plus long de l'archive, 11,97 Mo.

Cote borne, les huit creneaux sont tous en `0x00A0….` ou `0x00A1….`, exactement
le prefixe des identifiants passes a `FUN_00007510`, le distributeur de sons --
celui qui joue `0x00A02E01` quand une armure casse.

**Les huit creneaux sont donc la bande-son du decor**, sur les deux machines :
musique au 3, effets aux autres. `TEST` n'a pas de musique sur la borne, voila
tout. Lui donner un « vrai creneau 3 » lui donnerait sa BGM, pas son ring.

Les creneaux 4 et 5, qui vont toujours par paire, ne sont pas davantage la
destruction : la Dreamcast ne les donne pas non plus a `TEST`, et son ring se
detruit ; ils manquent aussi a ROOM_00, GREAT_BM, STORE, CAPSULE et MUSEUM,
qui ont tous des murs destructibles.

**Ou un decor declare-t-il sa geometrie reste donc une question ouverte**, et
c'est la vraie question. Ce qui est certain est que ce n'est pas dans ces huit
mots.

**Comment l'erreur a tenu si longtemps.** Les trois premiers creneaux sont
identiques partout, le quatrieme est unique par decor, et celui de TEST vaut
zero pendant que son ring manque a l'ecran. La correlation etait parfaite. Elle
n'a jamais ete verifiee contre le repartiteur, qui etait pourtant lu et
consigne dans cette meme page.

**D'ou l'injection ADDITIVE.** Plutot que de remplacer la scene du jeu, le
port construit la sienne, puis, quand l'octet du decor vaut celui qu'on vise,
y ajoute nos modeles en composant les matrices :

    m.matrix = viewport.root * m.matrix;

`root` est la camera du jeu, monde vers vue ; nos modeles sont convertis avec
`--cam identite`, donc leur matrice est modele vers monde. Le jeu garde ses
combattants, ses ombres et son interface.

**Un piege, et il a coute une passe.** La planche de textures injectee
remplacait celle du jeu **globalement**. C'est juste quand on remplace toute la
scene, et faux quand on ajoute : les modeles du jeu gardent leurs coordonnees
mais vont les chercher dans une planche qui ne les contient pas. A l'ecran :
les vignettes de l'ecran de selection portant les bandes du ring, et des
combattants tout noirs. La planche doit etre choisie **par maillage**.

### Le ring dans le combat : huit sites a forcer, et l'echelle etait bonne

Le 23 octobre 2026, le decor d'entrainement de la Dreamcast tourne dans le
combat du port, avec les combattants dessus.

**Forcer le decor demande huit patches, pas un.** L'octet `0x0058FD9F` a seize
ecrivains. Le tireur `0x0007111C` n'en est qu'un, et il ne decide pas du decor
d'un combat : avec lui seul patche, le combat partait sur `DAM`. Les sept
autres chemins a couvrir sont des lectures indirectes, chacune relevee dans le
binaire avant d'etre remplacee par `li rN,<n>` :

    0007111C   stwu r1,-0x20(r1)      le tireur -> li r3,n ; blr
    00072CD0   lbz r0,4(r11)          la fiche de combat, table en 0x00483744
    00072FD8   lbz r0,0x27(r29)
    000732EC   lbz r0,0x27(r31)
    0000D2A0   lbz r3,-0x25c(r3)
    0000D54C   lbz r3,-0x25b(r3)
    000716B4   mr  r0,r30             le demarrage d'un combat
    00071748   lbz r0,0x1460(r9)      le demarrage d'un combat

Les ecrivains **en dur** sont laisses tranquilles -- l'attract pose 21, l'ecran
de selection 26 -- parce que les ecraser rendait le decor de l'un avec le sol
de l'autre.

**Ce que l'ecran a appris, et qu'aucune mesure ne donnait.** L'etape
intermediaire est celle qui a tout dit : le ring etait visible **pendant la
demonstration** mais pas pendant le combat. Cela prouvait d'un coup que
l'injection additive, la composition avec la camera du jeu et la planche par
maillage marchaient toutes les trois, et que le seul defaut restant etait le
choix du decor.

**L'echelle est bonne, sans facteur.** Les faisceaux arrivent a hauteur de
torse des combattants, le sol est plan, le ring est centre : l'unite de la
Dreamcast est celle de la borne, et la conversion n'a besoin d'aucune mise a
l'echelle. C'etait la derniere inconnue de la geometrie.

**Reste a regarder** : le plan blanc que la borne dessine pour `TEST` est
toujours la, sous le notre.

### Le gel : une assertion du gestionnaire de polygones, et ou la lire

Le jeu se fige pendant la destruction du ring, sur `TEST`. La lecture du code
donne le mecanisme complet, sans avoir eu a l'executer.

**D'abord, ce que ce n'est pas.** L'enregistrement d'un decor -- dont la base
reelle est `0x0007516C`, pointee par `0x0058FD90` depuis une table en
`0x0008D118` indexee par l'octet de decor -- porte deux pointeurs de routine et
une liste de comportements :

| champ | TEST | WESTERN | DAM |
|---|---|---|---|
| `+0x18` routine par image | **0** | `0x018444` | `0x018C84` |
| `+0x1c` seconde routine | **0** | `0x018424` | 0 |
| `+0x20` liste de comportements | compte **0** | compte 9 | compte 9 |

La liste est une suite d'indices dans une table de `0x1C` octets en
`0x00114FE0`, dont chaque entree porte cinq adresses de code. `TEST` n'active
rien, et **tous les consommateurs se gardent** : les trois appels testent la
nullite avant `bctrl`, et le lecteur de la liste saute si le compte est nul.
Aucun de ces chemins ne peut geler.

Cote Dreamcast la meme case est pleine : le `+0x18` de `TEST` y vaut
`0x8C048878`, une routine qui calcule un flottant par image, l'ecrete a zero,
et le pousse dans une hierarchie d'objets par une aide recursive en
`0x8C048822` qui descend `+0x04` (l'enfant) et `+0x2C` (le frere). C'est
l'ascenseur, et une seconde moitie conditionnee a un drapeau est la
destruction.

**Ensuite, ce que c'est.** Le programme contient **27 branchements sur
eux-memes**. Neuf sont des assertions gardees par un masque de mise au point en
`0x00580F00` -- mais l'initialisation l'efface, puisqu'elle ne le preserve que
si l'octet `0x00110B20` vaut 1, et il vaut 0. Celles-la sont desarmees.

Six autres ne sont gardees par rien. Elles sont groupees en
`0x005250`-`0x00538C`, juste avant l'empileur de descripteurs DMA du Real3D, et
chacune **ecrit son message en `0x00274A24` puis gele** :

    005228  lwz   r3, 0xfa4(r3)      le curseur du miroir
    005234  addi  r4, r4, 0x740      le plafond
    005238  cmpw  r3, r4
    00523c  ble   0x5254             si on tient, on continue
    00524c  stw   r3, 0x4a24(r2)     sinon on pose le message
    005250  b     0x5250             et on gele

| compteur | plafond | message |
|---|---|---|
| `0x00580FA4` | `0x00800740` | `PMG ERROR:TOO MANY VIEWPORT` |
| `0x00580FA8` | `0x00802A80` | `PMG ERROR:TOO MANY CULLING NODE` |
| `0x00581030` | `0x00805DA8` | `PMG ERROR:TOO MANY MATRIX` / `MEMCPY_SCRIPT` / `SIBTBL` |

Les compteurs sont les curseurs du miroir de RAM de culling, dont l'espace
d'index commence a `0x800000`.

**Deux consequences.** Ces listes sont celles du jeu, construites dans son
miroir : notre injection n'y touche pas, puisqu'elle ajoute des modeles a la
scene du rendu apres coup. Le code predit donc que le gel se reproduit **sans**
notre geometrie. Et le piege nomme lui-meme sa cause : il suffit de guetter le
mot de `0x00274A24` pour savoir lequel des six budgets a saute, et de combien.

## L'animation du ring d'entrainement, lue exactement

Le decor d'entrainement n'existe que sur Dreamcast, et son comportement tient
dans une routine : le champ `+0x18` de son enregistrement vaut **`0x8C048878`**,
la ou la borne a zero.

**La pile de matrices.** Les quatre routines que cette boucle appelle ne sont
pas des fonctions de decor :

| routine | ce qu'elle fait |
|---|---|
| `0x8C0BB1F0(x,y,z)` | `ftrv xmtrx` : translation de la matrice courante |
| `0x8C0BB200(objet)` | lit x,y,z en +0, +4, +8, les nie, et saute a la precedente |
| `0x8C0BAA90(0)` | `frchg` puis sauvegarde fr8-fr14 : empiler |
| `0x8C0BAA40(1)` | depiler |

Le motif « empiler, translater de (0, ±500, 0), dessiner, depiler » est donc de
l'**instanciation** : le meme objet pose a intervalles reguliers. La table de
constantes en `0x8C048B84` donne 500, 1000, 1500, 2000, 2500 et leurs opposes,
avec 0,7, 0,8 et 0,9 intercales.

**Le scintillement.** La valeur poussee dans l'arbre d'objets vient de
`0x8C0B8640`, qui appelle `0x8C0B8620` -- une congruence lineaire aux constantes
classiques :

    graine = graine * 0x41C64E6D + 0x3039      graine en 0x8C125F18
    rendre (graine >> 16) & 0x7FFF

puis multiplie par 1/32768. Un flottant entre 0 et 1, **mis a zero sous 0,5**.
Un generateur a congruence lineaire se reproduit au bit pres : il n'y a rien a
approximer.

**L'ascenseur.** La hauteur est un entier en `0x8C110FD4`, applique en
translation `(0, ±hauteur, 0)` -- le signe venant de `[0x8C1E6354] & 1`, recopie
en `0x8C110FD0`. La courbe est en `0x8C048B26` :

    si le bit 0x04000000 de [0x8C1F56FC] n'est pas pose :
        [0x8C288528] += 46          un second compteur
        hauteur += 1
        si hauteur > 500 : hauteur = 0

Un cycle de **500 images**, soit 8,3 secondes a 60 Hz. Et 500 est exactement la
demi-hauteur de l'enveloppe du decor, qui va de -500 a +500 : le ring parcourt
toute la hauteur du cylindre, puis reprend.

**Ce qui bouge est le CYLINDRE, pas le ring.** Quatre sauvegardes prises en
pleine animation donnent, en croisant la hauteur et le second compteur :

| etat | hauteur | drapeau | `0x8C288528` | rapport |
|---|---|---|---|---|
| _1 | 107 | 1 | 4 922 | **46,0** |
| _2 | 148 | 1 | 6 808 | **46,0** |
| _3 | 269 | 1 | 12 374 | **46,0** |
| _4 | 437 | 1 | 20 102 | **46,0** |

Quatre sur quatre, sans reste : les deux compteurs repartent ensemble et
avancent de 1 et de 46 par image, exactement comme le dit `0x8C048B34`.

La racine `0x8C1C03EC` est une table de **onze pointeurs**, terminee par
`0xFFFFFFFF`. L'objet que la routine translate est celui du creneau `+0x14`,
et un objet a cette forme :

    +0x00  genre        +0x04  enfant
    +0x20  echelle x    +0x24  y        +0x28  z
    +0x2C  frere

ce qui est exactement ce que descend l'aide recursive de `0x8C048822`. Et
l'enfant porte, a son offset `+0x18`, **une en-tete de partie Dreamcast** --
le motif `(0x8xxxxxxx, 0x83xxxxxx)` que notre lecteur de rubans cherche dans
`MDL_DAT.AFS`. Decodee :

    PCW 808c002c, ColType 2, index de texture 2, zone 0x11B8 octets
    les neuf flottants : 0,750 | 1,1,1,1 | 0,1,1,1

La texture 2 est **l'enveloppe** : dans notre decoupage, le groupe 15, une
seule partie, 119 sommets, rayon 1 000, hauteur de -500 a +500. Le cylindre
glisse donc de toute sa hauteur en 500 images, puis reprend -- et c'est lui
qui donne, vu du ring, l'illusion que le ring monte.

**La preuve, prise a l'execution.** Rien de tout cela ne s'ecrit dans les
donnees du disque -- l'image ne porte que huit fichiers, sans recouvrement. La
valeur se lit dans une sauvegarde d'etat de Flycast, et `etat_flycast.py` le
fait : il deplie le conteneur RZIP et **trouve** la RAM en y cherchant la
signature du programme, charge en `0x8C010000`, plutot que de supposer un
offset. Sur la sauvegarde du 20 octobre, prise en plein combat :

    0x8C110FD4 = 37      la hauteur
    0x8C110FD0 = 1       le drapeau, donc une translation de -37

Les neuf autres sauvegardes sont a zero : elles ont ete prises hors animation.

### Porter l'animation : la conversion nomme, le port anime

La conversion est statique, donc elle ne peut pas animer. Elle **nomme** ce qui
bouge, et le port applique.

`vers_real3d.py` retrouve le modele par sa TEXTURE, comme la routine Dreamcast
le retrouve par son objet : le groupe dont une partie porte l'index 2 est
l'enveloppe. Sur le decor d'entrainement c'est le **modele 35**, 192 triangles,
rayon englobant 1 118,0 -- soit exactement la racine de 1000 au carre plus 500
au carre, la sphere du cylindre. Il ecrit `anime.txt` :

    # modele dx dy dz periode
    35 0 -1 0 500

Le port lit ce fichier et, a chaque image :

    const float h = float(tic % uint64_t(a.periode + 1));   // 0..500 puis 0
    m.matrix = t * m.matrix;                                 // puis camera * ...

La translation vient **a gauche** de la transformation du modele et a droite de
la camera : la routine d'origine empile la matrice, translate, puis dessine, et
le decalage est donc dans l'espace du MONDE, pas dans celui de l'objet. Se
tromper de cote ferait tourner le cylindre autour du ring au lieu de le faire
descendre.

Le fichier est facultatif -- sans lui la scene est fixe -- et le journal
d'injection nomme chaque modele anime avec son pas et sa periode.

### Ce que l'ecran a corrige, et ce qu'un essai a ferme

Quatre defauts vus en jouant, quatre causes, et chacune dans le rendu ou dans
la donnee -- aucune dans la geometrie.

**Les combattants disparaissaient pendant la presentation.** Notre viewport
copiait celui d'INDICE 0, donc sa priorite. Or le rasteriseur vide le tampon de
profondeur a chaque niveau de priorite, et un niveau superieur repeint ceux
d'en dessous. Mesure pendant l'intro : le jeu pose une dizaine de viewports,
les combattants sont dans un de priorite 1, et le premier de la liste est en
priorite 2. On prend desormais la priorite de celui qui porte **le plus de
modeles** -- la scene de combat.

**Le cylindre ne bougeait pas.** On animait le modele par son RANG, en
supposant que le rendu les construit dans l'ordre de la conversion. Rien ne le
garantit. On le reconnait maintenant a sa **texture**, comme la conversion
retrouve le groupe et comme la routine Dreamcast retrouve son objet.

**La jonction du cylindre laissait un trou.** La routine d'origine ne dessine
pas le cylindre une fois : elle l'instancie a `±500`, `±1000`, `±1500`, `±2000`
et `±2500` -- c'est a cela que servait la table de `0x8C048B84`. Onze
exemplaires espaces de 500, soit la hauteur d'un exemplaire : la descente est
alors continue et le bouclage invisible.

**Le sol etait blanc au debut du round.** Le projecteur. Le rendu l'AJOUTE
apres l'eclairage (`lr = li + spot_colour * lobe`), et nos polygones a ombrage
fixe portent deja le gris peint dans la donnee. Un projecteur allume pour la
presentation s'ajoutait par-dessus ; en plein combat, eteint, le sol etait
correct. On l'annule sur notre viewport, comme le brouillard.

**L'essai qui a ferme une piste.** Le champ `+0x20` d'un decor pointe les
comportements qu'il active, par indice dans la table de `0x1C` octets de
`0x00114FE0` :

    WESTERN  compte 9 : 08 06 05 04 01 02 03 07 0b
    TOWER    compte 9 : 08 06 05 04 01 02 03 0b 0d
    TEST     compte 0 : rien

Les sept premiers sont communs a tous : la machinerie des murs, de la sortie de
ring et de la chute est **generique**, et chaque decor l'active. On a donc fait
pointer `TEST` sur la liste de `TOWER`, en un seul mot, pour lui donner murs et
chute sans fabriquer aucune donnee.

A l'ecran : les comportements s'activent -- des objets apparaissent et eclatent
-- mais ils referencent la geometrie de LEUR decor. Sur `TEST`, qui ne l'a pas,
cela ne donne que des eclats parasites, et ni mur ni chute. **Une liste n'est
pas transposable.** Il faudra lire ce que les entrees 08, 06, 05 et 04 vont
chercher, et leur donner la geometrie du ring.

### La hitbox de TEST : lue dans le code, et elle etait deja juste

*Repris le 23 octobre 2026, Ghidra ouvert sur `foo.bin`. Ce qui suit remplace
une explication fausse : trois hypotheses avaient ete bâties sur des donnees
voisines sans jamais lire la routine qui borne le combattant.*

**L'enceinte est un CARRE, de demi-cote `fiche_decor + 0x30`.** Elle s'applique
au X du combattant (`+0x94`) et a son Z (`+0x9C`).

| adresse | role |
|---|---|
| `0x00046A60` | pour chacun des 28 points du corps (`+0xDBC`, rayons en `+0xB3C`), distance aux quatre plans `±demi_cote`. Les bits de contact vont en `+0xE8C/E90/E98/E9C`, les points en `+0xE38..+0xE64`. Ecretage dur du X et du Z quand `+0x70 & 0x400000`. |
| `0x000446D4` | si `|X| <= D` **et** `|Z| <= D`, le combattant est sur le sol (bit 0x8000 efface) ; sinon Y descend de `profondeur_chute`. |
| `0x0001809C` | recopie `fiche+0x30 -> 0x005813F8` et `fiche+0x34 -> 0x005813FC` a chaque changement de decor. |

Il n'y a pas d'autre enceinte : quand un plan n'est pas touche, `0x00046F68`
se contente d'effacer le point de contact. Aucune liste de murs, aucune forme
par decor.

**La Dreamcast porte le meme 5,0.** Sa table de fiches est en `0x8C117638`,
pas de `0x70`, vingt-sept fiches, meme structure et meme ordre que la borne
(`0x0007516C`, table de pointeurs `0x0008D118`).

| champ | borne TEST | DC TEST | DC TOWER |
|---|---|---|---|
| `+0x30` demi-cote | **5,0** | **5,0** | 5,0 |
| `+0x34` chute | 0 | 99,99 | 99,99 |
| `+0x18` routine | **0** | **`0x8C048878`** | `0x8C048540` |

Le `5,0` est identique au bit pres. **La hitbox du port etait donc deja celle
de la Dreamcast**, et il n'y avait rien a y corriger.

**La geometrie le confirme.** Dans `export_decor/TEST/TEST.obj`, mesure par
groupe :

| groupe | rayon | ce que c'est |
|---|---|---|
| grp08 | 0 a **4,781** | le disque du sol |
| grp10 | 5,889 | huit plots |
| grp11-14 | 5,865 a 8,555 | les deflecteurs, quatre etages |
| grp04-07 | 8,281 a 9,565 | les faisceaux, quatre etages |
| grp15 | 980 a 1000 | l'enveloppe |

Le disque du sol a un rayon de 4,781 : c'est le cercle inscrit du carre `±5,0`.
Le combattant s'arrete au bord du sol visible — pas aux faisceaux, qui sont a
8,3 et ne sont pas la limite du ring, **sur Dreamcast non plus**.

**Trois hypotheses tombees, et pourquoi.** Le `+0x38` est range en
`0x00581770`, qui n'est jamais lu. Le bloc `+0x24` est parcouru par
`0x00027D2C` qui en tire trente-deux matrices de dessin : c'est le placement
des objets du decor, pas une collision. Et le compteur de `0x005818D9` reste a
zero sur TOWER aussi, ou les murs marchent : ce n'etait pas un compteur de
parois.

**La lecon.** Quatre essais de suite ont patche une donnee choisie par
ressemblance, puis mesure a l'ecran. Ouvrir le decompilateur et remonter de la
donnee vers son lecteur a donne la reponse en six requetes. Lire par fenetres
de vingt instructions autour d'une adresse, c'est deviner en ayant l'air de
lire.

**Ce qui manquait vraiment** tient en deux champs de la fiche : la profondeur
de chute `+0x34` (corrigee, l'ejection donne une vraie chute) et la routine
par image `+0x18`, a zero sur la borne.

### La hitbox, verifiee des deux cotes, puis elargie a dessein

*Clos le 23 octobre 2026.*

La lecture de la section precedente a ete **verifiee par la mesure**, sur les
deux machines.

**La table des fiches de la Dreamcast, avec les noms.** Le champ `+0x04` pointe
le nom, ce qui identifie chaque fiche sans supposition. Dans une sauvegarde
d'etat prise en plein combat :

| n | nom | `+0x30` |
|---|---|---|
| 0 | **TEST** | **5,000** |
| 1 | WESTERN | 5,000 |
| 10 | TOWER | 5,000 |
| 2 a 18 | les autres jouables | 5,000 |
| 19 a 26 | ADV_*, SELECT | 0,000 |

Les dix-neuf decors jouables partagent le meme `5,0`, et la fiche 0 s'appelle
litteralement `TEST`.

**Les globaux vivants de la Dreamcast.** La borne range `fiche+0x30`, `+0x34`
et `+0x38` cote a cote en `0x005813F8`. La Dreamcast fait pareil, et on les
trouve en les cherchant comme un **couple** plutot qu'un par un :

    0x8C1E62F0 = 5,00     le demi-cote du ring
    0x8C1E62F4 = 99,99    la profondeur de chute
    0x8C1E62F8 = 2,80     le recul de camera

**Les quatre mesures, concordantes :**

| ou | quoi |
|---|---|
| fiche `TEST` de la DC, `+0x30` | 5,000 |
| global vivant `0x8C1E62F0`, sauvegarde sur TEST | 5,000 |
| combattant DC colle au mur, meme sauvegarde | **X = -4,574** |
| combattant du port au meme mur | **X = -4,645** |

Sept centiemes d'ecart, soit une difference de pose. **Le port portait deja la
hitbox de la Dreamcast.**

**L'echelle de la conversion, verifiee elle aussi.** La borne fournit sa propre
regle graduee : le plan bouche-trou fait `x -6..6` et `z -6..6` pour une arene
de `±5`. `VF3_ECHELLE=1` imprime une fois la boite de chaque modele injecte,
telle que le moteur la decode :

| modele | ce que c'est | etendue decodee |
|---|---|---|
| 29 | le sol | rayon **4,781**, x -4,629..4,629 |
| 27 | les plots | rayon 5,889 |
| 11-26 | les deflecteurs, 4 etages x 4 cotes | panneaux plats a x et z = **±6,000** |
| 30-45 | les faisceaux, 4 etages x 4 coins | ±5,698 a ±6,841 |
| 28 | la jupe | rayon 10,115 |
| 10 | l'enveloppe | rayon 1000 |

Au centieme pres les valeurs du fichier source : **aucune erreur d'echelle**.

**L'ecart assume.** Le ring VISIBLE est plus large que l'enceinte -- panneaux a
6,0, enceinte a 5,0 -- donc le combattant s'arrete un metre avant les
deflecteurs. C'est vrai sur Dreamcast aussi. Ce n'est pas ce qui est voulu ici,
et l'enceinte a donc ete portee a **5,9**, le contact avec les panneaux. A 6,0
le combattant entrait dedans.

    avant   X = -4,645        apres   X = -5,567

**Cette valeur ne vient d'aucune donnee** : elle a ete choisie a l'oeil, et le
commentaire du code le dit en toutes lettres pour que personne ne la reprenne
pour une fidelite retrouvee. `VF3_RING=<valeur>` la change sans recompiler.

## La machine a etats du combat, sous les noms de Sega

*Releve le 23 octobre 2026.*

`FUN_0007249C` repartit sur **une table de seize fonctions en `0x0002444C`**,
indexee par un octet. Mais la bonne variable n'est pas celle-la : le port lit
le mode en **`0x0058FD98`** et le sous-etat en **`0x0058FD99`**
(`model3.cpp`, `fv2_mode`). Et **Sega a laisse les quatre-vingts noms en clair
dans la ROM** -- une table de pointeurs en **`0x00024494`** :

    0  WARNING_INT      6  GAME_INT        20 TEST_INT
    2  ADV_INT          8  CONTINUE_INT    22 RESULT_INT
    4  SEL_INT         12  ENDING_INT

et, pour le sous-etat de `GAME`, les vingt que voici :

    0  ROUND_MASK_INT   5  ROUND_DSP      10 READY_DSP     15 REPLAY_INT
    1  ROUND_MASK_IN    6  SET_INT        11 FIGHT_INT     16 REPLAY_DSP
    2  ROUND_MASK_DSP   7  SET_INT_POSE   12 FIGHT_DSP     17 VIC_INT
    3  ROUND_MASK_OUT   8  SET_DSP        13 JUDGE         18 VIC_DSP
    4  ROUND_INT        9  READY_INT      14 JUDGE_DSP     19 NEXT_PROG_SEL

**Les trois sous-etats ou le sol est blanc portent donc un nom de Sega** :
`ROUND_MASK_*`, `SET_*` / `READY_*`, et `REPLAY_*`. Le seul ou il est correct
est `FIGHT_*`.

### Mesurer sans fenetre et sans joueur

`vf3run` joue un script d'entrees et ecrit des captures, sans fenetre.
`VF3_STAGE` y a ete branche (il n'existait que dans l'hote fenetre), et
`tools/scripts/fv2-sol-blanc.txt` joue un round entier avec une capture toutes
les vingt images. `--modes` date la chronologie :

| image | sous-etat |
|---|---|
| 2296 | `ROUND_MASK_INT` |
| 2352 | `ROUND_INT` |
| 2557 | `READY_INT` |
| 2654 | `FIGHT_INT` |
| 4573 | `JUDGE` |
| 4670 | `REPLAY_INT` |

C'est la bonne facon de reprendre ce chantier : plus aucune mesure n'a besoin
d'un essai a la main.

### Le sol blanc : c'etait le plan bouche-trou de la borne

*Clos le 23 octobre 2026.*

**Ce que c'etait.** La borne dessine sous les combattants un carre plat de
douze unites de cote au niveau zero -- un seul maillage, six sommets, modele
**`0x860542`** en VROM. Sur un decor normal la geometrie du decor le cache ;
sur `TEST`, dont le creneau de geometrie vaut zero, rien ne le cache.

**Pourquoi seulement dans trois sous-etats.** Le tampon de profondeur est vide
par NIVEAU de priorite, et un niveau superieur repeint ceux d'en dessous.
Releve sur un match entier, decor 0 :

| sous-etat | notre viewport | le plan | ce qu'on voit |
|---|---|---|---|
| `READY_DSP`, `FIGHT_DSP` | pri 2 | pri 1 | on le recouvre |
| `SET_DSP` | pri 1 | pri 1 | meme passe, et il gagne |

Et il gagne a juste titre : il est a `y = 0`, notre sol Dreamcast va de -0,04 a
-0,14, donc **dessous**.

**La correction.** On le retire par sa FORME et non par son adresse -- un
modele d'un seul maillage, six sommets, tous au meme `y`, tenant dans huit
unites. Ni un combattant, ni une ombre, ni une piece du ring n'a cette forme,
et les ombres sont d'autres modeles : elles restent.

**Sept pistes fermees en chemin**, qu'il ne faut pas reprendre :

| piste | ce que dit le code |
|---|---|
| l'eclairage | le sol (grp08) est ColType 1, donc ombrage fixe. Notre viewport pose soleil 1, ambiante 0, projecteur et brouillard a zero : `li` vaut l'octet d'ombre, et rien dans `draw_tri` ne depend de l'etat du jeu. |
| le speculaire | `m.specular = h[0] & 0x80` est allume -- c'est le bit qui rend l'octet d'ombre non signe -- mais `specular_value = (h[0]>>26)/63 = 0`. |
| l'alpha de noeud | nos noeuds valent `w0 = 0x12`, sans le bit 3 de LOD : `a = clamp(100000 * lod_scale, 0, 1) = 1`. |
| la couche | `in_layer` veut `!poly_alpha && alpha >= 1` pour la couche 0, et notre sol remplit les deux. Il est **opaque**, et `base[at].a = 1` recouvre ce que `fog_layers` avait peint. |
| le tronconnage | il se fait contre NOTRE viewport, a camera fixe. |
| la geometrie | aucun sommet entre les rayons 11 et 900 : les quatre emetteurs et leurs faisceaux de 1024 unites ne sont pas dans la scene convertie. L'enveloppe est un tube pur. |
| le budget de noeuds | `NODE_BUDGET` vaut 200 000 par scene et notre parcours passe apres celui du jeu -- mais instrumente, le compte de nos modeles ne baisse **jamais** de 46. |

**Ce qui a tranche.** `VF3_DIAG_ROUGE` fait sortir tout l'injecte en rouge pur.
Le sol blanc restait blanc : il n'etait pas de nous. Une seule image a suffi.

### Le bandeau en haut a gauche : le nom du decor

Un bloc de tuiles de police apparait en haut a gauche pendant la presentation.
Il est **identique avec et sans injection**, et sur `TOWER`, au meme instant et
au meme endroit, c'est le **bandeau du nom de decor** qui s'affiche. Le champ
`+0x04` de la fiche pointe le nom : `'TEST'` pour la fiche 0, `'TOWER'` pour la
10. L'image du nom de `TEST` n'existe pas dans la borne -- un trou de la
facade, comme sa geometrie absente. Rien a voir avec le portage.
## La destruction des murs, lue de bout en bout

*Releve le 23 octobre 2026, Ghidra sur `foo.bin`.*

Rien de tout cela n'est propre a un decor : **le systeme est generique**, et il
n'a besoin que d'une liste d'objets pour agir.

### 1. Le contact

`parois_distances_et_butee` (`0x00046A60`) calcule, pour chacun des 28 points
du corps, la distance aux quatre plans `±demi_cote_ring`, et en tire quatre
mots de bits dans le combattant :

| champ | contenu |
|---|---|
| `+0xE20..+0xE2C` | les quatre distances |
| `+0xE8C`, `+0xE90`, `+0xE98`, `+0xE9C` | les bits de contact, a trois seuils |
| `+0xE38..+0xE64` | les quatre points de contact |

Les trois seuils sont des constantes du jeu, jamais ecrites : `0x00274930` =
0,005, `0x00274934` = 0,15, `0x00274938` = 0,7.

### 2. La casse : un OU dans le masque

En `0x00046924`, et c'est tout :

    lwz    r0, 0(r14)              le mot d'etat 0 du combattant
    rlwinm r0, r0, 6, 31, 31       son bit 0x04000000
    and.   r11, r0, r9
    beq    -> rien
    cmplw  cr1, r10, r31           un seuil de force
    bge    -> rien
    lwz    r0, 0xC0(r12)
    lwz    r9, 0xE8C(r14)          les bits de contact
    or     r0, r0, r9              ON LES AJOUTE AU MASQUE
    stw    r0, 0xC0(r12)

**Le masque des murs est `[[0x00075124] + 0xC0]`** -- `0x0070E5C0` a
l'execution. Il recoit le OU des bits de paroi du combattant quand celui-ci
porte le bit `0x04000000` de son mot d'etat et depasse un seuil de force : la
projection contre la paroi. Ses quatre bits utiles sont **1, 2, 4 et 8** -- voir
plus bas, la lecture de `rlwinm` s'y prend a l'envers tres facilement.

### 3. La reconstruction

`murs_masque_change_rebatir` (`0x00027B70`), appelee par image :

    r5  = [0x00075124]        la structure de combat
    r3  = [r5 + 0xC0]         le masque
    r4  = [0x005818B4]        sa copie de l'image precedente
    r20 = r3 ^ r4             les bits qui viennent de changer
          [0x005818B4] = r3

Chaque bit qui bascule rappelle `0x00027C04` puis
`batir_liste_objets_decor` avec un `r18` different (0, 0xC000, 0x8000, ...).

### 4. L'effacement

`dessiner_objets_decor` (`0x000284F4`) boucle sur trente-deux entrees de
`0x10` octets a partir de `0x00581A1C` (ou `0x0058589C` selon
`0x005818D9`) :

    lbz   r3, 0xC(r29)     l'octet d'ETAT de l'objet
    cmpwi r3, 2
    beq   -> pas dessine
    lhz   r16, 0xE(r29)    l'identifiant
    bl    0x00006B3C       le dessine

**Un objet detruit est un objet dont l'octet `+0xC` vaut 2.**

### Ce qui manque a TEST n'est pas du code

La liste d'objets vient de `[fiche+0x24]` : son mot 0 pointe trente-deux
paires de demi-mots (identifiant, index de matrice), et ses matrices --
`0x60` octets, douze flottants -- commencent en `+0x18`. Lues en clair :

| decor | les identifiants |
|---|---|
| TOWER | `068E 068C 068B 068D` puis `068B 068D` ..., quatre objets distincts |
| WESTERN | `0626` x 32 |
| DAM | `0680` x 32 |
| **TEST** | `00A0 00A0 00A0 0000 ...` -- **sa propre table de sons relue** |

Donne a `TEST` une vraie liste d'objets portant les panneaux de deflecteurs, et
la destruction tombe par le chemin generique du jeu, sans une ligne de code.

**Mesure, et pourquoi elle n'a rien montre.** Un match de 26 000 images joue au
hasard des deux cotes sur TOWER laisse le masque a zero et les trente-deux
etats a zero : il faut une vraie projection, pas des coups aleatoires. Le
declenchement se lit dans le code, il ne s'obtient pas en secouant le stick.

**Une sonde qui mentait.** La version precedente de `murs_note` annoncait dans
son commentaire qu'elle lisait `[[0x00075124] + 0xC0]` et lisait en fait
`0x0058FD50` et `0x005818D9`. La conclusion qu'elle a servie -- « le masque
reste a zero meme sur TOWER » -- ne portait sur rien, et a fait abandonner la
bonne piste pour la journee. Un commentaire n'est pas une mesure.

### La Dreamcast fait pareil, verifie dans son code

*Releve le 23 octobre 2026. La chaine ci-dessus avait ete lue sur la BORNE et
branchee sans ouvrir le code Dreamcast -- un raccourci qu'il a fallu reprendre.*

**Le consommateur**, en `0x8C0A8C8A`, trouve par la signature exacte de celui
de la borne (`mov.b @(12,Rm),R0` suivi de `cmp/eq #2,R0`, deux sites dans tout
le binaire) :

    mov   #32,r13                 trente-deux tours
    mov.b @(0xC,r14),r0           l'octet d'ETAT
    cmp/eq #2,r0
    bt    -> on ne dessine pas
    mov.w @(0xE,r14),r0           l'IDENTIFIANT
    r4 = [0x8C1C03EC + 4 + id*4]
    jsr   0x8C027F0C              le dessine
    r14 += 0x10                   entree suivante

**La pose**, en `0x8C0A8418` :

    fsub fr5,fr4          x -= pas
    fmov fr4,@r4          entree[+0x00] = x
    fmov fr6,@(4,r4)      entree[+0x04] = y
    fmov fr7,@(8,r4)      entree[+0x08] = z
    add  #16,r4           entree suivante, 0x10 octets
    ...
    r3 = [0x8C1F56C0]     la fiche de decor courante
    fmov @(56,r3),fr4     fiche + 0x38, le meme champ que la borne
    mov.b r0,@(0xc,r4)    l'etat mis a 1
    r4 = [[0x8C1F56C4] + 8]   le son : CRENEAU 2 de la liste sonore
    jmp  0x8C047C9E           le repartiteur de ressources

**C'est le meme systeme sur les deux machines**, au registre pres : entrees de
`0x10` octets, etat en `+0xC` avec 2 pour « plus dessine », identifiant en
`+0xE`, meme champ `fiche+0x38`, et le son pris au creneau 2. Ce dernier point
reconfirme au passage que les huit creneaux sont sonores.

### Les morceaux de TEST existent, et ce sont cinq objets

La liste d'objets de `TEST` sur Dreamcast est REELLE, la ou celle de la borne
est du remplissage :

    fiche TEST +0x24 = 8C114110   liste = 8C113FF2
    0005 0009 0009 0009 0008 0009 0009 0009 0009 0009 0007 0009 0006 0009 ...

Les identifiants indexent `0x8C1C03EC`, la table de onze pointeurs que la
routine `+0x18` de `TEST` emploie deja -- le dessin y lit `[0x8C1C03EC + 4 +
id*4]` :

| id | pointeur | ce que c'est |
|---|---|---|
| 5 | `0x8C729EB0` | une variante |
| 6 | `0x8C72C280` | une variante |
| 7 | `0x8C72E650` | une variante |
| 8 | `0x8C730A20` | une variante |
| 9 | `0x8C731340` | **le morceau ordinaire**, de loin le plus frequent |

La meme table porte en `+0x14` le cylindre que la routine de `TEST` anime, et
en `+0x0C` un autre objet : on sait donc deja lire cette structure -- `+0x00`
le genre, `+0x04` l'enfant, `+0x20..+0x28` l'echelle, `+0x2C` le frere, et
l'enfant porte en `+0x18` une en-tete de partie Dreamcast.

**Ce qui etait invente, et seulement ca.** Le branchement du port est fonde :
c'est bien le mecanisme de la Dreamcast. Mais les eclats dessines etaient un
panneau de deflecteur reduit au quart, choisi faute de mieux, alors que la
Dreamcast a ces cinq modeles. C'est la seule chose a remplacer pour obtenir
l'animation exacte.

### Les quatre bits de paroi sont 1, 2, 4 et 8 -- et comment lire `rlwinm`

*Une section de cette page a affirme le contraire pendant quelques heures le
23 octobre 2026. Elle est corrigee ici, et l'erreur est gardee parce qu'elle se
refera.*

`0x00027B70` teste les bits un par un :

    rlwinm. r0, r20, 0x1F, 0, 0   ->  FUN_00027C04 avec r18 = 0x0000
    rlwinm. r0, r20, 0x1E, 0, 0   ->  r18 = 0xC000
    rlwinm. r0, r20, 0x1D, 0, 0   ->  r18 = 0x8000
    rlwinm. r0, r20, 0x1C, 0, 0   ->  r18 = 0x4000

**En numerotation PowerPC le bit 0 est le POIDS FORT**, et `rlwinm rA,rS,SH,0,0`
met dans le bit 0 du resultat le bit `SH` de la source -- la rotation a gauche
de `SH` amenant le bit `SH` en position 0. Pour `SH` = 31, 30, 29, 28 cela
designe donc les bits 31 a 28, c'est-a-dire les **valeurs 1, 2, 4 et 8**.

J'ai lu l'inverse et conclu a des bits hauts `0x40000000` et voisins. Le port
a alors cesse de faire disparaitre la paroi -- ces bits-la ne sont jamais
poses -- et Frederic l'a vu a l'ecran en une partie. **Ne pas y revenir.**

**Le masque ne porte donc qu'une chose.** `0x00046924` n'y fait le OU des bits
de paroi du combattant que si celui-ci porte le bit `0x04000000` de son mot
d'etat ET depasse un seuil de force : ce sont les murs casses, pas un contact.

Les cotes viennent de `0x00046A60`, qui ecrit ses quatre points de contact
dans cet ordre :

| bit | point | paroi | angle range en `0x005817FC` |
|---|---|---|---|
| 1 | `+0xE38` | `z = -D` | `0x0000` |
| 2 | `+0xE44` | `x = +D` | `0xC000` |
| 4 | `+0xE50` | `z = +D` | `0x8000` |
| 8 | `+0xE5C` | `x = -D` | `0x4000` |

L'angle est en seizieme de tour sur 16 bits : 0, 270, 180 et 90 degres.
### Ou vivent les morceaux, trouve par leur forme

Leur base est `r12`, le contexte d'une tache atteinte par pointeur depuis la
table `0x001150CC` : alloue a l'execution, absent de l'image, et **mesure a
zero** a la frontiere d'image. Rien a lire statiquement.

Le port le cherche donc par la signature des entrees des que le masque cesse
d'etre nul : huit de suite dont le x descend d'un pas constant de
`2 x demi_cote / 32` et dont le `|z|` vaut le demi-cote. Une projection reelle
sur `TOWER` a donne :

    morceaux de paroi : base 0070F014  pas 0.3125  demi-cote 5.000
       0  x 4.844  y 1.800  z -5.000  etat 0  id 1678
       1  x 4.531  y 1.800  z -5.000  etat 0  id 1676
       2  x 4.219  y 1.800  z -5.000  etat 0  id 1675
       3  x 3.906  y 1.800  z -5.000  etat 0  id 1677

Le pas vaut `2 x 5 / 32` au chiffre pres, et les identifiants sont exactement
la liste d'objets de `TOWER`. La base est `[0x00075124] + 0xB14`.

## Reste a faire

### Le comportement du decor d'entrainement

Trois points. Deux sont regles depuis la lecture du 23 octobre, le troisieme
reste ouvert.

**1. Les hitbox des murs : regle, et valide a l'ecran.** L'enceinte est le
carre `±fiche+0x30` ; la borne portait deja le `5,0` de la Dreamcast, verifie
par quatre mesures, et le bloc `+0x20` n'est pas une collision. L'enceinte a
ensuite ete portee a **5,9** a dessein, pour aller jusqu'aux deflecteurs. Voir
[La hitbox, verifiee des deux cotes](#la-hitbox-verifiee-des-deux-cotes-puis-elargie-a-dessein).

**1 bis. Le sol blanc : regle.** C'etait le plan bouche-trou de la borne,
modele `0x860542`. Voir sa section.

**2. La montee du ring, ou la descente du cylindre : faite.** Voir
[L'animation du ring d'entrainement](#lanimation-du-ring-dentrainement-lue-exactement).

**3. La destruction des lasers avec les deflecteurs : ouverte, et ce n'est PAS
dans `+0x18`.** La routine `0x8C048878` a ete lue en entier, de son prologue a
son `rts` en `0x8C048B70`, soit 380 instructions. Elle ne porte que **trois**
branchements conditionnels :

    0x8C0488A4   tst 0x04000000, [0x8C1F56FC]   -> saute le scintillement
    0x8C0488DC   tst [0x8C110FD0]               -> signe de l'ascenseur
    0x8C048B2C   tst 0x04000000, [0x8C1F56FC]   -> gele le compteur

Tout le reste, de `0x8C048968` a `0x8C048B24`, est une liste de dessin
**figee** : empiler, translater d'une constante prise dans le pool
`0x8C048B84`, tourner, dessiner `[0x8C1C03EC + 0x14]`, depiler. Aucun etat de
destruction n'y est teste, aucun modele n'y est echange.

La destruction vit donc ailleurs — vraisemblablement dans le systeme generique
de parois, celui que `0x00046A60` alimente avec les quatre points de contact
`+0xE38..+0xE64`. C'est de ce cote qu'il faut remonter, pas dans la routine de
decor.

**Les trois crochets de decor**, pour memoire, ne sont pas `+0x14` :

| champ | appele par | quand |
|---|---|---|
| `+0x10` | `0x000182CC` | sans condition |
| `+0x18` | `0x000183CC` | si `0x005814B4 & 1` |
| `+0x1C` | `0x00018374` | si `0x005814B4 & 2` |

Chacun n'est appele que s'il est non nul. Le creneau `+0x18` de `TEST` est a
zero sur la borne : la place est prete a recevoir le portage.

---

## Questions ouvertes

**Ce qui pose le premier drapeau de progression en jeu normal.** Le code le
conditionne à un seuil sur un compteur, sans que la sémantique de ce compteur
soit établie. Les conditions Dreamcast — temps au stage 7, vie restante,
Super K.O. — donnent une piste plausible mais non vérifiée.

**L'aiguillage des écrans.** Trois pistes ont été explorées sans succès :
aucune table de pointeurs de fonctions d'écran n'existe ; les fonctions
d'écran n'ont aucun appelant direct, donc elles sont atteintes par adresse
calculée ; et une recherche de variable d'état par comparaison de quatre
sauvegardes prises sur quatre écrans différents n'a rien donné de
convaincant. La suite demande d'**observer le flot d'exécution**, ce que la
build publique de Supermodel ne permet pas — son débogueur est une option de
compilation absente des binaires distribués.

**Comment un décor désigne sa géométrie.** Le répartiteur de ressources est
trouvé et lu — voir [La résolution des identifiants de
ressource](#la-résolution-des-identifiants-de-ressource) — mais il ne traite
que de l'audio : musique, effets, et un troisième genre à cas écrits à la main.
La liste de `+0x08` d'un décor est audio de bout en bout. La géométrie se
charge donc par un autre chemin, et le chargeur de `mdl_dat` est identifié
(`0x8C02A5A8`, partition 1) sans que l'on sache quel index il reçoit pour un
décor donné. Le seul appariement connu, MDL 75 ↔ TEX 112 pour le décor
d'entraînement, a été obtenu par la mesure des textures.

**Le bit 5 du code de ruban.** L'en-tête d'un ruban est deux mots,
`(code, nombre de sommets)`, et le compte est juste à 96,8 % sur les
52 944 rubans de l'archive. Les échecs tiennent à un seul bit : sans le bit 5,
25 026 rubans se lisent à 100,0 % ; avec, 27 918 se lisent à 93,9 %. Dans ces
échecs l'écart le plus fréquent est exactement 2 — signature d'un ruban
continué, dont les deux premiers sommets seraient repris du précédent et non
stockés. Lecture plausible, non prouvée. Écarté par la mesure : une fenêtre
d'intercalation trop courte, une normale rangée ailleurs, un autre pas
uniforme.

**Comment le jeu choisit le second costume de Honey**
(MDL 43 et 44), qu'il ne
nomme nulle part : `NURSE`, `COSTUME`, `SECRET`, `MAID`, `APRON`, `OUTFIT`,
balayés en ASCII et en Shift-JIS dans tout le binaire — zéro occurrence.

**Le rôle des champs `+0x60` et `+0x68` de la table de décors**, et la preuve
que le bloc de `0x1F8` octets porte bien la collision.

**L'ajout d'éléments à l'écran.** L'API de dessin est comprise : une routine
empile des paquets dans une liste d'affichage, en piochant dans une table
d'éléments, et chaque identifiant est une constante immédiate juste avant
l'appel — donc substituable. Mais substituer n'est pas ajouter : un menu
demanderait d'injecter du code.

---

## La caméra spectaculaire, et les huit noms que Sega lui a donnés

Frédéric avait deux intuitions, et le code leur donne raison toutes les deux :
ces angles-là sont **un état du jeu**, et c'est **la même caméra que lors de la
destruction des armures**. Voici la chaîne, lue de bout en bout.

### Deux tables jointives, pas une

Le répartiteur d'états saute par une table indexée. Son calcul, en
`0x0000AC4C`, est `0x00024354 + état × 4`. Or les quatre-vingts noms d'états en
clair commencent en `0x00024494` — soit exactement `0x00024354 + 80 × 4`. Les
deux tables se touchent : un gestionnaire par nom, dans le même ordre.

Ça permet de nommer chaque gestionnaire du combat :

| état | nom | gestionnaire |
|---|---|---|
| 30-32 | SET_INT / SET_INT_POSE / SET_DSP | `0x0000C048` / `0x0000C368` / `0x0000C3EC` |
| 33-34 | READY_INT / READY_DSP | `0x0000C48C` / `0x0000C4E8` |
| 35-36 | FIGHT_INT / FIGHT_DSP | `0x0000C510` / `0x0000C5C4` |
| 37-38 | JUDGE / JUDGE_DSP | `0x0000C694` / `0x0000CF8C` |
| 39-40 | REPLAY_INT / REPLAY_DSP | `0x0000D6E0` / `0x0000D8E4` |
| 41-42 | VIC_INT / VIC_DSP | `0x0000D98C` / `0x0000DB04` |

### Les huit `SKO_*` ne sont pas des états : ce sont les étapes de JUDGE_DSP

Les huit derniers noms de la liste — `SKO_REPLAY_WAIT`,
`SKO_SET_IMAGE_STAGE`, `SKO_WAZA_WAIT`, `SKO_TRANS_WAIT`, `SKO_IMAGE_DISP`,
`SKO_RESET_STAGE`, `SKO_TRANS_WAIT2`, `SKO_IMAGE_STAGE_END` — m'ont longtemps
paru être un bloc d'états à part, sans gestionnaire. Ils en ont un.

`JUDGE_DSP` saute lui aussi par une table, en `0x00024474 + [0x0058FDA3] × 4`.
Et `0x00024474`, c'est `0x00024354 + 72 × 4` : **la sous-table de `JUDGE_DSP`
est constituée des entrées 72 à 79 de la table principale**. Les huit noms
`SKO_*` nomment donc les huit étapes de `JUDGE_DSP`, pilotées par le compteur
`0x0058FDA3` :

| `0x0058FDA3` | nom de Sega | gestionnaire | ce qu'il fait |
|---|---|---|---|
| 0 | SKO_REPLAY_WAIT | `0x0000D1A4` | |
| 1 | SKO_SET_IMAGE_STAGE | `0x0000D1A8` | |
| 2 | SKO_WAZA_WAIT | `0x0000D270` | attend la fin du coup |
| 3 | SKO_TRANS_WAIT | `0x0000D2E8` | **pose le mode de caméra 26** |
| 4 | SKO_IMAGE_DISP | `0x0000D428` | **pose le mode de caméra 6** |
| 5 | SKO_RESET_STAGE | `0x0000D4B8` | |
| 6 | SKO_TRANS_WAIT2 | `0x0000D598` | |
| 7 | SKO_IMAGE_STAGE_END | `0x0000D634` | sort vers `OVER_DSP` |

SKO = *special knock out*. L'étape 4 est celle que `0x00019078` guettait depuis
le début : il y teste `[0x0058FDA3] == 4` pour faire un rendu en **deux
passes**, avec deux cadres d'image et deux matrices de vue.

### Quarante-et-un modes de caméra, et le menu de test qui les compte

La caméra vit dans une structure pointée par `0x0007515C`. Le **menu de test**
du jeu en donne le plan gratuitement : les libellés `"*cam_mode"`, `"*xpos"`,
`"*ypos"`, `"*zpos"`, `"*xang"`, `"*yang"`, `"*zang"`, `"*ypos_bias"`,
`"*dist_bias"` sont en clair vers `0x0008A57D`, et chaque libellé a son record
de 0x20 octets, dont le champ `+0x0C` est l'offset de la variable et `+0x18` son
maximum.

Le record de `*cam_mode` est en `0x0011AF1C` : offset `0xE2`, pas 1, minimum 0,
**maximum 0x28**. Il y a donc 41 modes, et non douze comme je l'avais cru en
lisant la table trop court. La table est en `0x0001AD2C`, elle fait 41 entrées,
et le premier mode commence juste après, en `0x0001ADD0` — ce qui la borne
exactement.

Les records suivants donnent les offsets `0x10`, `0x14`, `0x18` avec un pas de
0,1 et des bornes ±100 : c'est la position de l'œil. Les angles sont en `0x0A`,
`0x0C`, `0x0E`, l'ouverture en `0x29A`. Ces sept champs sont ce que `0x00019078`
assemble chaque image : remise à l'identité, trois rotations, une translation
par l'opposé de la position, puis rangement du résultat en `+0xEC`.

Les modes vont par paires init/marche, comme les états. Le mode 26
(`0x0001D5B0`) est un init : il réinitialise, appelle son propre corps en
`0x0001D63C`, puis écrit 27 dans le champ de mode. Le mode 5 est le replay —
établi, pas supposé : `0x000276B4` pose le mode 5 et charge `0xBC5000` et
`0xBD5000`, les tampons d'entrées enregistrées.

### Il y a deux matrices de vue, et ce n'est pas la cinématique

En `0x000647A0`, un aiguillage à trois conditions choisit entre `+0xEC` et
`+0x11C` de la structure de caméra. Les deux sont à 0x30 octets d'écart, soit
douze flottants : deux matrices 3×4 voisines.

Ce n'est pas la caméra de destruction. Dans le bloc à deux passes de
`0x00019078`, le jeu pose un premier cadre, met `0x00581895` à 0, dessine, pose
un second cadre, met `0x00581895` à 1, redessine. `0x00581895` est l'**indice de
demi-écran** : `+0xEC` est la caméra du joueur 1, `+0x11C` celle du joueur 2.

### Le déclencheur est un seul bit, posé par le coup fatal

`JUDGE_DSP` commence par `if ([0x0058FDA6] == 0)` et, dans ce cas, part sur le
chemin ordinaire en `0x0000D074`. Tout tient donc à cet octet. Ses deux
écrivains utiles sont dans `JUDGE`, en `0x0000C798` et `0x0000CD8C`.

Le premier choisit, des deux combattants, celui qui n'a **pas** le bit
`0x04000000` — le survivant — lit son octet `+0x5DD3`, en teste le bit de
valeur 1, et s'il est posé : cause de round `3`, et `0x0058FDA6` armé. Le
second réarme sur `cause == 3`, remet `0x0058FDA3` à 0 et pose le chrono
`0x0058FD54` à 0x60. La cause est rangée en `0x00581452`.

Et `+0x5DD3` n'a qu'un écrivain : la fonction qui applique les dégâts,
`0x00043E84`. Quand le coup est fatal, elle pose le bit `0x04000000` sur celui
qui tombe, puis écrit sur **l'attaquant** le bit de `+0x5DD3` — à 1 si et
seulement si le coup porte les deux propriétés `[attaquant+0x70] & 8` et
`[attaquant+0xE8] & 2`, à 0 sinon.

Autrement dit : la cinématique n'est pas déclenchée par le mur ni par l'armure.
Elle est déclenchée par **la nature du coup qui finit le round**. Le mur qui
explose et l'armure qui éclate sont deux conséquences du même genre de coup, et
c'est pour ça qu'on y voit les mêmes angles.

Le code le dit encore une fois ailleurs : la remise à neuf de l'armure,
`0x00067BE4`, teste `[0x00581452] == 3` — la cause de round que `JUDGE` vient
d'écrire. L'armure et la cinématique se citent mutuellement.

### Ce que ça change pour les éclats de paroi

En relisant la mise à jour de la tâche 8 d'un bloc (`0x00027A60`), le même
octet revient en tête :

- `[0x0058FDA6] != 0` → sortie immédiate ;
- `[0x0058FDA3] != 0` → sortie immédiate ;
- sinon : détection du masque en `0x00027B70`, puis, si le compteur
  `0x005818D9` n'est pas nul, une boucle qui appelle **`0x000280AC`** une fois
  par morceau, en lui passant la base des matrices (`0x00581A1C`), le contexte
  de la tâche et l'angle (`0x005817FC`).

Deux choses que je n'avais pas vues. D'abord `0x000280AC` est la routine qui
**fait bouger un morceau** — le port lit les matrices qu'elle écrit, mais c'est
elle qui les anime. Ensuite, elle est court-circuitée dès que la cinématique
tourne : pendant `JUDGE_DSP`, les éclats se **figent**. C'est cohérent avec ce
qu'on voit sur Dreamcast, où l'instant de l'impact est ralenti.

### L'armure, au passage

Le menu de test donne aussi le drapeau d'armure : le libellé `"armor_flag"`
(`0x0008AA7A`) a son record en `0x0011C06C`, champ `+0x0C` = **`0xF44`**. C'est
donc un mot de drapeaux à `+0xF44` de la structure du combattant, et ses deux
bits utiles sont `0x30` : `0x0001E708` les recopie image par image dans le
tampon d'enregistrement du replay, sur un index cyclique de 320 images.

### Ce qui reste ouvert

Les deux propriétés `+0x70 & 8` et `+0xE8 & 2` du coup fatal sont établies par
leur site d'écriture, pas par leur sens : je sais que le jeu les exige, je ne
sais pas encore laquelle des deux dit « ce coup brise l'armure ». Ça se lira
dans la table des coups, pas au jugé.

---

## Les 41 caméras de Fighting Vipers 2, sous les noms de Sega

Je cherchais la caméra du mur qui explose en tâtonnant dans 41 routines. Le
binaire en porte la **liste des noms en clair**, juste après celle des états de
combat, et elle compte exactement 41 entrées — autant que la table de
`0x0001AD2C`. Mode 0 = `FIX` :

```
 0 FIX            11 REPLAY          22 SEL_CAMERA_INIT   33 RESULT
 1 TEST           12 ADV_REP_INIT    23 SEL_CAMERA        34 NAME ENTRY INIT
 2 SET_INIT       13 ADV_REPLAY      24 SIC_INIT          35 NAME ENTRY
 3 SET            14 VIC_INIT        25 SIC               36 PROTO1_INIT
 4 SET2GAME       15 VICTORY         26 SUPER_KO_INIT     37 PROTO1
 5 GAME_INIT      16 LOSE_INIT       27 SUPER_KO          38 PROTO2_INIT
 6 GAME           17 LOSE            28 DEMO_INIT         39 PROTO2
 7 S_REP_INIT     18 CONT_INIT       29 DEMO              40 RESET
 8 S_REPLAY       19 CONTINUE        30 NAGE_CAM_INIT
 9 SR2GAME_INIT   20 END_INIT        31 NAGE_CAMERA
10 REP_INIT       21 ENDING          32 RESULT INIT
```

La liste se vérifie toute seule sur ce qui était déjà décodé :

- `0x0000E760` pose le mode 14 en même temps que le sous-état 19 : **VIC_INIT**,
  la caméra de victoire. Juste.
- l'étape `SKO_TRANS_WAIT` pose le mode 26 : **SUPER_KO_INIT**. Frédéric l'avait
  dit en voyant l'écran — « c'est la caméra du super KO » — et Sega le nomme
  ainsi. La chaîne que j'avais remontée (`0x0058FDA6`, les huit étapes `SKO_*`,
  le bit `+0x5DD3` du coup fatal) décrit bien quelque chose de réel, mais c'est
  le super KO, pas le mur.
- l'étape `SKO_IMAGE_DISP` pose le mode 6 : **GAME**. La cinématique rend la
  main à la caméra de combat.
- le mode 30 est posé par une **commande de script de coup** (`0x0004259C`,
  l'interpréteur fait avancer son pointeur de 8 et sauve le mode précédent en
  `+0x379`, le combattant en `+0x380`) : **NAGE_CAM_INIT**, la caméra de
  projection. C'est le seul site de l'interpréteur qui touche à la caméra.

## La caméra du mur qui casse : c'est le SHORT REPLAY

Trois modes, 7, 8 et 9 : `S_REP_INIT`, `S_REPLAY`, `SR2GAME_INIT`. Le dernier
nom dit tout — *short replay to game*. Contrairement au super KO, qui sort vers
`VIC_INIT`, celui-là **rend la main au combat**, donc il arrive en pleine
manche. C'est ce qu'on voit sur Dreamcast juste après l'impact.

Deux entrées posent le mode 7, et ce sont des routines de tâche (`[r12] = 1`,
`[r12+4]` = l'entrée — le protocole habituel) :

```
0001ee9c  r8 = [r12 + 0x44]          ; l'index d'enregistrement courant
0001eea8  r9 = [r12 + 0x69]          ; combien d'images remonter
0001eeb0  boucle: r8-- ; si r8 < 0 -> r8 = 0x13F
0001eec8  [r12 + 0x50] = r8          ; le point de depart du replay
0001eef8  [[0x0007515C] + 0x38D]++   ; compteur de short replays
0001eefc  li  r3, 7
0001ef00  stb r3, 0xe2(r5)           ; S_REP_INIT
0001ef08  [r12] = 1
```

`0x13F` = 319 : c'est le **rembobinage circulaire du tampon de 320 images**, le
même tampon que remplit l'enregistreur `0x0001E708` (qui y recopie image par
image, entre autres, les deux bits d'armure `+0xF44 & 0x30`). Le short replay
rejoue donc les N dernières images sous une autre caméra, `N` étant
`[r12 + 0x69]`.

La seconde entrée, `0x0001EF24`, fait la même chose mais **appelle d'abord
`0x00027904`** -- l'init du système de parois, celle qui remet le masque
`0x005818B4` et le compteur de morceaux `0x005818D9`. Il faut bien : pour
rejouer l'impact, le mur doit être remis debout avant d'être recassé devant la
caméra. Les deux entrées posent aussi `[0x0058188F] = 1`, la première posant en
plus `[0x0058FDB0] = 1`.

La sortie est en `0x0001F2F4` : elle pose le mode 9, `SR2GAME_INIT`, puis teste
`[0x00581452] == 3` -- la cause de fin de manche. Si c'est le super KO elle
s'écarte ; sinon elle **réarme les quatre tâches du combat** (les blocs
`[0x00075124]`, `[0x00075118]`, `[0x00075110]`, `[0x00075114]`, avec leurs
points d'entrée) et le combat reprend. Puis, dans la routine du mode 9,
`0x0001C4D4` appelle `0x0001B8A8`, c'est-à-dire le mode 6 : `GAME`.

## Quand le mur casse, decode d'un bloc

`0x000467E4` est le test par image du système de parois. `in_r12[0x30]`, soit
`+0xC0`, est le masque -- celui que le port lit déjà :

```
(*combattant >> 0x1A) & 1          ; son bit 0x04000000 : il est HORS COMBAT
&& |x| < demi_cote && |z| < demi_cote
   -> masque |= [combattant + 0xE8C]    ; le bit de LA paroi qu'il touche
```

Donc une paroi ne casse **que** sous un combattant qui porte déjà le bit
`0x04000000`. Le mur qui explose et la sortie de ring sont le même instant, pas
deux événements.

## CORRECTION : le bit 0x80000000 n'est pas la sortie de ring

Je l'avais annoncé comme tel. `FIGHT_DSP`, décodé d'un bloc, dit autre chose :

```
0000c5fc  bl   0x00017d8c              ; une image de combat
0000c604  r3 = [[0x0007511C]]          ; drapeaux J1
0000c60c  rlwinm. r0, r3, 5, 0, 0      ; bit 0x04000000 : hors combat
0000c610  bne  -> fin de manche
0000c618  idem J2
0000c650  r3 = [0x00581404] - 1        ; LE CHRONO
0000c664  bgt  -> on continue
0000c670  oris r3, r3, 0x8000          ; temps ecoule
0000c678  [0x005813F0] = r3
0000c67c  [0x0058FD9B]++               ;   -> JUDGE
```

`0x00581404` est le chronomètre et `0x80000000` de `0x005813F0` est le **temps
écoulé**. La cause de manche 2 est donc un *time up*, ce qui explique la mesure
faite sur la manche scriptée (`cause 2`, `tombe 0`, personne au tapis). Une fin
de manche se décide ici par l'un des deux bits `0x04000000`, ou par le chrono.

## Ce qui reste ouvert

Qui arme la tâche du short replay, et qui écrit `[r12 + 0x69]`, le nombre
d'images à remonter. C'est le dernier maillon : il dira si le mur casse d'abord
et déclenche le replay, ou si le replay est armé par la même détection que le
mur.

---

## Qui arme le short replay : une propriété du coup, tenue dix images

La question qui restait. Elle se décode entièrement, sans une seule mesure.

### La tâche du replay et ses étapes

Le short replay n'est pas une des 44 tâches de `0x00114FE0` : c'est une routine
du second ordonnanceur (`0x00039174`, blocs `[bloc]` bit 0 et `[bloc+4]`
l'entrée). Son init, `0x0001E684`, remet tout son contexte à zéro puis écrit sa
propre entrée `0x0001E708` en `[r12+4]`.

`0x0001E708` répartit par `[r12 + 0x6D]` dans une table **non alignée** en
`0x00114F51` -- adresse que Ghidra donnait littéralement, et qui se lit comme
telle, le PowerPC acceptant les `lwz` désalignés. Ses étapes :

```
etape 0 : 0x0001EAE4        etape 4 : 0x0001F080
etape 1 : 0x0001EDE0        etape 5 : 0x0001EDE0
etape 2 : 0x0001F080        etape 6 : 0x0001F080
etape 3 : 0x0001EF24        etape 7 : 0x0001EF24   ... environ 33 etapes
```

Le motif se répète : rejouer, rembobiner, rejouer, rembobiner. Chaque passe
décrémente `[r12 + 0x69]` (`0x0001EEDC`), donc le point de reprise avance d'une
image à chaque fois : **le même instant repris successivement, un peu plus
tard**. Ce sont les angles qu'on voit sur Dreamcast.

Les quatre mots juste avant la table sont son bloc de réglage :

```
0x00114F40  5      la base du rembobinage
0x00114F44  0x0A   le SEUIL : dix images consecutives
0x00114F48  4      (le nombre de passes)
0x00114F4C  0      le drapeau « un short replay tourne »
```

### L'armement

En `0x0001EBCC`, dans l'étape 0 :

```
0001ebcc  r3 = [r12 + 0x6F] ; si non nul -> remet le compteur a zero
0001ebd8  r3 = [r15 + 0x19E0]            ; le mot de proprietes du coup courant
0001ebdc  rlwinm. r0, r3, 0x12, 0, 0     ; bit 0x00002000
0001ebe0  bne  -> sortie                 ;   present : pas de replay
0001ebe4  rlwinm. r0, r3, 8, 0, 0        ; bit 0x00800000
0001ebe8  beq  -> sortie                 ;   absent  : pas de replay
0001ebec  r5 = [r12 + 0x71]              ; images consecutives
0001ebf4  r0 = [0x00114F44]              ; le seuil, 10
0001ebf8  bge  -> on arme
0001ec00  r5++ ; [r12 + 0x71] = r5
0001ec18  r5 = r5 + [0x00114F40]         ; + 5
0001ec3c  [0x00114F4C] = 1
0001ec44  [r12 + 0x69] = r5 + 1          ; LE REMBOBINAGE
0001ec5c  [r12 + 0x6D] = 1               ; ARME L'ETAPE 1
0001ec68  [0x00581724] = 1
```

Et tout de suite après, il choisit **qui la caméra va suivre** : il recopie les
positions des deux combattants de `+0x94` vers `+0x190`, teste le même bit
`0x00800000` chez `r14` pour décider s'il faut échanger `r14` et `r15`, puis
range le sujet en `[[0x0007515C] + 0x3BC]` et l'autre en `+0x3C0`. Le champ
`+0x3B8` reçoit 0 ou 2 selon le bit `0x40000000` du sujet -- une variante de
cadrage.

### Et le bit 0x00800000 est une propriété du COUP

`+0x19E0` a un seul écrivain dans tout le programme : `0x000432F8`, dans
`FUN_000431F4` -- la fonction qui démarre un coup. Elle prend l'identifiant du
coup, va chercher ses données dans la table de pointeurs `0x000B4368`, et en
recopie le premier mot :

```
r14[0x678] = *proprietes_du_coup      ; 0x678 * 4 = 0x19E0
```

Donc le bit `0x00800000` n'est pas un état calculé pendant le combat : il est
**déclaré dans la donnée du coup**. La fonction le reteste elle-même quelques
lignes plus bas. Autrement dit, Sega marque dans la table des coups ceux qui
méritent un replay -- les gros projetés qui envoient dans la paroi -- et le
replay part dès que l'un d'eux tient dix images.

### La chaîne entière, d'un bout à l'autre

```
donnee du coup, table 0x000B4368
  -> FUN_000431F4 recopie le 1er mot en [combattant + 0x19E0]
  -> 0x0001EBE4 : bit 0x00800000 tenu [0x00114F44] = 10 images
  -> 0x0001EC44 : rembobinage = compteur + 5 + 1
     0x0001EC5C : [r12+0x6D] = 1
     0x0001ECC8 : le sujet suivi par la camera
  -> etape 1, 0x0001EDE0 : DESARME les quatre taches du combat
     ([0x00075124], [0x00075118], [0x00075110], [0x00075114]),
     rembobine le tampon circulaire de 320 images (0x13F au repli),
     pose le mode de camera 7 = S_REP_INIT
  -> etapes paires 0x0001F080 : joue ; etapes impaires 0x0001EF24 :
     rembobine encore, APRES avoir rappele 0x00027904 (l'init des parois,
     qui remet le masque 0x005818B4 et le compteur 0x005818D9) -- il faut
     bien remettre le mur debout pour le recasser devant la camera
  -> 0x0001F2F4 : mode 9 = SR2GAME_INIT ; si [0x00581452] != 3 (pas un
     super KO), REARME les quatre taches et le combat reprend
  -> 0x0001C4D4, dans la routine du mode 9, appelle 0x0001B8A8 = mode 6, GAME
```

Et la paroi, elle, ne casse que sous un combattant portant déjà le bit
`0x04000000` (`0x000467E4`). Le mur qui explose, la sortie de ring et le short
replay sont trois faces du même instant.

---

## La caméra du replay est le mode 38/39, que Sega appelle PROTO2

Frédéric a posé la question autrement : « pose une sonde sur le port pc, je vais
exploser un mur dans un décor d'origine ». La sonde (`VF3_CAM_LOG`) relève, à
chaque changement, le champ `+0xE2` de la structure de caméra -- qui n'est pas un
compte rendu mais **l'index de répartition** que `0x00019078` utilise pour sauter
dans la table de `0x0001AD2C`. Le relever, c'est relever la routine qui tourne.

Voici ce qu'un vrai mur explosé donne, sur TOWER, sans injection ni levier :

```
3043  etat 7/13  JUDGE          masque 0  morceaux 0
3044  etat 7/14  JUDGE_DSP      masque 2  morceaux 1   <- le mur casse
3236  mode 38 PROTO2_INIT  etat 7/15  REPLAY_INT
3237  mode 39 PROTO2       etat 7/16  REPLAY_DSP
3301  mode 39 PROTO2       masque 2  morceaux 1        <- le mur RECASSE
3494  mode 39 PROTO2       etat 7/19
3495  mode 5 GAME_INIT     etat 7/6                    <- manche suivante
```

Donc la caméra cherchée depuis deux jours n'est **ni** `S_REPLAY` (7/8/9) **ni**
`SUPER_KO` (26/27) : c'est **38 `PROTO2_INIT`** et **39 `PROTO2`**, routines
`0x0001DAA4` et `0x0001DD60`. Un nom de créneau de prototype, mais c'est celui
que le jeu expédié emploie pour le replay de fin de manche.

Le code le confirme sans la mesure, une fois qu'on sait où regarder : dans
`REPLAY_INT` (`0x0000D6E0`),

```
0000d8a8  li   r4, 0x26        ; 38
0000d8ac  stb  r4, 0xe2(r5)    ; [[0x0007515C] + 0xE2] = PROTO2_INIT
```

Et le mur **recasse** pendant le replay (le masque et le compteur de morceaux
reviennent à l'image 3301) -- exactement ce que prévoyait la lecture des étapes
qui rappellent `0x00027904`, l'init des parois.

### Ce que ça corrige

Deux jours de recherche portaient sur les mauvais modes. `S_REP_INIT`/`S_REPLAY`
existent bien et sont armés par la cassure d'armure, mais ce n'est pas ce que
Frédéric voyait ; `SUPER_KO` non plus, il l'avait dit dès la première capture.
La leçon de méthode est la même que la veille : une chaîne décodée reste une
hypothèse sur ce qui TOURNE tant qu'on n'a pas relevé l'index de répartition.

### Ce que la sonde a aussi tranché

- `porte 00000000` sur toutes les lignes : le bit `0x04000000` de `0x00591D14`
  n'est jamais posé, la tâche du replay n'est pas coupée. La piste de la veille
  est morte.
- L'init de cette tâche tourne vraiment : les PC échantillonnés tombent tous
  dans `0x0001E6BC`-`0x0001E6DC`, la boucle déroulée qui efface le tampon
  d'enregistrement à partir de `0x00591E18`, une fois par manche.

---

## La liste de dessin du cylindre, enfin lue -- et mon port en fait la moitié

Frédéric, en regardant la Dreamcast : « l'orientation du cylindre est totalement
différente, il est oblique, plongeant vers la droite, il tourne sur lui-même, et
remonte doucement vers le ring ». Un phénomène nommé, enfin, au lieu d'un signe à
vérifier.

### Lever le blocage de Ghidra

`1ST_READ.BIN` est importé en binaire brut : pas de point d'entrée, pas de
symboles. Ghidra ne désassemble que ce qu'il atteint par le flot, soit 32,4 % du
fichier, et `0x8C048878` tombe dans le reste -- atteint par adresse calculée.
D'où le refus `Function body must contain the entrypoint` : sans instruction à
l'entrée, le corps calculé est vide. `analysis_run` n'y peut rien, l'analyse suit
le flot. Il faut **forcer** le désassemblage, comme `FV2DCNommer.java` le fait
déjà pour les chargeurs. D'où `FV2DCForcer.java`, qui efface la plage
`0x8C048878`-`0x8C048B72` et y applique un `DisassembleCommand` explicite.

### Ce que la liste fait vraiment

Les cinq fonctions, résolues depuis le pool :

```
0x8C0BAA90   empiler        0x8C0BB1F0   translater (fr4, fr5, fr6)
0x8C027F0C   dessiner       0x8C0BAA40   depiler
0x8C0BD820   ???            range TROIS flottants en 0x8C126170, puis appelle 0x8C0C34DC
```

La translation reçoit bien `(0, hauteur, 0)` : `fmov fr15, fr4` et
`fmov fr15, fr6` mettent x et z à zéro, seul `fr5` porte la valeur. Les copies
sont donc sur l'axe Y seul, et la base est posée avant la boucle avec
`neg r1, r1` quand le drapeau de manche vaut 1.

**Mais le motif n'est pas une simple répétition.** Entre les groupes, et
**hors** des `empiler`/`dépiler`, la routine appelle `0x8C0BD820` avec trois
flottants. `fr13` vaut 1,0 (chargé par `FLDI1` en `0x8C0488E0`) :

```
8c0489d4   (0,9 ; 0,9 ; 1,0)
8c0489f6   (0,9 ; 1,0 ; 0,9)
8c048a16   (0,7 ; 0,7 ; 0,9)
```

Étant hors de la pile, ces transformations **s'accumulent** sur la matrice
extérieure et s'appliquent à toutes les copies suivantes. La colonne n'est donc
pas un réseau uniforme : elle est **progressivement déformée**, sur des axes qui
alternent, à mesure qu'on s'éloigne.

### Deux écarts avec le port, décodés

1. **Le nombre de copies.** Le pool va de ±500 à ±3500 -- sept paires, soit
   quinze exemplaires avec la base. `anime.txt` dit `copies 5`, soit onze. Deux
   paires manquent, ±3000 et ±3500.
2. **Les déformations cumulées.** Le port n'en a aucune. Il dessine onze copies
   identiques ; la Dreamcast en dessine quinze de plus en plus écrasées, sur des
   axes alternés.

C'est très probablement là qu'est l'obliquité décrite : une colonne uniforme ne
peut pas pencher, une colonne progressivement écrasée sur des axes alternés le
peut.

### Ce qui n'est PAS établi

Que `0x8C0BD820` soit une mise à l'échelle plutôt qu'une rotation. Elle range
trois flottants et appelle `0x8C0C34DC`, qui est un répartiteur par table de
sauts -- il faut le suivre pour trancher. Trois flottants tous ≤ 1 autour de 1,0
ressemblent à une échelle, mais « ressembler » n'est pas « lire », et on a déjà
payé cette confusion plusieurs fois aujourd'hui.

Rien de tout cela ne dépend de la manche : le seul branchement qui en dépend
reste le signe de la translation, et le port le reproduit exactement (vérifié
dans la RAM Dreamcast : drapeau 1 à la manche 1, 0 à la manche 2, et le témoin
du port donne `signe +1` puis `signe -1`).

---

## À la manche 2, c'est toute la scène qui penche -- pas le cylindre

Frédéric : « l'orientation du cylindre est totalement différente, il est oblique,
plongeant vers la droite, il tourne sur lui-même, et remonte doucement vers le
ring ». Ses propres sauvegardes Dreamcast le montrent, et elles tranchent.

Les captures sont contenues dans les sauvegardes (`etat_flycast.py --png`), donc
ce sont des images du jeu, pas des reconstitutions :

| sauvegarde | manche | drapeau | ce qu'on voit |
|---|---|---|---|
| `_3` | 1 | 1 | ring **horizontal**, cordes horizontales, vue de face |
| `_4` | 1 | 1 | idem |
| `_1` | 2 | 0 | **tout** est oblique et plonge vers la droite |
| `_2` | 2 | 0 | idem |
| (base) | 2 | 0 | idem |

Ce n'est donc pas le cylindre seul : **le plancher, les cordes rouges et les
barres blanches sont inclinés ensemble.** Un objet ne peut pas incliner le sol.

### Pourquoi ce ne peut pas être la routine de décor

La fiche de TEST sur Dreamcast (`0x8C117638`, fiche 0) ne porte **qu'un seul**
crochet de code :

```
+0x10  0            +0x18  0x8C048878   <- la seule routine
+0x14  0            +0x1c  0
+0x20  0x8C119BE0   +0x24  0x8C114110
+0x30  5,0          +0x34  99,99        +0x38  2,8
```

Et cette routine, désassemblée en entier (`FV2DCForcer.java`), ne contient
aucune rotation : trois branchements conditionnels, une translation
`(0, ±hauteur, 0)`, et une liste figée de quinze dessins. Les seules valeurs
non géométriques qu'elle pose -- `(0,9 ; 0,9 ; 1,0)`, `(0,9 ; 1,0 ; 0,9)`,
`(0,7 ; 0,7 ; 0,9)` via `0x8C0BD820` -- partent en `0x8C126180`, où la boucle de
sommets `0x8C0C3902` les multiplie composante par composante juste avant
l'écriture dans la file du PowerVR. C'est une **modulation**, très probablement
la couleur, et en tout cas pas de la géométrie.

### Ce que le signe fait vraiment, et il est déjà porté

« Remonte doucement vers le ring » est le `+hauteur` de la manche 2, et le port
le reproduit exactement : drapeau Dreamcast 1 à la manche 1 et 0 à la manche 2
(lu dans la RAM des sauvegardes), témoin du port `signe +1` puis `signe -1`. Ce
morceau-là n'a jamais été en cause.

### Ce qui reste à trancher, et comment

L'obliquité vient soit de la **caméra** (un roulis), soit d'une rotation posée
sur l'objet de décor **en dehors** de sa routine. Les images seules ne le disent
pas : il faudrait voir si les combattants penchent avec la scène ou restent
droits. Sur `_2` ils paraissent droits sur un sol penché, ce qui plaiderait pour
une rotation de l'objet ; sur `_1` l'un d'eux penche, ce qui plaiderait pour la
caméra. On ne tranche pas sur une impression.

Ce qui tranchera : lire la **matrice de vue** dans les sauvegardes des deux
manches. Si son vecteur « haut » est incliné à la manche 2, c'est la caméra ;
s'il est vertical, c'est l'objet. Les deux sauvegardes de chaque manche sont là,
et `etat_flycast.py` lit n'importe quelle adresse.

### Deux écarts du port, établis au passage

1. Les copies vont de ±500 à **±3500** -- quinze exemplaires. `anime.txt` dit
   `copies 5`, soit onze. Deux paires manquent.
2. Le port ne module rien. La Dreamcast teinte et assombrit les copies
   lointaines, cumulativement.

---

## Il n'y a pas de vitesse de rotation : c'est une courbe à clés

Frédéric : « retrouve dans le code ou les savestates la vitesse de rotation, pas
d'estimation ». Le code répond, et la réponse est qu'une vitesse n'existe pas.

### Pourquoi on ne trouvait pas d'incrément

Balayage exhaustif du binaire : il n'y a que **cinq** créneaux littéraux pointant
sur les trois angles `0x8C1C039C / A0 / A4`, et leurs lecteurs sont

- `FUN_8C0291AA` (`0x8C029274`), qui les **lit** tous les trois, les passe à trois
  fonctions de rotation (`0x8C0BAED0`, `0x8C0BAE10`, `0x8C0BAC60`) puis range
  XMTRX en `0x8C1C03AC` via `FUN_8C0B9BC0` -- ce sont bien les trois angles
  d'Euler du décor ;
- `0x8C0293FC`, un **affichage de debug** de ces trois angles ;
- `FUN_8C03D218` (`0x8C03D3AC`), un aide 2D qui y écrit des **entiers**, donc
  réutilise la zone comme brouillon ;
- `0x8C04AB9C`, qui **lit** `0x8C1C03A0` et y ajoute `0x4000` dans un registre --
  et c'est une boucle de **quatre quarts de tour** (`mov #4,r3 ; cmp/ge ; bf/s`)
  d'un autre décor, pas un incrément par image.

Aucun code n'y écrit un angle par un littéral. L'angle vit ailleurs et y est
recopié.

### Où il vit vraiment

Une recherche de corrélation sur les sauvegardes donne trois adresses portant la
même valeur aux trois manches 2 : `0x8C1C03A0`, `0x8C0E454E` et `0x8C188124`.
Les littéraux du binaire pointent sur `0x8C188118`, donc **l'angle est le champ
`+0x0C` d'une structure en `0x8C188118`**.

Trois fonctions chargent cette structure : `FUN_8C013CF4`, `FUN_8C046478` et
`FUN_8C0465F4`.

### Et `FUN_8C0465F4` est un évaluateur de courbe

Elle reçoit un tableau de **huit canaux**, chacun décrit par un couple
(table de clés, nombre de clés), et appelle `FUN_8C046752(temps, table, nombre)`
pour chacun. Le temps commun vient de `DAT_8C046770 / DAT_8C046774`. Chaque
résultat est mis à l'échelle par `DAT_8C04677C` puis rangé dans la structure,
dont `+0x0C`.

**Donc l'angle suit une courbe à clés, pas un incrément par image.** C'est la
raison de fond pour laquelle mes trois points (32,22°, 54,16°, 61,26°) donnaient
deux « vitesses » dans un rapport de trois : ce n'étaient pas des vitesses, mais
trois abscisses quelconques sur une courbe.

### Ce que ça veut dire pour le port

Porter cette rotation exactement demande d'**extraire la courbe**, pas de régler
un nombre : trouver le tableau de huit canaux que le décor d'entraînement
utilise à la manche 2, et lire ses clés. C'est un travail de données, du même
genre que l'extraction des décors, et il a un début net -- les trois appelants
de `0x8C188118`.

En attendant, `VF3_SPIN` reste sans défaut : le port ne tourne pas plutôt que de
tourner faux.

---

## Le cylindre de TEST, reglé : axe X, -3,8 unités par image

Frédéric, après deux jours : « tu as toutes les données pour comprendre le
fonctionnement de ce stage ». Il avait raison, et sa description portait la
réponse -- **trois** choses, dont deux permanentes : le cylindre tourne sur
lui-même, il a un angle différent du ring, et il monte ou descend. Je cherchais
une différence entre manches.

### La vitesse, mesurée

Deux sauvegardes de la MEME session (les combattants y sont identiques au bit
près), à douze secondes d'intervalle :

    compteur 0x8C288528   178848 -> 194488    15640, et 15640/46 = 340,0 images
    hauteur  0x8C110FD4      381 ->    220    381+340 = 721, moins 501 = 220
    angle    0x8C1C03A0    -9860 -> -11152    -1292

La hauteur confirme le décompte d'images **toute seule**, par son cycle de 501 :
elle tombe sur 220 exactement. Deux grandeurs indépendantes, un seul nombre
d'images. Donc **-1292 / 340 = -3,8000 unités par image**, soit -0,02087 degré,
un tour en 287 secondes.

### L'axe, et l'erreur de convention

`FUN_8C0B9BC0` écrit `fr0..fr15`, c'est-à-dire XMTRX, qui est en **colonnes**.
Je l'avais lu en rangées. Le calcul refait dans les deux conventions :

    colonnes, monde   R = M2.M1t   axe ( 1,000 -0,000  0,000)   54,16 deg
    colonnes, modele  S = M1t.M2   axe (-0,000  0,906  0,423)   54,16 deg
    rangees,  monde                axe ( 0,000 -0,906 -0,423)   <- mon erreur

Les 25 degrés existent, mais c'est l'axe dans l'espace du **modèle**. En
coordonnées de monde la rotation est un basculement autour de **X** -- soit, mot
pour mot, « oblique, plongeant vers la droite ».

### Il n'y a pas de condition de manche

Trois sauvegardes à la manche 2 portaient un angle non nul et deux à la manche 1
un angle nul : la corrélation était trop belle, et je l'ai prise pour une loi.
Deux sauvegardes fraîches, prises **toutes deux à la manche 2** et à 540 images
d'écart, donnent un angle rigoureusement nul dans les deux. La parité n'y est
pour rien.

### Ce qui n'a pas besoin d'être porté

La matrice de base est fixe et identique dans les quatre sauvegardes d'angle nul
(deux manche 1, deux manche 2). Deux vérifications locales suffisent à montrer
qu'elle est déjà acquise :

- `vers_real3d.py` sort les modèles en coordonnées de **monde** (`--cam
  identite`), donc aucune matrice d'objet n'est cuite *par lui* ;
- mais la boîte englobante de `export_decor/TEST/TEST.obj` vaut x et z de -1000
  à +1000 et y de -500 à +500 : le cylindre est **déjà debout**, axe vertical.
  Le `modèle X -> monde Y` de la matrice est donc déjà dans la donnée, et la
  réappliquer coucherait le cylindre.

Quant au lacet de 25 degrés qui reste : sur un cylindre de révolution
parfaitement symétrique, une rotation autour de son axe vertical est
**géométriquement invisible**. Rien à porter.

---

﻿## L''armure : un seuil de dégâts, et non une propriété du coup

Question laissée ouverte : des deux propriétés que le coup fatal doit porter
pour armer la cinématique de super KO -- `[attaquant+0x70] & 8` et
`[attaquant+0xE8] & 2` -- laquelle signifie « ce coup brise l''armure ».

**Ni l''une ni l''autre.** La rupture d''armure est un seuil de dégâts, et elle
ne consulte aucun des deux. `FUN_00067E90` :

    si (f44 & 5) == 0 :   si [+0xF38] > [+0xF40]  ->  f44 |= 1    piece HAUTE
    si (f44 & A) == 0 :   si [+0xF3C] > [+0xF42]  ->  f44 |= 2    piece BASSE

`+0xF38` et `+0xF3C` sont les dégâts accumulés sur chaque pièce ; `+0xF40` et
`+0xF42` leurs seuils, posés par `FUN_00067CB0` comme `[perso+0x62] x k` et
`[perso+0x64] x k`, donc la résistance propre au personnage.

### Le mot d''armure, décodé

`+0xF44` porte quatre groupes de bits, et `FUN_00067E20` fait la conversion de
l''un à l''autre :

| bits | sens |
|---|---|
| 0, 1 | la pièce VIENT de céder (pose par le seuil) |
| 2, 3 (`4`, `8`) | la pièce est TOMBEE |
| 4, 5 (`0x10`, `0x20`) | transitoires : elle vient de tomber -- le `0x30` |

`FUN_00067E20` pose `0x14` pour la haute et `0x28` pour la basse, c''est-à-dire
les deux à la fois. Et `FUN_00067CB0` efface le `0x30` à chaque passage
(`&= 0xFFFFFFCF`), ce qui en fait bien un drapeau d''une image.

### Pourquoi ça compte au-delà de l''armure

`FUN_00067CB0` n''ajoute le poids d''une pièce à la masse du combattant
(`+0xA0`) que si son bit n''est pas posé :

    si (f44 & 4) == 0 : masse += [+0xF2C]
    si (f44 & 8) == 0 : masse += [+0xF30]
    si les DEUX sont posés : *combattant |= 2

**Perdre son armure allège le personnage**, et les deux pièces perdues posent un
drapeau à part. C''est la mécanique de Fighting Vipers lue dans son code, pas
dans un manuel.

### Ce que les deux bits du super KO sont donc

Pas l''armure. `+0x70` est le troisième mot des propriétés du coup, recopié par
`FUN_000431F4` (`r14[0x1c] = puVar7[2]`) : `& 8` est donc un drapeau déclaré
dans la table des coups. `+0xE8` est un mot d''état par image, écrit un peu
partout par `FUN_000136B0`, et `0x00043E84` en teste aussi `& 0xE` pour choisir
un multiplicateur de dégâts -- ses bits bas décrivent la nature de l''attaque.

Les nommer exactement reste ouvert ; ce qui est acquis, c''est qu''ils ne
commandent pas l''armure.

---

﻿## Les deux bits du super KO, nommés

Il restait à nommer les deux propriétés que le coup fatal doit porter pour armer
la cinématique : `[attaquant+0x70] & 8` et `[attaquant+0xE8] & 2`.

### `+0x70` : le troisième mot des propriétés du coup

`FUN_000431F4` démarre un coup et recopie ses données depuis la table de
pointeurs `0x000B4368` : `r14[0x1c] = puVar7[2]`, soit `+0x70` = **mot 2 de la
donnée du coup**.

Un comptage sur toute la table tranche ce que le bit vaut :

    1199 coups lus
     566 portent 0x00800000 au mot 0   (le bit qui arme le short replay)
       3 portent 8 au mot 2            (la condition du super KO)
       3 portent LES DEUX

**Trois coups sur mille cent quatre-vingt-dix-neuf** : les identifiants 338, 916
et 1179, de mot 0 `84800000` tous les trois. Ce n'est donc pas une propriété
générique mais un **marqueur nominatif** sur trois coups du jeu entier -- ceux
qui peuvent produire un super KO.

### `+0xE8` : ce qui est arrivé au combattant cette image

`FUN_000136B0`, la résolution de contact, y pose un bit par classe de contact :
`0x1`, `0x2`, `0x200`, `0x800`... et charge `r27` du code correspondant. Ce
n'est donc pas une propriété du coup mais un **compte rendu d'une image**.

La branche du bit 2 est en `0x00013BF4`, et ce qui y mène la nomme :

    00013bd8  cmpwi   r31, 0x7
    00013be0  lwz     r3, 0x19e0(r15)
    00013be4  rlwinm. r0, r3, 8, 0, 0     le bit 0x00800000 du coup
    00013be8  beq     -> sortie
    00013bec  li      r27, 0x2
    00013bf4  ori     r2, r2, 0x2         +0xE8 |= 2

C'est **le même bit `0x00800000`** que celui qui arme le short replay. Et la
suite de la branche incrémente `[+0x6053]`, le compteur de touches -- celui-là
même que `0x00043E84` relit comme multiplicateur de score. Le bit 2 est donc la
classe « le coup a porté pour de bon ».

### Ce que la condition du super KO dit, en clair

    [attaquant+0x70] & 8      ce coup est l'un des TROIS coups speciaux
    [attaquant+0xE8] & 2      et il a porte pour de bon, cette image

plus le coup fatal lui-même (`0x00043E84`, énergie tombée à zéro). Les trois
conditions ensemble, et le bit 1 de `+0x5DD3` est posé sur l'attaquant.

### Ce qui reste ouvert

Quels coups sont les 338, 916 et 1179. Les nommer demanderait la table des noms
de coups, qui n''a pas été cherchée.

---

### Les trois coups ne se nomment pas encore : ce qui a ete elimine

La table des coups est **un espace de numeros global**, pas un decoupage par
personnage. Lu en `0x000432A4` :

    000432a4  subi    r11, r3, 0x1        r3 = numero de coup, 1-based
    000432a8  extsh   r11, r11
    000432ac  lis     r9, 0xb
    000432b0  addi    r9, r9, 0x4368
    000432b4  rlwinm  r0, r11, 0x2, ...
    000432b8  lwzx    r3, r9, r0          l'enregistrement du coup

La vraie base est `0x000B4364` et l'indice est le numero lui-meme (le balayage
de `0x000449E0` part de `r31 = 1`). Aucune base par personnage n'est ajoutee.
La borne vit en `[0xFF980002]`, relue par l'accesseur `0x000411CC`, qui masque
le numero sur **13 bits** -- l'espace est donc bien unique pour tout le jeu.

Trois recherches ont ete faites et n'ont rien donne ; ne pas les refaire :

1. **Une table d'index de depart par personnage** (suite croissante de 12 a 16
   valeurs couvrant 1..1199), balayee pour tous les pas de 4 a 0x100 et pour
   les demi-mots : 106 candidats, tous dans des zones de donnees graphiques,
   aucun qui tienne.
2. **Un decoupage visible dans les pointeurs** : la region `0xB7254..0xCE0A8`
   est une seule suite croissante. Les 50 ruptures sont soit de petits retours
   en arriere (des enregistrements partages), soit des sauts vers la region
   commune `0xE3570..0xE65AC` -- pas des frontieres de personnage.
3. **Un champ personnage dans l'enregistrement** : les octets `+0x0C` a `+0x11`
   comptes sur les 1199 coups donnent 7, 2, 11, 110, 33 et 133 valeurs
   distinctes. `+0x0C` est un **genre** (889 coups sur 1199 valent 2, et
   `0x000449FC` le compare justement a 2), pas un identifiant de personnage.

L'association coup -> personnage vit donc dans les **tables de commandes par
personnage**, une structure encore non localisee. C'est par la qu'il faudra
passer, et pas autrement.

Les trois enregistrements marques, pour l'y retrouver :

    coup  338  enregistrement 0x000BC890   mot2 = 00000009
    coup  916  enregistrement 0x000C836C   mot2 = 00000008
    coup 1179  enregistrement 0x000CDB14   mot2 = 00000008

Tous trois ont le meme mot 0 (`0x84800000`) et le meme genre (`+0x0C` = 2) que
leurs voisins immediats : le bit 8 du mot 2 est leur **seule** difference.

---

### La table des coups : deux tables paralleles, un espace de numeros unique

Le desassemblage complet est dans `ghidra/coups.txt`, qui n'est **pas publie**
(`ghidra/*.txt` est ignore) : c'est du code SEGA. Ce qui suit est le mecanisme.

Un coup se designe par un **numero global, 1-based**, et deux tables indexees
par ce meme numero le decrivent :

| | |
|---|---|
| `0x000B4364 + 4*n` | un pointeur vers l'enregistrement **ROM** du coup |
| `0xFF980008 + 0x18*n` | un enregistrement **RAM** de `0x18` octets, dont `+0` un pointeur |
| `0xFF980002` | le nombre de coups, borne de toutes les boucles |

`FUN_000431F4` lit les deux a la fois quand il demarre un coup : il soustrait 1
du numero, multiplie par 4 pour la ROM et par `0x18` pour la RAM. Il n'ajoute
**aucune base par personnage**. L'accesseur confirme l'unicite de l'espace en
masquant le numero sur **13 bits**.

Les champs de l'enregistrement ROM reperes a ce jour :

| champ | role |
|---|---|
| mot 0 | drapeaux du coup ; le bit `0x00800000` arme le short replay |
| mot 2 | drapeaux, dont le bit `8` du super KO -- trois coups sur 1199 |
| `+0x06` | demi-mot signe, controle contre l'enregistrement RAM |
| `+0x0C` | le **genre** du coup, un octet |

### Le genre, et la chaine qu'il forme

`+0x0C` prend sept valeurs sur les 1199 coups : `2` pour 889 d'entre eux, puis
`0`, `1`, `3`, `6`, `7`, `8`. Ce n'est pas un identifiant de personnage.

L'accesseur `FUN_000411CC` s'en sert pour **avancer de coup en coup** : on lui
donne un numero et un genre, il lit le genre a `+0x0C`, et s'il ne correspond
pas il avance d'un **pas lu dans la table `0x000A13EC`, indexee par le genre**,
puis recommence. Les genres `0` et `8` terminent la chaine : l'accesseur rend
alors `0`. C'est donc « depuis le coup n, trouve le prochain coup de genre g ».

### Un controle de coherence laisse par SEGA

`FUN_000449xx`, garde par `[0x00580F00] & 0x80`, balaye les coups `1..N` et,
pour chaque coup de genre `2`, compare le demi-mot `+0x06` de la ROM au premier
demi-mot de l'enregistrement RAM. Chaque desaccord est empile dans trois
tableaux paralleles (numero du coup, valeur ROM, valeur RAM) et la liste est
affichee a la fin. C'est un assert de developpement : le drapeau est eteint en
production.

Il confirme au passage le role des deux tables -- la RAM est censee refleter la
ROM, et un ecart est une faute, pas une variante.

---

### Le brouillard de TEST sur Dreamcast, mesure dans une sauvegarde

Une sauvegarde Flycast ne contient pas que la RAM : elle contient le banc de
registres du PowerVR2. On le trouve par ancre -- l'identifiant de la puce,
`0x17FD11DB` suivi de la revision `0x00000011`. Dans la sauvegarde du
2026-10-24 (manche 2 du decor TEST) il est a `0x26C37F` dans le flux
decompresse, a un offset IMPAIR : Flycast serialise ses structures tassees.

Le banc se valide sur des registres dont la valeur est connue d'avance :
`FB_X_CLIP = 0x027F0000` et `FB_Y_CLIP = 0x01DF0000` donnent 0..639 et 0..479,
et le groupe SPG porte les 858 x 525 du NTSC. Ce n'est donc pas un hasard de
motif.

**Attention aux offsets.** Sur PowerVR2 le brouillard est a `+0xB0`, pas
`+0xBC` :

| registre | offset | valeur | lecture |
|---|---|---|---|
| `FOG_COL_RAM` | `+0xB0` | `0x00101010` | R=16 V=16 B=16 |
| `FOG_COL_VERT` | `+0xB4` | `0x007F7F7F` | R=127 V=127 B=127 |
| `FOG_DENSITY` | `+0xB8` | `0x0000FF09` | mantisse 255/128, exposant 9 -> **1020** |
| `FOG_CLAMP_MAX` | `+0xBC` | `0xFFFFFFFF` | pas d'ecretage |
| `FOG_CLAMP_MIN` | `+0xC0` | `0x00000000` | pas d'ecretage |

La table de brouillard (`0x005F8200`, 128 entrees) porte 40 entrees non nulles,
decroissantes : `FF F8 F2 EB E5 DF D8 D2 CC C5 BF B8 B2 AC A5 9F 99 ...`

**Le brouillard n'est pas vert** : les trois canaux sont egaux dans les deux
couleurs. La teinte que Frederic decrit au loin vient donc d'ailleurs -- des
couleurs de sommet ou de la texture elle-meme. A chercher une fois le
brouillard pose.

Cote port, `r3d_scene.cpp` met `fog_density`, `fog_start` et `fog_attenuation`
a zero sur la vue injectee, exprès (`fog_layers` ne choisit qu'une vue par
priorite). Et la vue de la borne n'en porte aucun non plus : tout le journal
dit `brou 0.00/0.000/0.000`. Le brouillard de TEST est donc une donnee
Dreamcast a porter, pas un reglage a retrouver dans la borne.

### La base de LOD : l'hypothese du flou est FAUSSE

`vers_real3d.py` ecrit en dur `lod = 0x1000` dans le mot 5 de chaque en-tete.
J'ai soupconne cette constante d'etre quatre fois trop petite pour une carte
Step 2.0 (`np_scale = 1/16384`), donc de couter deux niveaux de mip. **La
mesure dit non.**

Methode. La VROM se balaye en suivant les CHAINES de polygones, pas a l'aveugle.
Deux criteres, tous deux lus dans le decodeur du port :

- les mots 1, 2 et 3 sont la normale de face en virgule fixe `(h>>8)/2^22` ;
  une longueur de 1 a 1,5 % pres ne sort pas du hasard ;
- l'en-tete suivant est a `h + 7 + (count - partages) * 4`, et la liste se
  termine sur **`h[1] & 4`**.

N'ont ete retenues que les chaines d'au moins six en-tetes **fermees sur ce
bit** : 9222 listes, 484 839 polygones. Les deux balayages precedents, sans le
bit de fin, mouraient apres chaque liste et ne trouvaient que 57 chaines -- le
critere de fermeture est ce qui fait tenir la mesure.

Distribution de `h[5] >> 8` :

    min 7   1er quartile 199   mediane 1743   3e quartile 6543   max 16777215

    >= 0x00100 : 71,7 %      >= 0x01000 : 32,7 %
    >= 0x00400 : 57,9 %      >= 0x04000 : 15,3 %

**`0x1000` = 4096 tombe entre la mediane et le troisieme quartile**, vers le
67e centile. La borne n'utilise pas une constante mais une valeur par polygone,
et la notre est dans sa plage, legerement du cote net. Le flou vient d'ailleurs.

Le candidat suivant, verifiable sans lancer : la **resolution a laquelle la
texture a ete empaquetee** (`place["w"]`, `place["h"]` dans la conversion)
comparee a celle de la texture Dreamcast d'origine.

---

### Le flou du cylindre : la texture Dreamcast n'a PAS de mipmaps

Quatre causes possibles, trois eliminees par la mesure, la quatrieme lue dans
la taille du fichier.

**La resolution.** L'entree MDL de TEST (numero 75) porte sept textures. Celle
du cylindre est l'indice 2, et elle fait **128 x 128** nativement. Le placeur
de `vers_real3d.py` la pose a sa taille native -- il ne reduit rien -- en
`(384, 0)`, declaree 128 x 128 par les codes de taille du mot 3. Aucune perte.

**La profondeur de couleur.** Le placeur choisit RGBA4, quatre bits par canal,
des qu'il juge la texture transparente. Celle-ci a **zero** texel non opaque
sur 16384, donc elle part en RGB5. Verification faite en relisant la planche
produite et en la comparant texel a texel a l'original decode : **ecart moyen
de 0,61 sur 255**, c'est-a-dire l'arrondi a cinq bits et rien d'autre.

**La base de LOD.** Voir plus haut : `0x1000` tombe au 67e centile de la
distribution de la borne. Ce n'est pas une valeur aberrante.

**La vraie cause.** La texture est stockee en **VQ** (`stockage 3`) et pese
**6144 octets** :

    2048 (livre de codes) + 128*128/4 (un octet par bloc 2x2) = 6144   exact
    la meme AVEC mipmaps  = 2048 + 5461                       = 7509

Le compte tombe juste sur la forme SANS mipmaps. La Dreamcast echantillonne
donc toujours l'unique niveau 128 x 128, a toute distance -- nette, au prix du
fourmillement. Notre conversion fabrique sept niveaux (`niveaux =
log2(min(w,h)) - 1`) et le port en choisit un plus grossier des que la surface
s'eloigne. D'ou « plus floue que sur Dreamcast ».

**Le levier.** Supprimer la chaine de mips n'est pas une option : une planche
qui n'a que le niveau 0 rend du vide des que la surface s'eloigne, c'est le
bariolage deja corrige une fois, et le commentaire de `planche()` le dit. Le
levier est donc la **base de LOD**, qu'il faut relever au-dessus de `0x1000`
pour que le port reste sur les niveaux nets. La plage de la borne va jusqu'a
`0xFFFFFF`, il y a de la marge.

Noter que la direction est celle que j'avais devinee au depart, mais pour une
raison fausse -- je croyais `0x1000` hors plage, il ne l'est pas. La vraie
raison est que la Dreamcast ne fait AUCUNE selection de niveau sur cette
texture, donc toute selection que nous faisons est une perte.

---

## Seance du 2026-10-24 : quatre changements, trois symptomes intacts

Frederic signale trois defauts sur le decor TEST injecte : texture plus floue
que sur Dreamcast, pas de brouillard, inclinaison fausse en debut de manche
paire. Quatre changements ont ete faits et construits. **Apres les quatre, les
trois symptomes sont inchanges, mot pour mot.**

C'est le fait saillant de la seance, et il ne se lit pas comme « les correctifs
ont echoue » mais comme **la premisse est fausse** : quatre causes
independantes ne manquent pas leur cible toutes les quatre.

### Ce qui a ete fait, et verifie

| | etat |
|---|---|
| Ordre de composition du cylindre | decode dans les TROIS fonctions SH-4, corrige, construit |
| Flou | fusion de l'amont : `sharp_textures`, actif par defaut |
| Brouillard | couleur mesuree `0x101010`, posee sur la vue injectee + intensite dans les en-tetes |
| Ralentissement | `gpu_3d_failed` efface, amont fusionne, injection portee sur le GPU |

Chacun verifie a sa facon : la rotation par le desassemblage des trois
fonctions et du pool litteral ; le brouillard par le banc de registres du
PowerVR2 d'une sauvegarde ; le flou par la taille VQ des textures ; le GPU par
le journal (`SDL's gpu renderer: Vulkan`, `the 3D on the GPU: started in 1 ms`,
`4194304 de texels` charges).

### Les trois pistes a ouvrir, dans cet ordre

**1. Le decor regarde n'est peut-etre pas celui qu'on croit.** La capture que
Frederic a envoyee porte « STAGE 1 » et une arene ordinaire, pas le ring
d'entrainement. Le journal ecrit `decor : index 0 (?)` -- le point
d'interrogation n'a jamais ete explique. Si le decor affiche n'est pas TEST,
**aucun** des quatre changements ne peut se voir, et les trois symptomes
survivent exactement comme observe. A verifier AVANT tout le reste.

**2. Le brouillard ne porte que sur la vue injectee.** Il est pose sur
`a_nous`, donc sur NOTRE geometrie seulement. L'arene que Frederic voit est
celle de la borne -- le lanceur dit « arene prise chez TOWER (0x77560) » -- et
elle n'en recevra jamais. Si c'est elle qu'il juge, « pas de brouillard » est
le comportement du code, pas un defaut.

**3. Le meme raisonnement vaut pour la nettete et l'inclinaison.** Les trois
jugements peuvent porter sur la geometrie de la BORNE et non sur la notre.

### Ce qu'il ne faut PAS refaire

- Chercher la cause du flou dans la base de LOD : mesure faite, `0x1000` est au
  67e centile de la borne (mediane 1743, 3e quartile 6543, sur 484839 polygones
  releves en suivant les chaines fermees sur `h[1] & 4`). Le depot amont
  documente le flou lointain comme une difference connue et lui donne un
  reglage. **J'ai re-derive de zero ce qui etait deja ecrit : lire le depot
  d'abord.**
- Chercher le brouillard a `+0xBC` dans le banc PowerVR2 : il est a **`+0xB0`**.
  `+0xBC` et `+0xC0` sont `FOG_CLAMP_MAX/MIN` et donnent `FFFFFFFF`/`00000000`,
  qu'on prend pour des couleurs.
- Conclure que la rotation Dreamcast est pre-multipliee : les trois fonctions
  (`0x8C0BAED0`, `0x8C0BAE10`, `0x8C0BB1F0`) POST-multiplient, par des `fmov`
  en mode paire vers des registres XD.

### Le prochain geste, un seul

Etablir **quel decor est a l'ecran** quand Frederic juge, et **quels modeles
portent notre geometrie**. `VF3_SCENE_LOG` et `VF3_ECHELLE` le disent deja
sans rien ajouter ; une capture d'ecran du moment juge, comparee au journal de
la meme image, tranche. Tant que ce point n'est pas etabli, tout correctif est
pose a l'aveugle -- et quatre l'ont deja ete.

---

## Portée et limites

Ces notes portent sur la révision japonaise `fvipers2` telle que reconnue par
Supermodel. Les adresses citées sont des adresses **RAM**, valides une fois le
programme décompressé. Elles se retrouvent telles quelles dans l'image tirée
du gzip de la CROM, ce qui rend le patch permanent possible.

Le dépôt ne contient **aucune sortie de décompilateur** : les mécanismes sont
décrits, pas retranscrits. Les adresses, valeurs et comportements relèvent de
la documentation, dans l'esprit des projets de préservation.

Aucune donnée de jeu n'est distribuée ici. Les outils supposent que vous
disposez déjà de votre propre copie et d'une installation de Supermodel.
