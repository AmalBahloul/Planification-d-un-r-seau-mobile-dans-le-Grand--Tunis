"""
MODULE 6 — Approvisionnement en énergie des data centers (PL, problème de mélange)
Responsable : Membre 6
Entrées  : capacité installée par data center et trimestre (Module 5), sources d'énergie
Sorties  : énergie achetée par source, coût, émissions de CO2

    min  Σ_d Σ_t Σ_s p_s e_dst + pc · c
    s.c. Σ_s e_dst = E_dt                      ∀ d, t   besoin en énergie (E = conso × capacité utilisée)
         e_d,steg,t ≤ STEG_d                   ∀ d, t   puissance souscrite auprès de la STEG
         e_d,solaire,t ≤ SOL_d                 ∀ d, t   production solaire disponible
         Σ_d Σ_t Σ_s co2_s e_dst ≤ CO2max + c           plafond d'émissions (c = crédits carbone achetés)
         e_dst ≥ 0, c ≥ 0
"""
import gurobipy as gp
from gurobipy import GRB

from .commun import nouveau_modele, infos


def module6_energie(D, r5, plafond_co2=None):
    P = D["params"]
    src = D["energie"].set_index("code")
    S = list(src.index)
    dcs = D["datacenters"].set_index("id")
    # énergie consommée = conso par Gbps × capacité réellement utilisée (besoin plafonné à la capacité propre)
    E = {(p["data_center"], p["trimestre"]): P["conso_mwh_par_gbps"] * min(p["besoin_gbps"], p["capacite_gbps"])
         for p in r5["plan"]}
    cles = list(E)
    co2max = P["co2_max_t"] if plafond_co2 is None else plafond_co2

    m = nouveau_modele("M6_energie")
    e = m.addVars(cles, S, lb=0, name="e")
    c = m.addVar(lb=0, name="credits_carbone")
    m.setObjective(gp.quicksum(src.at[s, "prix_kTND_par_mwh"] * e[d, t, s] for (d, t) in cles for s in S)
                   + P["prix_credit_carbone_kTND_par_t"] * c, GRB.MINIMIZE)
    for (d, t) in cles:
        m.addConstr(gp.quicksum(e[d, t, s] for s in S) == E[d, t], name=f"besoin_{d}_{t}")
        m.addConstr(e[d, t, "steg"] <= dcs.at[d, "steg_max_mwh"], name=f"steg_{d}_{t}")
        m.addConstr(e[d, t, "solaire"] <= dcs.at[d, "solaire_max_mwh"], name=f"solaire_{d}_{t}")
    m.addConstr(gp.quicksum(src.at[s, "co2_t_par_mwh"] * e[d, t, s] for (d, t) in cles for s in S) <= co2max + c,
                name="plafond_co2")
    m.optimize()

    detail = [{"data_center": d, "trimestre": t, "besoin_mwh": round(E[d, t], 1),
               **{f"{s}_mwh": round(e[d, t, s].X, 1) for s in S}} for (d, t) in cles]
    co2 = sum(src.at[s, "co2_t_par_mwh"] * e[d, t, s].X for (d, t) in cles for s in S)
    total = sum(E.values())
    return {"detail": detail, "co2_t": round(co2, 1), "credits_carbone_t": round(c.X, 1),
            "part_solaire_pct": round(100 * sum(e[d, t, "solaire"].X for (d, t) in cles) / max(total, 1e-9), 1),
            "energie_totale_mwh": round(total, 1), "cout": round(m.ObjVal, 1), "infos": infos(m, "PL")}
