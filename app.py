"""
Application : Planification d'un réseau mobile dans le Grand Tunis — 7 modules interconnectés
Lancement : streamlit run app.py
"""
import io

import folium
import pandas as pd
import plotly.express as px
import streamlit as st

import donnees as dn
from chaine import DEPENDANCES, SCENARIOS_TYPES, indicateurs, lancer_module, lancer_scenario

try:
    from streamlit_folium import st_folium
except ImportError:
    st_folium = None

st.set_page_config(page_title="Réseau mobile Grand Tunis", page_icon="📡", layout="wide")
st.title("📡 Planification d'un réseau mobile — Grand Tunis")
st.caption("7 modules interconnectés : chaque module utilise les résultats des modules précédents.")

MODULES = {
    "m1": ("Module 1 · Antennes", "PLNE", "Membre 1"),
    "m2": ("Module 2 · Rattachement", "PLNE", "Membre 2"),
    "m3": ("Module 3 · Installation", "PLNE", "Membre 3"),
    "m4": ("Module 4 · Transport", "PL", "Membre 4"),
    "m5": ("Module 5 · Serveurs", "PLM", "Membre 5"),
    "m6": ("Module 6 · Énergie", "PL", "Membre 6"),
    "m7": ("Module 7 · Secours", "PLNE", "Membre 7"),
}

ss = st.session_state
if "donnees" not in ss:
    ss.donnees = dn.charger_defaut()
if "res" not in ss:
    ss.res = {}            # résultats du scénario en cours, module par module
if "scenarios" not in ss:
    ss.scenarios = {}      # scénarios terminés (pour la comparaison)


def dependants(code):
    """Modules qui dépendent (directement ou non) du module « code »."""
    out = set()
    for m, deps in DEPENDANCES.items():
        if code in deps:
            out |= {m} | dependants(m)
    return out


def carte_vide():
    return folium.Map(location=[36.82, 10.21], zoom_start=11, tiles="cartodbpositron")


def afficher_carte(carte, cle):
    if st_folium is not None:
        st_folium(carte, key=cle, height=450, use_container_width=True, returned_objects=[])
    else:
        st.components.v1.html(carte._repr_html_(), height=450)


# ===================================================================== barre latérale
st.sidebar.header("1. Données")
source = st.sidebar.radio("Source", ["Jeu par défaut", "Excel", "CSV", "JSON"])
try:
    nouveau = None
    if source == "Excel":
        f = st.sidebar.file_uploader("Classeur (zones, sites, datacenters, energie, params)", type="xlsx")
        if f is not None and st.sidebar.button("Importer"):
            nouveau = dn.charger_excel(f)
    elif source == "CSV":
        fichiers = {t: st.sidebar.file_uploader(f"{t}.csv", type="csv", key=t) for t in dn.TABLES}
        if st.sidebar.button("Importer"):
            nouveau = dn.charger_csv(fichiers)
    elif source == "JSON":
        f = st.sidebar.file_uploader("Fichier JSON", type="json")
        if f is not None and st.sidebar.button("Importer"):
            nouveau = dn.charger_json(f)
    elif st.sidebar.button("Recharger le jeu par défaut"):
        nouveau = dn.charger_defaut()
    if nouveau is not None:
        ss.donnees, ss.res, ss.scenarios = nouveau, {}, {}
        st.sidebar.success("Données chargées.")
except Exception as err:
    st.sidebar.error(f"Fichier invalide : {err}")
D = ss.donnees

st.sidebar.header("2. Scénario")
nom = st.sidebar.text_input("Nom du scénario", f"Scénario {len(ss.scenarios) + 1}")
sc = {
    "facteur_demande": st.sidebar.slider("Variation de la demande", 0.5, 2.0, 1.0, 0.1),
    "facteur_cloud": st.sidebar.slider("Variation du prix du cloud", 0.5, 3.0, 1.0, 0.1),
    "antennes_en_panne": st.sidebar.multiselect("Antennes en panne", list(D["sites"].id)),
    "dc_en_panne": st.sidebar.multiselect("Data centers en panne", list(D["datacenters"].id)),
    "plafond_co2": st.sidebar.number_input("Plafond CO2 (t)", 0.0, 10000.0, float(D["params"]["co2_max_t"]), 100.0),
    "budget_secours": st.sidebar.number_input("Budget secours (kTND)", 0.0, 2000.0,
                                              float(D["params"]["budget_secours_kTND"]), 10.0),
    "equipes": st.sidebar.number_input("Équipes d'installation par semaine", 1, 10,
                                   int(D["params"]["equipes_par_semaine"])),
    "budget_installation": st.sidebar.number_input("Budget d'installation par semaine (kTND)", 0.0, 1000.0,
                                              float(D["params"]["budget_installation_semaine_kTND"]), 10.0),
}
if st.sidebar.button("🚀 Lancer toute la chaîne (M1 → M7)", type="primary"):
    try:
        ss.res = lancer_scenario(D, nom, **sc)
        ss.scenarios[nom] = ss.res
    except Exception as err:
        st.sidebar.error(f"Échec : {err}")
if st.sidebar.button("▶️ Lancer les scénarios types"):
    for n, p in SCENARIOS_TYPES.items():
        ss.scenarios[n] = lancer_scenario(D, n, **p)
    ss.res = ss.scenarios["Référence"]
if ss.scenarios:
    choix = st.sidebar.selectbox("Afficher le scénario", ["(en cours)"] + list(ss.scenarios))
    if choix != "(en cours)":
        ss.res = ss.scenarios[choix]

st.sidebar.header("État des modules")
for code, (titre, typ, membre) in MODULES.items():
    st.sidebar.write(("✅ " if code in ss.res else "⬜ ") + f"{titre} ({typ})")

# ===================================================================== onglets
noms_onglets = ["📋 Données"] + [MODULES[c][0] for c in MODULES] + ["⚖️ Comparaison", "💾 Export"]
onglets = dict(zip(["donnees"] + list(MODULES) + ["comparaison", "export"], st.tabs(noms_onglets)))
R = ss.res
pos = {s.id: (s.lat, s.lon) for s in D["sites"].itertuples()}
pos.update({d.id: (d.lat, d.lon) for d in D["datacenters"].itertuples()})
nom_zone = dict(zip(D["zones"].id, D["zones"].nom))


def entete(code):
    """Titre, responsable, dépendances et bouton « Lancer ce module »."""
    titre, typ, membre = MODULES[code]
    st.subheader(f"{titre} — {typ}")
    deps = DEPENDANCES[code]
    st.caption(f"Responsable : {membre} · Utilise : " + (", ".join(MODULES[d][0] for d in deps) if deps else "les données"))
    if st.button(f"Lancer le {titre.split(' ·')[0].lower()}", key=f"btn_{code}"):
        try:
            R[code] = lancer_module(code, D, R, sc)
            for d in dependants(code):          # les modules suivants doivent être relancés
                R.pop(d, None)
            R.pop("kpi", None)
            if all(c in R for c in MODULES):
                R["kpi"] = indicateurs(D, R, nom)
                ss.scenarios[nom] = dict(R)
        except Exception as err:
            st.error(str(err))
    if code not in R:
        manquants = [d for d in deps if d not in R]
        st.info("Lancez d'abord : " + ", ".join(MODULES[d][0] for d in manquants) if manquants
                else "Cliquez sur le bouton pour lancer ce module.")
        return False
    return True


def taille(code):
    with st.expander("Taille du modèle Gurobi"):
        st.write(R[code]["infos"])


# ---------------------------------------------------------------- Données
with onglets["donnees"]:
    c = st.columns(4)
    c[0].metric("Quartiers", len(D["zones"]))
    c[1].metric("Antennes candidates", len(D["sites"]))
    c[2].metric("Data centers", len(D["datacenters"]))
    c[3].metric("Trafic total (Gbps)", round(D["zones"].trafic_mbps.sum() / 1000, 2))
    carte = carte_vide()
    for z in D["zones"].itertuples():
        folium.CircleMarker([z.lat, z.lon], radius=4 + z.trafic_mbps / 300, color="gray", fill=True,
                            tooltip=f"{z.nom} : {z.trafic_mbps} Mbps").add_to(carte)
    for s in D["sites"].itertuples():
        folium.Marker([s.lat, s.lon], tooltip=f"{s.id} {s.nom}",
                      icon=folium.Icon(color="blue", icon="signal", prefix="fa")).add_to(carte)
    for d in D["datacenters"].itertuples():
        folium.Marker([d.lat, d.lon], tooltip=f"{d.id} {d.nom}",
                      icon=folium.Icon(color="red", icon="server", prefix="fa")).add_to(carte)
    afficher_carte(carte, "carte_donnees")
    for t in dn.TABLES:
        st.write(f"**{t}**")
        st.dataframe(D[t], hide_index=True)
    st.write("**Paramètres**")
    st.json(D["params"], expanded=False)

# ---------------------------------------------------------------- Module 1
with onglets["m1"]:
    if entete("m1"):
        r = R["m1"]
        c = st.columns(3)
        c[0].metric("Antennes installées", len(r["installees"]))
        c[1].metric("Coût (kTND)", r["cout"])
        c[2].metric("Quartiers non couverts", len(r["non_couvertes"]))
        carte = carte_vide()
        for s in D["sites"].itertuples():
            if s.id in r["installees"]:
                folium.Circle([s.lat, s.lon], radius=s.rayon_km * 1000, color="blue", fill=True, fill_opacity=0.05).add_to(carte)
                folium.Marker([s.lat, s.lon], tooltip=f"{s.id} installée",
                              icon=folium.Icon(color="blue", icon="signal", prefix="fa")).add_to(carte)
            else:
                folium.CircleMarker([s.lat, s.lon], radius=4, color="lightgray", fill=True, tooltip=f"{s.id} non retenue").add_to(carte)
        for z in D["zones"].itertuples():
            folium.CircleMarker([z.lat, z.lon], radius=5, color="red" if z.id in r["non_couvertes"] else "green",
                                fill=True, tooltip=z.nom).add_to(carte)
        afficher_carte(carte, "carte_m1")
        st.dataframe(D["sites"].assign(installee=D["sites"].id.isin(r["installees"])), hide_index=True)
        taille("m1")

# ---------------------------------------------------------------- Module 2
with onglets["m2"]:
    if entete("m2"):
        r = R["m2"]
        c = st.columns(3)
        c[0].metric("Distance moyenne pondérée (km)", r["distance_moyenne_km"])
        c[1].metric("Quartiers non servis (capacité)", len(r["non_servies"]))
        c[2].metric("Trafic non servi (Gbps)", round(r["trafic_non_servi_gbps"], 2))
        carte = carte_vide()
        for i, a in r["rattachement"].items():
            z = D["zones"].set_index("id").loc[i]
            folium.PolyLine([[z.lat, z.lon], pos[a]], color="blue", weight=2, tooltip=f"{z.nom} → {a}").add_to(carte)
            folium.CircleMarker([z.lat, z.lon], radius=5, color="green", fill=True, tooltip=z.nom).add_to(carte)
        for a in r["trafic_antenne"]:
            folium.Marker(pos[a], tooltip=f"{a} : {r['trafic_antenne'][a]:.2f} / {r['capacite_antenne'][a]} Gbps",
                          icon=folium.Icon(color="blue", icon="signal", prefix="fa")).add_to(carte)
        afficher_carte(carte, "carte_m2")
        tab = pd.DataFrame([{"antenne": a, "trafic (Gbps)": round(v, 2), "capacité (Gbps)": r["capacite_antenne"][a]}
                            for a, v in r["trafic_antenne"].items()])
        st.plotly_chart(px.bar(tab, x="antenne", y=["trafic (Gbps)", "capacité (Gbps)"], barmode="group",
                               title="Trafic et capacité des antennes"), use_container_width=True)
        st.dataframe(pd.DataFrame([{"quartier": nom_zone[i], "antenne": a} for i, a in r["rattachement"].items()]),
                     hide_index=True)
        taille("m2")

# ---------------------------------------------------------------- Module 3
with onglets["m3"]:
    if entete("m3"):
        r = R["m3"]
        if r.get("infaisable"):
            st.error("Calendrier impossible : le budget hebdomadaire ou le nombre d'équipes "
                     "ne permet pas d'installer toutes les antennes dans les semaines disponibles.")
        else:
            c = st.columns(3)
            c[0].metric("Fin du chantier (semaine)", r["fin_chantier"])
            c[1].metric("Délai moyen pondéré par le trafic (semaines)", r["delai_moyen_pondere"])
            c[2].metric("Antennes installées", len(r["semaine"]))
            prog = pd.DataFrame(r["progression"])
            aff = prog[prog.semaine <= r["fin_chantier"] + 2]
            fig = px.line(aff, x="semaine", y="trafic_en_service_gbps", markers=True,
                          line_shape="hv", title="Trafic en service au fil des semaines")
            fig.update_traces(fill="tozeroy")
            fig.update_xaxes(dtick=1)
            for row in aff.itertuples():
                if row.antennes:
                    fig.add_annotation(x=row.semaine, y=row.trafic_en_service_gbps, text=row.antennes,
                                       showarrow=False, yshift=14, xanchor="left")
            st.plotly_chart(fig, use_container_width=True)
            st.dataframe(prog, hide_index=True)
        taille("m3")

# ---------------------------------------------------------------- Module 4
with onglets["m4"]:
    if entete("m4"):
        r = R["m4"]
        c = st.columns(3)
        c[0].metric("Coût de transport (kTND)", r["cout"])
        c[1].metric("Débordement (Gbps)", round(r["debordement"], 2))
        c[2].metric("Data centers utilisés", sum(v > 0 for v in r["charge"].values()))
        carte = carte_vide()
        for (a, d), f in r["flux"].items():
            folium.PolyLine([pos[a], pos[d]], weight=1 + 2 * f, color="purple", tooltip=f"{a} → {d} : {f:.2f} Gbps").add_to(carte)
        for d in r["charge"]:
            folium.Marker(pos[d], tooltip=f"{d} : {r['charge'][d]:.2f} / {r['capacite'][d]} Gbps",
                          icon=folium.Icon(color="red", icon="server", prefix="fa")).add_to(carte)
        afficher_carte(carte, "carte_m4")
        tab = pd.DataFrame([{"data center": d, "charge (Gbps)": round(r["charge"][d], 2), "capacité (Gbps)": r["capacite"][d],
                             "valeur marginale (kTND/Gbps)": r["valeur_marginale"][d]} for d in r["charge"]])
        st.plotly_chart(px.bar(tab, x="data center", y=["charge (Gbps)", "capacité (Gbps)"], barmode="group",
                               title="Charge des data centers"), use_container_width=True)
        st.dataframe(tab, hide_index=True)
        st.caption("Valeur marginale = variable duale : économie obtenue avec 1 Gbps de capacité en plus.")
        taille("m4")

# ---------------------------------------------------------------- Module 5
with onglets["m5"]:
    if entete("m5"):
        r = R["m5"]
        c = st.columns(3)
        c[0].metric("Serveurs achetés", r["serveurs_total"])
        c[1].metric("Cloud loué (Gbps cumulés)", r["cloud_total"])
        c[2].metric("Coût (kTND)", r["cout"])
        plan = pd.DataFrame(r["plan"])
        st.plotly_chart(px.bar(plan, x="trimestre", y="serveurs_achetes", color="data_center", barmode="group",
                               title="Serveurs achetés par trimestre"), use_container_width=True)
        st.plotly_chart(px.line(plan, x="trimestre", y=["besoin_gbps", "capacite_gbps"], facet_col="data_center",
                                markers=True, title="Besoin et capacité"), use_container_width=True)
        st.dataframe(plan, hide_index=True)
        taille("m5")

# ---------------------------------------------------------------- Module 6
with onglets["m6"]:
    if entete("m6"):
        r = R["m6"]
        c = st.columns(4)
        c[0].metric("Coût énergie (kTND)", r["cout"])
        c[1].metric("CO2 émis (t)", r["co2_t"])
        c[2].metric("Part du solaire (%)", r["part_solaire_pct"])
        c[3].metric("Crédits carbone (t)", r["credits_carbone_t"])
        det = pd.DataFrame(r["detail"])
        long = det.melt(id_vars=["data_center", "trimestre"], value_vars=[c for c in det.columns if c.endswith("_mwh") and c != "besoin_mwh"],
                        var_name="source", value_name="MWh")
        st.plotly_chart(px.bar(long, x="trimestre", y="MWh", color="source", facet_col="data_center",
                               title="Énergie par source"), use_container_width=True)
        st.dataframe(det, hide_index=True)
        taille("m6")

# ---------------------------------------------------------------- Module 7
with onglets["m7"]:
    if entete("m7"):
        r = R["m7"]
        c = st.columns(3)
        c[0].metric("Trafic protégé (Gbps)", r["trafic_protege_gbps"])
        c[1].metric("Dépense (kTND)", r["depense"])
        c[2].metric("Budget (kTND)", r["budget"])
        tab = pd.DataFrame(r["tableau"])
        st.plotly_chart(px.bar(tab, x="site", y="trafic_gbps", color="equipe", title="Sites équipés de secours"),
                        use_container_width=True)
        st.dataframe(tab, hide_index=True)
        taille("m7")

# ---------------------------------------------------------------- Comparaison
with onglets["comparaison"]:
    if len(ss.scenarios) < 2:
        st.info("Lancez au moins deux scénarios (ou les scénarios types) pour les comparer.")
    else:
        comp = pd.DataFrame([s["kpi"] for s in ss.scenarios.values()])
        st.dataframe(comp.set_index("Scénario").T)
        couts = [c for c in comp.columns if c.startswith(("Coût ", "Pénalités")) and c != "Coût total (kTND)"]
        st.plotly_chart(px.bar(comp, x="Scénario", y=couts, title="Décomposition du coût total"), use_container_width=True)
        st.success("Scénario le moins coûteux : " + comp.loc[comp["Coût total (kTND)"].idxmin(), "Scénario"])

# ---------------------------------------------------------------- Export
with onglets["export"]:
    if "kpi" not in R:
        st.info("Lancez toute la chaîne pour exporter les résultats.")
    else:
        tampon = io.BytesIO()
        with pd.ExcelWriter(tampon, engine="openpyxl") as xw:
            pd.DataFrame([R["kpi"]]).to_excel(xw, sheet_name="Indicateurs", index=False)
            pd.DataFrame({"antenne": R["m1"]["installees"]}).to_excel(xw, sheet_name="M1", index=False)
            pd.DataFrame([{"quartier": i, "antenne": a} for i, a in R["m2"]["rattachement"].items()]).to_excel(xw, sheet_name="M2", index=False)
            pd.DataFrame(R["m3"]["progression"]).to_excel(xw, sheet_name="M3", index=False)
            pd.DataFrame([{"antenne": a, "data_center": d, "flux_gbps": f} for (a, d), f in R["m4"]["flux"].items()]).to_excel(xw, sheet_name="M4", index=False)
            pd.DataFrame(R["m5"]["plan"]).to_excel(xw, sheet_name="M5", index=False)
            pd.DataFrame(R["m6"]["detail"]).to_excel(xw, sheet_name="M6", index=False)
            pd.DataFrame(R["m7"]["tableau"]).to_excel(xw, sheet_name="M7", index=False)
            if ss.scenarios:
                pd.DataFrame([s["kpi"] for s in ss.scenarios.values()]).to_excel(xw, sheet_name="Comparaison", index=False)
        st.download_button("📥 Télécharger les résultats (Excel)", tampon.getvalue(), "resultats.xlsx")
