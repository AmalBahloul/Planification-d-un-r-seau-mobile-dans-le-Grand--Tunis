"""
MODULE 3 — Calendrier d'installation des antennes (PLNE, ordonnancement)
Responsable : Membre 3
Entrées  : antennes installées (Module 1), trafic de chaque antenne (Module 2)
Sorties  : semaine de mise en service de chaque antenne

    min  Σ_a Σ_w T_a · w · y_aw                 mettre en service tôt les antennes à fort trafic
    s.c. Σ_w y_aw = 1                ∀ a        chaque antenne est installée une fois
         Σ_a y_aw ≤ E                ∀ w        nombre d'équipes d'installation par semaine
         Σ_a f_a y_aw ≤ B            ∀ w        budget d'installation par semaine
         y_aw ∈ {0,1}
"""
import gurobipy as gp
from gurobipy import GRB

from .commun import nouveau_modele, infos


def module3_installation(D, r1, r2, equipes=None, budget=None):
    P = D["params"]
    E = equipes if equipes is not None else P["equipes_par_semaine"]
    B = budget if budget is not None else P["budget_installation_semaine_kTND"]
    A = r1["installees"]
    W = list(range(1, P["nb_semaines"] + 1))
    T = r2["trafic_antenne"]
    f = dict(zip(D["sites"].id, D["sites"].cout_kTND))
    m = nouveau_modele("M3_installation")
    y = m.addVars(A, W, vtype=GRB.BINARY, name="y")
    m.setObjective(gp.quicksum(T[a] * w * y[a, w] for a in A for w in W), GRB.MINIMIZE)
    for a in A:
        m.addConstr(y.sum(a, "*") == 1, name=f"une_fois_{a}")
    for w in W:
        m.addConstr(y.sum("*", w) <= E, name=f"equipes_{w}")
        m.addConstr(gp.quicksum(f[a] * y[a, w] for a in A) <= B, name=f"budget_{w}")
    m.optimize()
    if m.Status != GRB.OPTIMAL:
        return {"infaisable": True, "semaine": {}, "progression": [],
            "fin_chantier": None, "delai_moyen_pondere": None,
            "infos": {"type": "PLNE", "variables": m.NumVars,
                      "variables entières": m.NumIntVars,
                      "contraintes": m.NumConstrs,
                      "objectif": None, "temps (s)": round(m.Runtime, 3)}}

    
    semaine = {a: next(w for w in W if y[a, w].X > 0.5) for a in A}
    total = sum(T.values())
    progression = [{"semaine": w, "antennes": ", ".join(a for a in A if semaine[a] == w),
                    "trafic_en_service_gbps": round(sum(T[a] for a in A if semaine[a] <= w), 2)} for w in W]
    return {"semaine": semaine, "progression": progression,
            "fin_chantier": max(semaine.values()) if semaine else 0,
            "delai_moyen_pondere": round(sum(T[a] * semaine[a] for a in A) / max(total, 1e-9), 2),
            "infos": infos(m, "PLNE")}
