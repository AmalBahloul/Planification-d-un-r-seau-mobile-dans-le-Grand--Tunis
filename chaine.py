"""
Enchaînement des 7 modules (chaque module utilise les résultats des précédents).

    M1 Antennes (PLNE) ──► M2 Rattachement (PLNE) ──► M4 Transport (PL) ──► M5 Serveurs (PLM) ──► M6 Énergie (PL)
                                   │                          │
                                   ├──► M3 Installation (PLNE) │
                                   └──────────────► M7 Secours (PLNE) ◄──┘
"""
from modules import (module1_couverture, module2_affectation, module3_installation, module4_transport,
                     module5_serveurs, module6_energie, module7_secours)

# dépendances : module -> modules dont il a besoin
DEPENDANCES = {"m1": [], "m2": ["m1"], "m3": ["m1", "m2"], "m4": ["m2"], "m5": ["m4"], "m6": ["m5"],
               "m7": ["m2", "m4"]}


def lancer_module(code, D, res, sc):
    """Lance un seul module à partir des résultats déjà calculés (res) et du scénario (sc)."""
    manquants = [m for m in DEPENDANCES[code] if m not in res]
    if manquants:
        raise ValueError(f"Lancez d'abord : {', '.join(m.upper() for m in manquants)}")
    if code == "m1":
        return module1_couverture(D, sc.get("antennes_en_panne", []))
    if code == "m2":
        return module2_affectation(D, res["m1"], sc.get("facteur_demande", 1.0))
    if code == "m3":
        return module3_installation(D, res["m1"], res["m2"], sc.get("equipes"), sc.get("budget_installation"))
    if code == "m4":
        return module4_transport(D, res["m2"], sc.get("dc_en_panne", []))
    if code == "m5":
        return module5_serveurs(D, res["m4"], sc.get("facteur_cloud", 1.0))
    if code == "m6":
        return module6_energie(D, res["m5"], sc.get("plafond_co2"))
    if code == "m7":
        return module7_secours(D, res["m2"], res["m4"], sc.get("budget_secours"))


def indicateurs(D, res, nom):
    P = D["params"]
    k = {"Scénario": nom,
         "Antennes installées": len(res["m1"]["installees"]),
         "Quartiers non couverts / non servis": len(res["m1"]["non_couvertes"]) + len(res["m2"]["non_servies"]),
         "Fin du chantier (semaine)": res["m3"]["fin_chantier"],
         "Débordement (Gbps)": round(res["m4"]["debordement"], 2),
         "Serveurs achetés": res["m5"]["serveurs_total"],
         "Cloud loué (Gbps cumulés)": res["m5"]["cloud_total"],
         "CO2 (t)": res["m6"]["co2_t"],
         "Trafic protégé (Gbps)": res["m7"]["trafic_protege_gbps"],
         "Coût antennes (kTND)": res["m1"]["cout"],
         "Coût transport (kTND)": res["m4"]["cout"],
         "Coût serveurs + cloud (kTND)": res["m5"]["cout"],
         "Coût énergie (kTND)": res["m6"]["cout"],
         "Coût secours (kTND)": res["m7"]["depense"],
         "Pénalités (kTND)": round(res["m1"]["trafic_non_couvert_gbps"] * P["penalite_non_couverture_kTND_par_gbps"]
                                   + res["m2"]["trafic_non_servi_gbps"] * P["penalite_non_servi_kTND_par_gbps"], 1)}
    k["Coût total (kTND)"] = round(sum(v for c, v in k.items() if c.startswith(("Coût ", "Pénalités"))), 1)
    return k


def lancer_scenario(D, nom="Référence", **sc):
    res = {}
    for code in ["m1", "m2", "m3", "m4", "m5", "m6", "m7"]:
        res[code] = lancer_module(code, D, res, sc)
    res["kpi"] = indicateurs(D, res, nom)
    return res


SCENARIOS_TYPES = {
    "Référence": {},
    "Demande +30 %": {"facteur_demande": 1.3},
    "Panne antenne Lac": {"antennes_en_panne": ["A4"]},
    "Panne data center Bardo": {"dc_en_panne": ["D3"]},
    "Cloud 2x plus cher": {"facteur_cloud": 2.0},
    "Plafond CO2 strict (800 t)": {"plafond_co2": 800},
    "1 équipe seulement": {"equipes": 1},
    "Budget d'installation serré": {"budget_installation": 300},
}
