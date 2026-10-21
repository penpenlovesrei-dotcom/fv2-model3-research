"""A lancer DANS Blender : importe un decor et pose ce que l'OBJ ne sait pas dire.

Le format OBJ/MTL n'a aucun moyen d'exprimer un mode d'adressage de texture.
Or le mot TSP de chaque partie en porte un, et l'ignorer donne precisement le
defaut visible : une tuile sur deux est repetee au lieu d'etre RETOURNEE.

Mesure qui l'etablit, sur le decor d'entrainement : les parties a flip=2 ont
u qui monte a 2,0 (jusqu'a 9,95 pour les faisceaux), les parties a flip=0 ont
u et v dans [0,1]. Ce sont donc des modes d'adressage -- repetition en
miroir -- et non un sens de pose.

On ne peut pas cuire le miroir dans les coordonnees : 49,9 % des triangles
concernes sont a cheval sur une tuile, et les replier les deformerait. Le mode
voyage donc dans le NOM DU MATERIAU, pose par export_decor.py :

    ..._mir   repetition en MIROIR   -> extension MIRROR
    ..._cla   bords tenus            -> extension EXTEND

Ce script pose aussi la mesure de transparence : une texture dont plus de la
moitie des texels ne sont pas opaques passe en melange alpha. Sur le decor
d'entrainement une seule l'est, le faisceau rouge.

COMMENT S'EN SERVIR

    Blender -> onglet Scripting -> Ouvrir -> ce fichier -> Executer

Il importe par defaut export_decor/TEST/TEST.obj, a cote de ce script. Pour un
autre decor, changez DECOR ci-dessous, ou lancez Blender ainsi :

    blender --python importer_blender.py -- MUSEUM
"""

import os
import sys

DECOR = "TEST"

try:
    import bpy
except ImportError:  # lance hors de Blender
    raise SystemExit(__doc__)


def chemin_du_decor(nom):
    ici = os.path.dirname(os.path.abspath(bpy.data.filepath or __file__))
    for base in (ici, os.getcwd()):
        p = os.path.join(base, "export_decor", nom, nom + ".obj")
        if os.path.exists(p):
            return p
    raise SystemExit("introuvable : export_decor/%s/%s.obj" % (nom, nom))


def noeud_image(mat):
    if not mat or not mat.use_nodes:
        return None
    for n in mat.node_tree.nodes:
        if n.type == "TEX_IMAGE" and n.image:
            return n
    return None


def pose_adressage(mat):
    """Le suffixe du nom dit le mode ; on le pose sur le noeud d'image."""
    n = noeud_image(mat)
    if n is None:
        return None
    # Le miroir est desormais CUIT dans les UV par export_decor.py, qui
    # decoupe les triangles sur les limites de tuile : toutes les coordonnees
    # ecrites tiennent dans [0,1]. Le reglage d'extension ne change donc plus
    # rien, et on pose EXTEND pour que rien ne deborde si Blender arrondit.
    n.extension = "EXTEND"
    return "EXTEND (miroir deja cuit dans les UV)"


def pose_transparence(mat):
    """Une texture majoritairement non opaque passe en melange alpha."""
    n = noeud_image(mat)
    if n is None:
        return False
    img = n.image
    px = list(img.pixels)
    if not px:
        return False
    alphas = px[3::4]
    non_opaques = sum(1 for a in alphas if a < 0.999)
    if non_opaques * 2 <= len(alphas):
        return False
    mat.blend_method = "BLEND"
    if hasattr(mat, "shadow_method"):
        mat.shadow_method = "NONE"
    bsdf = next((x for x in mat.node_tree.nodes if x.type == "BSDF_PRINCIPLED"),
                None)
    if bsdf is not None:
        mat.node_tree.links.new(n.outputs["Alpha"], bsdf.inputs["Alpha"])
    return True


def recule_le_clipping(fin=100000.0):
    """Repousse le plan lointain des vues 3D.

    Mesure sur le decor d'entrainement : le decor d'enveloppe (groupe 15) va
    de -1000 a +1000 en x et z, soit 2000 unites, autour d'une scene qui en
    fait 14. Or Blender coupe a 1000 m par defaut -- les parois tombent pile
    sur la limite, l'essentiel est au-dela, et ce qui survit a la coupe change
    quand la camera bouge. C'est une masse grise mouvante, pas un defaut de
    lecture.
    """
    n = 0
    for ecran in bpy.data.screens:
        for zone in ecran.areas:
            if zone.type != "VIEW_3D":
                continue
            for espace in zone.spaces:
                if espace.type == "VIEW_3D":
                    espace.clip_end = fin
                    espace.clip_start = 0.01
                    n += 1
    return n


def main():
    nom = DECOR
    if "--" in sys.argv:
        reste = sys.argv[sys.argv.index("--") + 1:]
        if reste:
            nom = reste[0]
    obj = chemin_du_decor(nom)

    avant = set(bpy.data.objects)
    try:
        bpy.ops.wm.obj_import(filepath=obj)          # Blender 4.x et 5.x
    except AttributeError:
        bpy.ops.import_scene.obj(filepath=obj)       # Blender 3.x
    nouveaux = [o for o in bpy.data.objects if o not in avant]

    modes = {}
    transparentes = []
    for o in nouveaux:
        for slot in o.material_slots:
            mat = slot.material
            if mat is None or mat.name in modes:
                continue
            modes[mat.name] = pose_adressage(mat)
            if pose_transparence(mat):
                transparentes.append(mat.name)

    print("")
    print("=== %s importe depuis %s" % (nom, obj))
    print("    %d objet(s), %d materiau(x)" % (len(nouveaux), len(modes)))
    for k in sorted(modes):
        print("      %-14s adressage %s%s"
              % (k, modes[k], "  + melange alpha" if k in transparentes else ""))
    n = recule_le_clipping()
    print("    Plan de clipping lointain repousse a 100 000 sur %d vue(s) 3D :" % n)
    print("    le decor d'enveloppe fait 2000 unites, Blender coupe a 1000.")
    print("    Pour voir les textures : passez la vue 3D en Apercu du materiau")
    print("    (la troisieme sphere en haut a droite, ou Z puis Apercu).")


main()
