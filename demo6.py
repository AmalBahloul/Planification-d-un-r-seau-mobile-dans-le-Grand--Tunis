"""
DÉMO DU MODULE 6 — Approvisionnement énergétique (PL, problème de mélange)

À lancer depuis le dossier du projet :
    python demo6.py

La démo montre, étape par étape :
1. les données utilisées (sources d'énergie, plafonds des data centers, paramètres) ;
2. les besoins énergétiques issus du Module 5 (Serveurs) sur 4 trimestres ;
3. la résolution du modèle par Gurobi et le mix énergétique optimal ;
4. la vérification de toutes les contraintes (équilibre, plafonds STEG/Solaire, CO2) ;
5. une analyse de sensibilité en faisant varier le plafond CO2 (de 1500 t à 400 t)
   ainsi que l'impact d'une hausse de la demande (+30 %).
"""
import donnees as dn
from chaine import lancer_module
from modules.m6_energie import module6_energie


def ligne(titre):
    print("\n" + "=" * 82 + f"\n{titre}\n" + "=" * 82)


D = dn.charger_defaut()
P = D["params"]
energie, dcs = D["energie"], D["datacenters"]
nom_dc = dict(zip(dcs.id, dcs.nom.str.replace("Data center ", "")))
codes_sources = list(energie["code"])

# Exécution silencieuse de la chaîne amont (M1 -> M2 -> M4 -> M5) pour obtenir r5
res = {}
for code in ["m1", "m2", "m4", "m5"]:
    res[code] = lancer_module(code, D, res, {})
r5 = res["m5"]

# 1. Données ---------------------------------------------------------------
ligne("1. DONNÉES ÉNERGÉTIQUES ET PARAMÈTRES")
print(f"Consommation unitaire : {P['conso_mwh_par_gbps']} MWh / Gbps")
print(f"Plafond CO2 annuel    : {P['co2_max_t']} tonnes (crédit carbone = {P['prix_credit_carbone_kTND_par_t']} kTND/t)\n")

print("Sources d'énergie disponibles :")
print(f"{'Code':<10} | {'Prix (kTND/MWh)':>15} | {'CO2 (t/MWh)':>12}")
print("-" * 43)
for e in energie.itertuples():
    print(f"{e.code:<10} | {e.prix_kTND_par_mwh:>15.2f} | {e.co2_t_par_mwh:>12.2f}")

print("\nPlafonds trimestriels par Data Center (MWh / trimestre) :")
print(f"{'DC':<4} | {'Site':<12} | {'STEG max (MWh)':>15} | {'Solaire max (MWh)':>18}")
print("-" * 58)
for dc in dcs.itertuples():
    print(f"{dc.id:<4} | {nom_dc[dc.id]:<12} | {dc.steg_max_mwh:>15.1f} | {dc.solaire_max_mwh:>18.1f}")

# 2. Besoins issus du Module 5 ---------------------------------------------
ligne("2. BESOINS ÉNERGÉTIQUES ISSUS DU MODULE 5 (SERVEURS)")
print(f"{'DC':<4} | {'Site':<12} | {'Trim.':<5} | {'Besoin (Gbps)':>13} | {'Capa. (Gbps)':>12} | {'Énergie E_dt (MWh)':>18}")
print("-" * 78)
for p in r5["plan"]:
    d, t = p["data_center"], p["trimestre"]
    cap_utilisee = min(p["besoin_gbps"], p["capacite_gbps"])
    e_mwh = P["conso_mwh_par_gbps"] * cap_utilisee
    print(f"{d:<4} | {nom_dc[d]:<12} | T{t:<4} | {p['besoin_gbps']:>13.2f} | {p['capacite_gbps']:>12.2f} | {e_mwh:>18.1f}")

# 3. Résolution ------------------------------------------------------------
r6 = module6_energie(D, r5)

ligne("3. SOLUTION OPTIMALE (Gurobi — Mix énergétique)")
entete_sources = " | ".join(f"{s.capitalize():>10}" for s in codes_sources)
header_m6 = f"{'DC':<4} | {'Site':<12} | {'Trim.':<5} | {'Besoin (MWh)':>12} | " + entete_sources
print(header_m6)
print("-" * len(header_m6))
for row in r6["detail"]:
    d = row["data_center"]
    vals = " | ".join(f"{row[f'{s}_mwh']:>10.1f}" for s in codes_sources)
    print(f"{d:<4} | {nom_dc[d]:<12} | T{row['trimestre']:<4} | {row['besoin_mwh']:>12.1f} | " + vals)

print("\nBilan annuel :")
print(f"   Coût total énergie  : {r6['cout']} kTND")
print(f"   Émissions CO2       : {r6['co2_t']} t (plafond : {P['co2_max_t']} t)")
print(f"   Crédits carbone     : {r6['credits_carbone_t']} t")
print(f"   Part du solaire     : {r6['part_solaire_pct']} %")
print(f"   Taille du modèle    : {r6['infos']}")

# 4. Vérification ----------------------------------------------------------
ligne("4. VÉRIFICATION DES CONTRAINTES")
dcs_idx = dcs.set_index("id")
erreurs = 0
for row in r6["detail"]:
    d = row["data_center"]
    somme = round(sum(row[f"{s}_mwh"] for s in codes_sources), 1)
    if abs(somme - row["besoin_mwh"]) > 0.2:
        print(f"   [ERREUR] Équilibre non respecté pour {d} T{row['trimestre']}")
        erreurs += 1
    if row["steg_mwh"] > dcs_idx.at[d, "steg_max_mwh"] + 1e-6:
        print(f"   [ERREUR] Dépassement STEG pour {d} T{row['trimestre']}")
        erreurs += 1
    if row["solaire_mwh"] > dcs_idx.at[d, "solaire_max_mwh"] + 1e-6:
        print(f"   [ERREUR] Dépassement Solaire pour {d} T{row['trimestre']}")
        erreurs += 1

if erreurs == 0:
    print("   OK : Équilibre énergétique et plafonds STEG/Solaire respectés sur les 12 périodes.")
co2_ok = r6["co2_t"] <= P["co2_max_t"] + r6["credits_carbone_t"] + 1e-6
print(f"   OK : Bilan carbone respecté ({r6['co2_t']} t <= {P['co2_max_t']} + {r6['credits_carbone_t']} t)." if co2_ok
      else "   [ERREUR] Bilan carbone dépassé.")

# 5. Analyse de sensibilité ------------------------------------------------
ligne("5. ANALYSE DE SENSIBILITÉ : PLAFOND CO2 & HAUSSE DE DEMANDE")
print("Variation du plafond CO2 (scénario de référence) :")
print(f"{'Plafond CO2 (t)':>15} | {'Coût (kTND)':>12} | {'CO2 émis (t)':>13} | {'Crédits (t)':>12} | {'Solaire (%)':>12}")
print("-" * 76)
for seuil in [1500, 1000, 800, 600, 400]:
    s = module6_energie(D, r5, plafond_co2=seuil)
    print(f"{seuil:>15} | {s['cout']:>12.1f} | {s['co2_t']:>13.1f} | {s['credits_carbone_t']:>12.1f} | {s['part_solaire_pct']:>12.1f}")

print("\nImpact d'une hausse de demande (+30 %) :")
res_30 = {}
for code in ["m1", "m2", "m4", "m5", "m6"]:
    res_30[code] = lancer_module(code, D, res_30, {"facteur_demande": 1.3})
s30 = res_30["m6"]
print(f"   Coût : {s30['cout']} kTND | CO2 : {s30['co2_t']} t | "
      f"Crédits : {s30['credits_carbone_t']} t | Part solaire : {s30['part_solaire_pct']} %")