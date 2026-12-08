"""
DÉMO DU MODULE 1 — Choix des antennes (PLNE, problème de couverture)

À lancer depuis le dossier du projet :
    python demo1.py

La démo montre, étape par étape :
  1. les données utilisées (quartiers, antennes candidates) ;
  2. la matrice de couverture  a_ij = 1 si l'antenne j atteint le quartier i ;
  3. la résolution du modèle par Gurobi et la solution optimale ;
  4. la vérification que chaque quartier est bien couvert ;
  5. un scénario de panne (antenne Lac) et une analyse « que se passe-t-il si
     chaque antenne tombe en panne ? » ;
  6. (optionnel) une carte HTML des antennes retenues, si folium est installé.
"""
import donnees as dn
from modules.m1_couverture import module1_couverture


def ligne(titre):
    print("\n" + "=" * 72 + f"\n{titre}\n" + "=" * 72)


D = dn.charger_defaut()
zones, sites = D["zones"], D["sites"]
nom_site = dict(zip(sites.id, sites.nom.str.replace("Antenne ", "")))

# 1. Données ---------------------------------------------------------------
ligne("1. DONNÉES")
print(f"{len(zones)} quartiers, trafic total = {zones.trafic_mbps.sum() / 1000:.2f} Gbps")
print(f"{len(sites)} antennes candidates :\n")
print(sites[["id", "nom", "cout_kTND", "rayon_km"]].to_string(index=False))

# 2. Résolution ------------------------------------------------------------
r = module1_couverture(D)
C = r["couverture"]                       # C[i] = antennes qui couvrent le quartier i

ligne("2. MATRICE DE COUVERTURE (1 = l'antenne atteint le quartier)")
J = list(sites.id)
print(f"{'quartier':15s}" + "".join(f"{j:>4s}" for j in J) + "   |C_i|")
for z in zones.itertuples():
    print(f"{z.nom:15s}" + "".join(f"{'1' if j in C[z.id] else '.':>4s}" for j in J) + f"   {len(C[z.id])}")
print("\nUn quartier avec |C_i| = 1 impose son antenne : elle sera forcément installée.")

ligne("3. SOLUTION OPTIMALE (Gurobi)")
print(f"Antennes installées : {len(r['installees'])} sur {len(sites)}")
for j in r["installees"]:
    print(f"   {j:4s} {nom_site[j]:12s} {sites.set_index('id').cout_kTND[j]:>5.0f} kTND")
print(f"Coût total          : {r['cout']} kTND")
print(f"Non retenues        : {', '.join(nom_site[j] for j in J if j not in r['installees'])}")
print(f"Taille du modèle    : {r['infos']}")

# 4. Vérification ----------------------------------------------------------
ligne("4. VÉRIFICATION : chaque quartier est-il couvert ?")
for z in zones.itertuples():
    couvrantes = [nom_site[j] for j in C[z.id] if j in r["installees"]]
    print(f"   {z.nom:15s} -> {', '.join(couvrantes) if couvrantes else 'NON COUVERT'}")

# 5. Scénarios de panne ----------------------------------------------------
ligne("5. SCÉNARIO : panne de l'antenne Lac (A4)")
p = module1_couverture(D, antennes_en_panne=["A4"])
print(f"Coût : {p['cout']} kTND, quartiers non couverts : "
      f"{[zones.set_index('id').nom[i] for i in p['non_couvertes']]} "
      f"({p['trafic_non_couvert_gbps']:.2f} Gbps perdus)")

print("\nAnalyse de robustesse : panne de chaque antenne, une à la fois")
print(f"{'antenne en panne':18s}{'coût (kTND)':>12s}  quartiers non couverts")
for j in J:
    q = module1_couverture(D, antennes_en_panne=[j])
    perdus = ", ".join(zones.set_index("id").nom[i] for i in q["non_couvertes"]) or "-"
    print(f"{nom_site[j]:18s}{q['cout']:>12.0f}  {perdus}")

# 6. Carte (optionnelle) ---------------------------------------------------
try:
    import folium
    carte = folium.Map(location=[36.82, 10.21], zoom_start=11,tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",attr="Esri")    
    for s in sites.itertuples():
        ok = s.id in r["installees"]
        folium.Circle([s.lat, s.lon], radius=s.rayon_km * 1000, color="black" if ok else "gray",
                      fill=ok, fill_opacity=0.08, weight=1 if ok else 0.5, dash_array=None if ok else "4").add_to(carte)
        folium.Marker([s.lat, s.lon], tooltip=f"{s.nom} ({'installée' if ok else 'non retenue'})",
                      icon=folium.Icon(color="black" if ok else "lightgray", icon="signal")).add_to(carte)
    for z in zones.itertuples():
        folium.CircleMarker([z.lat, z.lon], radius=4, color="black", fill=True, tooltip=z.nom).add_to(carte)
    carte.save("carte_m1.html")
    ligne("6. Carte enregistrée : carte_m1.html (à ouvrir dans un navigateur)")
except ImportError:
    pass
