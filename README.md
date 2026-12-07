# Planification d'un réseau mobile — Grand Tunis (Projet RO, RT3)

Application Python + **Gurobi** + **Streamlit** composée de **7 modules interconnectés**, un par membre du groupe.
Chaque module utilise les résultats des modules précédents.

| Module | Question traitée | Modèle | Utilise | Transmet à |
|---|---|---|---|---|
| M1 Antennes | Quelles antennes installer pour couvrir tous les quartiers ? | **PLNE** (couverture) | données | M2, M3 |
| M2 Rattachement | À quelle antenne rattacher chaque quartier (capacité des antennes) ? | **PLNE** (affectation) | M1 | M3, M4, M7 |
| M3 Installation | Dans quel ordre installer les antennes (équipes, budget par semaine) ? | **PLNE** (ordonnancement) | M1, M2 | — |
| M4 Transport | Vers quel data center envoyer le trafic de chaque antenne ? | **PL** (transport) | M2 | M5, M7 |
| M5 Serveurs | Combien de serveurs acheter par trimestre, ou louer du cloud ? | **PLM** (planification) | M4 | M6 |
| M6 Énergie | Quelle énergie acheter (STEG, solaire, groupe) sous un plafond de CO2 ? | **PL** (mélange) | M5 | — |
| M7 Secours | Quels sites équiper de batteries / groupes de secours avec un budget limité ? | **PLNE** (sac à dos) | M2, M4 | — |

```
M1 Antennes ──► M2 Rattachement ──► M4 Transport ──► M5 Serveurs ──► M6 Énergie
                    │                    │
                    ├──► M3 Installation │
                    └──────────► M7 Secours ◄┘
```

## Installation et lancement

```bash
pip install -r requirements.txt
streamlit run app.py
```

La licence Gurobi installée avec pip suffit (chaque modèle a moins de 70 variables).

## Utilisation de l'application

- **Barre latérale** : source des données (jeu par défaut, Excel, CSV, JSON), paramètres du scénario
  (demande, prix du cloud, pannes d'antennes ou de data centers, plafond de CO2, budget de secours).
- **« Lancer toute la chaîne »** exécute M1 → M7. **« Lancer les scénarios types »** résout 6 scénarios.
- **Un onglet par module** : chaque onglet a son propre bouton « Lancer le module » qui utilise les résultats
  des modules précédents (un module refuse de se lancer si ceux dont il dépend n'ont pas été calculés ;
  relancer un module efface les résultats des modules suivants).
- **Comparaison** des scénarios et **export** Excel des résultats.

## Tester son module seul (pour chaque membre)

```bash
python tester_module.py m4      # lance automatiquement M1 et M2, puis M4, et affiche le résultat
python tester_module.py tout    # toute la chaîne
```

## Organisation des fichiers

```
app.py                interface Streamlit (un onglet par module)
chaine.py             enchaînement des modules, dépendances, indicateurs, scénarios types
donnees.py            lecture des données CSV / Excel / JSON
tester_module.py      test d'un module en console
modules/
  commun.py           fonctions communes (création du modèle Gurobi, taille du modèle)
  m1_couverture.py    
  m2_affectation.py   
  m3_installation.py  
  m4_transport.py     
  m5_serveurs.py      
  m6_energie.py       
  m7_secours.py       
data/                 zones.csv, sites.csv, datacenters.csv, energie.csv, params.json, donnees.xlsx, donnees.json
rapport/              compte rendu (Word et PDF)
```

Chaque fichier de module commence par le modèle mathématique complet (variables, objectif, contraintes).
