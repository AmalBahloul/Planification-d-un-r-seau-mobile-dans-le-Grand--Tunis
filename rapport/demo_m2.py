"""
DÉMO DU MODULE 2 — Rattachement des quartiers aux antennes (PLNE, affectation avec capacités)

À lancer depuis le dossier du projet (après M1, qui est lancé automatiquement) :
    py demo_m2.py

La démo montre, étape par étape :
  1. les données utilisées : antennes installées par M1 (capacités) et trafic des quartiers ;
  2. les rattachements possibles (couples quartier-antenne) avec leurs distances ;
  3. la résolution du modèle par Gurobi et la solution optimale ;
  4. la vérification des contraintes (un rattachement par quartier, capacités respectées) ;
  5. l'explication du cas où la capacité empêche de prendre l'antenne la plus proche ;
  6. des scénarios : hausse de la demande, panne de l'antenne Lac ;
  7. (optionnel) une carte HTML des rattachements, si folium est installé.
"""
import donnees as dn
from modules.m1_couverture import module1_couverture
from modules.m2_affectation import module2_affectation


def ligne(titre):
    print("\n" + "=" * 72 + f"\n{titre}\n" + "=" * 72)


def barre(valeur, capacite, largeur=30):
    """Petite barre de remplissage en texte : ███████░░░░ 78 %"""
    plein = round(largeur * min(valeur / capacite, 1))
    return "█" * plein + "░" * (largeur - plein) + f" {100 * valeur / capacite:5.1f} %"


D = dn.charger_defaut()
zones, sites = D["zones"], D["sites"].set_index("id")
nom_site = {j: n.replace("Antenne ", "") for j, n in sites.nom.items()}
nom_zone = dict(zip(zones.id, zones.nom))
pos_zone = {z.id: (z.lat, z.lon) for z in zones.itertuples()}


def distance(i, a):
    return dn.distance_km(*pos_zone[i], sites.at[a, "lat"], sites.at[a, "lon"])


# 1. Données ---------------------------------------------------------------
r1 = module1_couverture(D)                 # M2 a besoin du résultat de M1
A = r1["installees"]
C = r1["couverture"]
p = D["params"]["penalite_non_servi_kTND_par_gbps"]

ligne("1. DONNÉES (entrée venant du Module 1)")
print(f"M1 a installé {len(A)} antennes. Leur capacité (Gbps) :")
for a in A:
    print(f"   {a:4s} {nom_site[a]:12s} {sites.at[a, 'capacite_gbps']:>4.1f} Gbps")
print(f"\nTrafic des {len(zones)} quartiers (total {zones.trafic_mbps.sum() / 1000:.2f} Gbps) :")
for z in zones.itertuples():
    print(f"   {z.id}  {z.nom:15s} {z.trafic_mbps / 1000:>5.2f} Gbps")
print(f"\nPénalité si un quartier n'est pas servi : p = {p} kTND par Gbps")

# 2. Rattachements possibles -----------------------------------------------
ligne("2. RATTACHEMENTS POSSIBLES (antennes installées à portée de chaque quartier)")
nb_couples = 0
for z in zones.itertuples():
    possibles = [a for a in C[z.id] if a in A]
    nb_couples += len(possibles)
    detail = ", ".join(f"{nom_site[a]} ({distance(z.id, a):.2f} km)" for a in possibles) or "aucune"
    choix = "  <- a le CHOIX" if len(possibles) > 1 else ""
    print(f"   {z.nom:15s} -> {detail}{choix}")
print(f"\n{nb_couples} couples possibles = {nb_couples} variables x_ia, "
      f"+ {len(zones)} variables u_i (non servi).")

# 3. Résolution ------------------------------------------------------------
r2 = module2_affectation(D, r1)

ligne("3. SOLUTION OPTIMALE (Gurobi)")
print(f"{'quartier':15s} {'antenne':12s} {'distance':>9s} {'trafic':>10s}")
for i, a in r2["rattachement"].items():
    print(f"{nom_zone[i]:15s} {nom_site[a]:12s} {distance(i, a):>6.2f} km {zones.set_index('id').trafic_mbps[i] / 1000:>5.2f} Gbps")
print(f"\nQuartiers non servis        : {[nom_zone[i] for i in r2['non_servies']] or 'aucun'}")
print(f"Distance moyenne pondérée   : {r2['distance_moyenne_km']} km")
print(f"Taille du modèle            : {r2['infos']}")

# 4. Vérification ----------------------------------------------------------
ligne("4. VÉRIFICATION DES CONTRAINTES")
print("a) Chaque quartier a exactement une antenne (ou est non servi) :")
for z in zones.itertuples():
    servi = z.id in r2["rattachement"]
    non_servi = z.id in r2["non_servies"]
    print(f"   {z.nom:15s} x = {int(servi)}  u = {int(non_servi)}  -> somme = {int(servi) + int(non_servi)}")
print("\nb) Capacité des antennes (trafic rattaché / capacité) :")
for a in A:
    t, cap = r2["trafic_antenne"][a], r2["capacite_antenne"][a]
    ok = "OK" if t <= cap + 1e-9 else "DÉPASSÉE"
    print(f"   {nom_site[a]:12s} {t:>5.2f} / {cap:>4.1f} Gbps  {barre(t, cap)}  {ok}")

# 5. Pourquoi pas toujours l'antenne la plus proche ? -----------------------
ligne("5. LA CAPACITÉ CHANGE-T-ELLE UN RATTACHEMENT ?")
print("Si on oubliait la capacité, chaque quartier irait vers l'antenne la plus proche.")
plus_proche = {z.id: min((a for a in C[z.id] if a in A), key=lambda a: distance(z.id, a))
               for z in zones.itertuples() if any(a in A for a in C[z.id])}
charge_sans_cap = {a: sum(zones.set_index("id").trafic_mbps[i] / 1000 for i in plus_proche if plus_proche[i] == a)
                   for a in A}
for a in A:
    cap = r2["capacite_antenne"][a]
    if charge_sans_cap[a] > cap:
        print(f"   -> {nom_site[a]} recevrait {charge_sans_cap[a]:.2f} Gbps > capacité {cap} Gbps : IMPOSSIBLE")
differents = [i for i in r2["rattachement"] if r2["rattachement"][i] != plus_proche[i]]
for i in differents:
    a_proche, a_choisi = plus_proche[i], r2["rattachement"][i]
    print(f"   -> {nom_zone[i]} est plus proche de {nom_site[a_proche]} ({distance(i, a_proche):.2f} km), "
          f"mais Gurobi le rattache à {nom_site[a_choisi]} ({distance(i, a_choisi):.2f} km).")
if not differents:
    print("   Ici, tous les quartiers sont rattachés à leur antenne la plus proche.")

# 6. Scénarios -------------------------------------------------------------
ligne("6. SCÉNARIOS")
print("a) Hausse de la demande (le facteur multiplie le trafic de tous les quartiers) :")
print(f"{'demande':>9s} {'non servis':>11s} {'trafic perdu':>13s} {'pénalité':>10s} {'dist. moy.':>11s}  quartiers sacrifiés")
for f in [1.0, 1.1, 1.2, 1.3, 1.4, 1.5]:
    s = module2_affectation(D, r1, facteur_demande=f)
    perdus = ", ".join(nom_zone[i] for i in s["non_servies"]) or "-"
    print(f"{f'x{f:.1f}':>9s} {len(s['non_servies']):>11d} {s['trafic_non_servi_gbps']:>9.2f} Gbps "
          f"{p * s['trafic_non_servi_gbps']:>7.0f} kTND {s['distance_moyenne_km']:>8.2f} km  {perdus}")

print("\nb) Panne de l'antenne Lac (A4) : M1 est relancé sans A4, puis M2.")
r1_panne = module1_couverture(D, antennes_en_panne=["A4"])
r2_panne = module2_affectation(D, r1_panne)
print(f"   Quartiers non couverts par M1 : {[nom_zone[i] for i in r1_panne['non_couvertes']] or 'aucun'}")
print(f"   Quartiers non servis par M2   : {[nom_zone[i] for i in r2_panne['non_servies']] or 'aucun'}")
print(f"   Distance moyenne pondérée     : {r2_panne['distance_moyenne_km']} km")

# 7. Carte (optionnelle) ---------------------------------------------------
try:
    import folium
    carte = folium.Map(location=[36.82, 10.21], zoom_start=11, tiles="OpenStreetMap")
    for a in A:
        t, cap = r2["trafic_antenne"][a], r2["capacite_antenne"][a]
        folium.Marker([sites.at[a, "lat"], sites.at[a, "lon"]],
                      tooltip=f"{nom_site[a]} : {t:.2f} / {cap} Gbps ({100 * t / cap:.0f} %)",
                      icon=folium.Icon(color="red" if t / cap > 0.85 else "blue", icon="signal")).add_to(carte)
    for z in zones.itertuples():
        a = r2["rattachement"].get(z.id)
        if a:
            folium.PolyLine([pos_zone[z.id], (sites.at[a, "lat"], sites.at[a, "lon"])], color="blue", weight=2,
                            tooltip=f"{z.nom} -> {nom_site[a]}").add_to(carte)
        folium.CircleMarker(pos_zone[z.id], radius=5, color="green" if a else "red", fill=True,
                            tooltip=f"{z.nom} ({z.trafic_mbps / 1000:.2f} Gbps)").add_to(carte)
    carte.save("carte_m2.html")
    ligne("7. Carte enregistrée : carte_m2.html (à ouvrir dans un navigateur)")
    print("   Traits bleus = rattachements. Antennes rouges = chargées à plus de 85 %.")
except ImportError:
    pass
