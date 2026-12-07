"""
MODULE 5 — Plan d'achat de serveurs sur 4 trimestres (PLM)
Responsable : Membre 5
Entrées  : charge de chaque data center (Module 4), croissance de la demande
Sorties -> Module 6 : capacité installée par data center et par trimestre

    min  Σ_d Σ_t ( F z_dt + q_d n_dt + r k_dt )
    s.c. Cap_d + s_d Σ_{τ≤t} n_dτ + k_dt ≥ B_d g_t    ∀ d, t   besoin couvert (k = cloud loué)
         n_dt ≤ Nmax z_dt                            ∀ d, t   pas d'achat sans intervention
         z_dt ∈ {0,1}, n_dt ∈ ℕ, k_dt ≥ 0
"""
import gurobipy as gp
from gurobipy import GRB

from .commun import nouveau_modele, infos


def module5_serveurs(D, r4, facteur_cloud=1.0):
    P = D["params"]
    dcs = D["datacenters"][D["datacenters"].id.isin(r4["charge"].keys())]
    Dc = list(dcs.id)
    g = P["croissance"]
    Tr = list(range(1, len(g) + 1))
    q = dict(zip(dcs.id, dcs.cout_serveur_kTND))
    s = dict(zip(dcs.id, dcs.capa_serveur_gbps))
    cap = dict(zip(dcs.id, dcs.capacite_gbps))
    r = P["cout_cloud_kTND_par_gbps"] * facteur_cloud
    besoin = {(d, t): r4["a_absorber"][d] * g[t - 1] for d in Dc for t in Tr}

    m = nouveau_modele("M5_serveurs")
    z = m.addVars(Dc, Tr, vtype=GRB.BINARY, name="z")
    n = m.addVars(Dc, Tr, vtype=GRB.INTEGER, lb=0, name="n")
    k = m.addVars(Dc, Tr, lb=0, name="k")
    m.setObjective(gp.quicksum(P["cout_fixe_extension_kTND"] * z[d, t] + q[d] * n[d, t] + r * k[d, t]
                               for d in Dc for t in Tr), GRB.MINIMIZE)
    for d in Dc:
        for t in Tr:
            m.addConstr(cap[d] + s[d] * gp.quicksum(n[d, u] for u in Tr if u <= t) + k[d, t] >= besoin[d, t],
                        name=f"besoin_{d}_{t}")
            m.addConstr(n[d, t] <= P["serveurs_max_par_trimestre"] * z[d, t], name=f"intervention_{d}_{t}")
    m.optimize()

    plan = []
    for d in Dc:
        cumul = 0
        for t in Tr:
            cumul += round(n[d, t].X)
            plan.append({"data_center": d, "trimestre": t, "besoin_gbps": round(besoin[d, t], 2),
                         "serveurs_achetes": round(n[d, t].X), "capacite_gbps": round(cap[d] + s[d] * cumul, 2),
                         "cloud_gbps": round(k[d, t].X, 2)})
    return {"plan": plan, "serveurs_total": sum(p["serveurs_achetes"] for p in plan),
            "cloud_total": round(sum(p["cloud_gbps"] for p in plan), 2),
            "cout": round(m.ObjVal, 1), "infos": infos(m, "PLM")}
