"""Chargement des données (CSV, Excel ou JSON)."""
import json
import math
import os

import pandas as pd

DOSSIER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
TABLES = ["zones", "sites", "datacenters", "energie"]


def distance_km(lat1, lon1, lat2, lon2):
    """Distance à vol d'oiseau entre deux points GPS (formule de Haversine)."""
    r = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def charger_defaut():
    tables = {t: pd.read_csv(os.path.join(DOSSIER, f"{t}.csv")) for t in TABLES}
    with open(os.path.join(DOSSIER, "params.json"), encoding="utf-8") as f:
        tables["params"] = json.load(f)
    return tables


def charger_excel(fichier):
    xl = pd.read_excel(fichier, sheet_name=None)
    tables = {t: xl[t] for t in TABLES}
    if "params" in xl:
        tables["params"] = {r.parametre: json.loads(str(r.valeur)) for r in xl["params"].itertuples()}
    else:
        tables["params"] = charger_defaut()["params"]
    return tables


def charger_json(fichier):
    data = json.load(fichier)
    tables = {t: pd.DataFrame(data[t]) for t in TABLES}
    tables["params"] = data.get("params", charger_defaut()["params"])
    return tables


def charger_csv(fichiers):
    """fichiers : {"zones": fichier, ...}. Les tables manquantes viennent du jeu par défaut."""
    tables = charger_defaut()
    for t in TABLES:
        if fichiers.get(t) is not None:
            tables[t] = pd.read_csv(fichiers[t])
    return tables


def ecrire_excel(tables, chemin):
    """Écrit le jeu de données dans un classeur Excel (une feuille par table + params)."""
    with pd.ExcelWriter(chemin) as xw:
        for t in TABLES:
            tables[t].to_excel(xw, sheet_name=t, index=False)
        pd.DataFrame([{"parametre": k, "valeur": json.dumps(v, ensure_ascii=False)}
                      for k, v in tables["params"].items()]).to_excel(xw, sheet_name="params", index=False)
