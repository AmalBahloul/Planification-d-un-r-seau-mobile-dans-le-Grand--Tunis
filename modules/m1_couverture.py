"""
MODULE 1 — Choix des antennes à installer (PLNE, problème de couverture)
Responsable : Membre 1
Entrées  : zones, antennes candidates            Sorties -> Modules 2, 3, 7 : antennes installées

    min  Σ_j f_j y_j                       coût total des antennes
    s.c. Σ_{j ∈ C_i} y_j ≥ 1      ∀ i      chaque quartier est couvert par au moins une antenne
         y_j ∈ {0,1}
    C_i = antennes situées à moins de leur rayon de couverture du quartier i
"""
import gurobipy as gp
from gurobipy import GRB

from donnees import distance_km
from .commun import nouveau_modele, infos


def module1_couverture(D, antennes_en_panne=()):
    zones = D["zones"]
    sites = D["sites"][~D["sites"].id.isin(antennes_en_panne)]
    J = list(sites.id)
    f = dict(zip(sites.id, sites.cout_kTND))
    C = {z.id: [s.id for s in sites.itertuples() if distance_km(z.lat, z.lon, s.lat, s.lon) <= s.rayon_km]
         for z in zones.itertuples()}
    non_couvertes = [i for i in C if not C[i]]

    m = nouveau_modele("M1_couverture")
    y = m.addVars(J, vtype=GRB.BINARY, name="y")
    m.setObjective(gp.quicksum(f[j] * y[j] for j in J), GRB.MINIMIZE)
    for i in C:
        if C[i]:
            m.addConstr(gp.quicksum(y[j] for j in C[i]) >= 1, name=f"couverture_{i}")
    m.optimize()

    trafic_perdu = sum(z.trafic_mbps / 1000 for z in zones.itertuples() if z.id in non_couvertes)
    return {"installees": [j for j in J if y[j].X > 0.5], "couverture": C, "non_couvertes": non_couvertes,
            "trafic_non_couvert_gbps": trafic_perdu, "cout": round(m.ObjVal, 1), "infos": infos(m, "PLNE")}
