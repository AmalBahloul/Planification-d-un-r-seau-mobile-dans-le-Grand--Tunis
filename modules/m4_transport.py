"""
MODULE 4 — Acheminement du trafic vers les data centers (PL, problème de transport)
Responsable : Membre 4
Entrées  : trafic de chaque antenne (Module 2), data centers
Sorties -> Modules 5, 7 : charge de chaque data center

    min  Σ_a Σ_d c_ad x_ad + p Σ_a e_a
    s.c. Σ_d x_ad + e_a = T_a        ∀ a     tout le trafic est pris en charge (e_a = débordement)
         Σ_a x_ad ≤ Cap_d            ∀ d     capacité des data centers
         x_ad ≥ 0, e_a ≥ 0
    La variable duale de « capacité » donne l'économie obtenue avec 1 Gbps de capacité en plus.
"""
import gurobipy as gp
from gurobipy import GRB

from donnees import distance_km
from .commun import nouveau_modele, infos


def module4_transport(D, r2, dc_en_panne=()):
    P = D["params"]
    dcs = D["datacenters"][~D["datacenters"].id.isin(dc_en_panne)]
    T = {a: v for a, v in r2["trafic_antenne"].items() if v > 0}
    A, Dc = list(T), list(dcs.id)
    cap = dict(zip(dcs.id, dcs.capacite_gbps))
    pos = {s.id: (s.lat, s.lon) for s in D["sites"].itertuples()}
    pos.update({d.id: (d.lat, d.lon) for d in dcs.itertuples()})
    c = {(a, d): P["cout_transport_kTND_par_gbps_km"] * distance_km(*pos[a], *pos[d]) for a in A for d in Dc}

    m = nouveau_modele("M4_transport")
    x = m.addVars(A, Dc, lb=0, name="x")
    e = m.addVars(A, lb=0, name="e")
    m.setObjective(gp.quicksum(c[a, d] * x[a, d] for a in A for d in Dc)
                   + P["cout_debordement_kTND_par_gbps"] * e.sum(), GRB.MINIMIZE)
    for a in A:
        m.addConstr(x.sum(a, "*") + e[a] == T[a], name=f"trafic_{a}")
    cap_c = {d: m.addConstr(x.sum("*", d) <= cap[d], name=f"capacite_{d}") for d in Dc}
    m.optimize()

    charge = {d: sum(x[a, d].X for a in A) for d in Dc}
    a_absorber = dict(charge)              # le débordement est confié au data center le plus proche
    for a in A:
        if e[a].X > 1e-6:
            a_absorber[min(Dc, key=lambda d: c[a, d])] += e[a].X
    duale = {}
    for d in Dc:
        try:
            duale[d] = round(float(-cap_c[d].Pi), 2)
        except Exception:
            duale[d] = None
    return {"flux": {(a, d): x[a, d].X for a in A for d in Dc if x[a, d].X > 1e-6},
            "charge": charge, "a_absorber": a_absorber, "capacite": cap,
            "debordement": sum(e[a].X for a in A), "valeur_marginale": duale,
            "cout": round(m.ObjVal, 1), "infos": infos(m, "PL")}
