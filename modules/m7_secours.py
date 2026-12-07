"""
MODULE 7 — Équipements de secours contre les coupures (PLNE, problème du sac à dos)
Responsable : Membre 7
Entrées  : trafic des antennes (Module 2), charge des data centers (Module 4)
Sorties  : sites équipés de batteries / groupes de secours, trafic protégé

    max  Σ_k v_k b_k                    trafic protégé en cas de coupure d'électricité
    s.c. Σ_k c_k b_k ≤ Budget           budget de sécurisation
         Σ_{k data center} b_k ≥ 1      au moins un data center sécurisé
         b_k ∈ {0,1}
    k = antennes installées (batterie) et data centers utilisés (groupe électrogène)
"""
import gurobipy as gp
from gurobipy import GRB

from .commun import nouveau_modele, infos


def module7_secours(D, r2, r4, budget=None):
    budget = D["params"]["budget_secours_kTND"] if budget is None else budget
    cout_bat = dict(zip(D["sites"].id, D["sites"].cout_batterie_kTND))
    cout_gen = dict(zip(D["datacenters"].id, D["datacenters"].cout_groupe_secours_kTND))
    items = {}
    for a, v in r2["trafic_antenne"].items():
        if v > 0:
            items[a] = {"type": "antenne", "valeur": v, "cout": cout_bat[a]}
    for d, v in r4["charge"].items():
        if v > 0:
            items[d] = {"type": "data center", "valeur": v, "cout": cout_gen[d]}
    K = list(items)

    m = nouveau_modele("M7_secours")
    b = m.addVars(K, vtype=GRB.BINARY, name="b")
    m.setObjective(gp.quicksum(items[k]["valeur"] * b[k] for k in K), GRB.MAXIMIZE)
    m.addConstr(gp.quicksum(items[k]["cout"] * b[k] for k in K) <= budget, name="budget")
    m.addConstr(gp.quicksum(b[k] for k in K if items[k]["type"] == "data center") >= 1, name="un_data_center")
    m.optimize()

    choix = [k for k in K if b[k].X > 0.5]
    tableau = [{"site": k, "type": items[k]["type"], "trafic_gbps": round(items[k]["valeur"], 2),
                "cout_kTND": items[k]["cout"], "equipe": "oui" if k in choix else "non"} for k in K]
    return {"choix": choix, "tableau": tableau, "trafic_protege_gbps": round(m.ObjVal, 2),
            "depense": sum(items[k]["cout"] for k in choix), "budget": budget, "infos": infos(m, "PLNE")}
