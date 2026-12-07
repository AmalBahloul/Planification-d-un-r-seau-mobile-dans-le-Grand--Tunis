"""Fonctions communes à tous les modules."""
import gurobipy as gp


def nouveau_modele(nom):
    m = gp.Model(nom)
    m.Params.OutputFlag = 0      # pas d'affichage Gurobi dans la console
    m.Params.TimeLimit = 60
    return m


def infos(m, type_modele):
    """Taille du modèle et résultat, affichés dans l'application et le rapport."""
    return {"type": type_modele, "variables": m.NumVars, "variables entières": m.NumIntVars,
            "contraintes": m.NumConstrs, "objectif": round(m.ObjVal, 2), "temps (s)": round(m.Runtime, 3)}


class ModuleManquant(Exception):
    """Levée quand un module est lancé avant les modules dont il a besoin."""
