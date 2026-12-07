"""
Tester un module seul en console (utile pour chaque membre du groupe).

    python tester_module.py m4        # lance M1 → M2 → M4 et affiche le résultat de M4
    python tester_module.py tout      # lance toute la chaîne et affiche les indicateurs
"""
import sys
from pprint import pprint

import donnees as dn
from chaine import DEPENDANCES, lancer_module, lancer_scenario


def ordre(code, vu=None):
    """Liste des modules à lancer avant « code » (dans le bon ordre)."""
    vu = vu if vu is not None else []
    for d in DEPENDANCES[code]:
        ordre(d, vu)
    if code not in vu:
        vu.append(code)
    return vu


if __name__ == "__main__":
    cible = sys.argv[1] if len(sys.argv) > 1 else "tout"
    D = dn.charger_defaut()
    if cible == "tout":
        pprint(lancer_scenario(D)["kpi"], sort_dicts=False)
    else:
        res = {}
        for code in ordre(cible):
            res[code] = lancer_module(code, D, res, {})
            print(f"✔ {code.upper()} résolu : {res[code]['infos']}")
        print(f"\n=== Résultat de {cible.upper()} ===")
        pprint({k: v for k, v in res[cible].items() if k != "couverture"}, sort_dicts=False, width=110)
