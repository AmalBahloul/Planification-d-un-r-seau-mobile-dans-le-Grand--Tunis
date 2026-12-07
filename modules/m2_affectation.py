"""
MODULE 2 — Rattachement des quartiers aux antennes (PLNE, problème d'affectation avec capacités)
Responsable : Membre 2
Entrées  : antennes installées (Module 1), zones   Sorties -> Modules 3, 4, 7 : trafic de chaque antenne

    min  Σ_i Σ_a t_i d_ia x_ia + p Σ_i t_i u_i      distance pondérée par le trafic (qualité du signal)
    s.c. Σ_{a ∈ C_i} x_ia + u_i = 1        ∀ i     chaque quartier est rattaché à une antenne (ou non servi)
         Σ_i t_i x_ia ≤ Cap_a              ∀ a     capacité de l'antenne
         x_ia, u_i ∈ {0,1}
"""
import gurobipy as gp
from gurobipy import GRB

from donnees import distance_km
from .commun import nouveau_modele, infos


def module2_affectation(D, r1, facteur_demande=1.0):
    zones, sites = D["zones"], D["sites"].set_index("id")
    A = r1["installees"]
    t = {z.id: z.trafic_mbps / 1000 * facteur_demande for z in zones.itertuples()}
    pos_z = {z.id: (z.lat, z.lon) for z in zones.itertuples()}
    couples = [(i, a) for i in t for a in r1["couverture"][i] if a in A]
    dist = {(i, a): distance_km(*pos_z[i], sites.at[a, "lat"], sites.at[a, "lon"]) for (i, a) in couples}
    zones_servables = sorted({i for i, _ in couples})
    p = D["params"]["penalite_non_servi_kTND_par_gbps"]

    m = nouveau_modele("M2_affectation")
    x = m.addVars(couples, vtype=GRB.BINARY, name="x")
    u = m.addVars(zones_servables, vtype=GRB.BINARY, name="u")
    m.setObjective(gp.quicksum(t[i] * dist[i, a] * x[i, a] for (i, a) in couples)
                   + p * gp.quicksum(t[i] * u[i] for i in zones_servables), GRB.MINIMIZE)
    for i in zones_servables:
        m.addConstr(gp.quicksum(x[i, a] for (ii, a) in couples if ii == i) + u[i] == 1, name=f"rattachement_{i}")
    for a in A:
        m.addConstr(gp.quicksum(t[i] * x[i, aa] for (i, aa) in couples if aa == a) <= sites.at[a, "capacite_gbps"],
                    name=f"capacite_{a}")
    m.optimize()

    rattachement = {i: a for (i, a) in couples if x[i, a].X > 0.5}
    trafic_antenne = {a: sum(t[i] for i in rattachement if rattachement[i] == a) for a in A}
    non_servies = [i for i in zones_servables if u[i].X > 0.5]
    return {"rattachement": rattachement, "trafic_antenne": trafic_antenne,
            "capacite_antenne": {a: float(sites.at[a, "capacite_gbps"]) for a in A},
            "non_servies": non_servies, "trafic_non_servi_gbps": sum(t[i] for i in non_servies),
            "distance_moyenne_km": round(sum(dist[i, a] * t[i] for i, a in rattachement.items())
                                         / max(1e-9, sum(t[i] for i in rattachement)), 2),
            "infos": infos(m, "PLNE")}
