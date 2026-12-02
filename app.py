"""
Dashboard : accidents corporels de la circulation en France, 2021-2025.

Lit uniquement les CSV du dossier resultats/ (produits par 03, 04 et 05) et le fond de
carte departements.geojson. La base DuckDB n'est pas necessaire pour le deploiement.

Lancement :  streamlit run app.py
"""
import json
import os

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ICI = os.path.dirname(os.path.abspath(__file__))
DOSSIER = os.path.join(ICI, "resultats")
GEOJSON = os.path.join(ICI, "departements.geojson")

BLEU = "#1F4E79"
ROUGE = "#C0392B"
GRIS = "#7F8C8D"

JOURS = {1: "Lundi", 2: "Mardi", 3: "Mercredi", 4: "Jeudi",
         5: "Vendredi", 6: "Samedi", 7: "Dimanche"}
LUM = {1: "Plein jour", 2: "Crépuscule ou aube", 3: "Nuit sans éclairage public",
       4: "Nuit, éclairage éteint", 5: "Nuit, éclairage allumé"}
ATM = {1: "Normale", 2: "Pluie légère", 3: "Pluie forte", 4: "Neige ou grêle",
       5: "Brouillard ou fumée", 6: "Vent fort", 7: "Temps éblouissant",
       8: "Temps couvert", 9: "Autre"}
CATR = {1: "Autoroute", 2: "Route nationale", 3: "Route départementale",
        4: "Voie communale"}
AGG = {1: "Hors agglomération", 2: "En agglomération"}
MODES = {"Pieton": "Piéton", "Velo": "Vélo",
         "Velo a assistance electrique": "Vélo à assistance électrique",
         "Deux-roues motorise": "Deux-roues motorisé",
         "Voiture ou utilitaire": "Voiture ou utilitaire",
         "EDP (trottinette, etc.)": "Trottinette et autres EDP", "Autre": "Autre"}

GROUPES = {"atm_l": "Météo", "lum_l": "Luminosité", "agg_l": "Zone", "catr_l": "Route",
           "vma_c": "Vitesse max.", "heure_g": "Heure", "nb_veh_g": "Véhicules",
           "annee": "Année"}
AUTRES = {"weekend": "Week-end", "idf": "Île-de-France", "pieton": "Piéton impliqué",
          "deux_roues": "Deux-roues motorisé impliqué", "velo": "Vélo impliqué",
          "nb_usagers": "Nombre d'usagers (par personne en plus)"}
MOTS = [("eclairage", "éclairage"), ("crepuscule", "crépuscule"), ("legere", "légère"),
        ("eblouissant", "éblouissant"), ("departementale", "départementale"),
        ("hors agglo", "hors agglomération"), ("eteint", "éteint"), ("allume", "allumé"),
        ("soiree", "soirée"), ("pointe matin", "pointe du matin"),
        ("pointe soir", "pointe du soir"), ("100 plus", "100 et plus"),
        ("30 ou moins", "30 ou moins"), ("4 plus", "4 et plus"),
        ("70 80", "70 à 80"), ("neige grele", "neige ou grêle")]

st.set_page_config(page_title="Sécurité routière en France, 2021-2025", layout="wide")


# ---------------------------------------------------------------
# Utilitaires
# ---------------------------------------------------------------
@st.cache_data
def charger(nom):
    chemin = os.path.join(DOSSIER, nom)
    return pd.read_csv(chemin, dtype={"dep": str})


@st.cache_data
def charger_geo():
    with open(GEOJSON, encoding="utf-8") as f:
        return json.load(f)


def fmt(n, decimales=0):
    return f"{n:,.{decimales}f}".replace(",", " ")


def libelle_variable(v):
    if " = " in v:
        groupe, modalite = v.split(" = ", 1)
        modalite = modalite.replace("_", " ")
        for ancien, nouveau in MOTS:
            modalite = modalite.replace(ancien, nouveau)
        return f"{GROUPES.get(groupe, groupe)} : {modalite}"
    return AUTRES.get(v, v)


# ---------------------------------------------------------------
# Donnees
# ---------------------------------------------------------------
tendance = charger("01_tendance_annuelle.csv")
jour_heure = charger("02_jour_heure.csv")
par_heure = charger("03_gravite_par_heure.csv")
saison = charger("04_saisonnalite.csv")
modes = charger("06_mode_deplacement.csv")
lum = charger("07_luminosite.csv")
meteo = charger("08_meteo.csv")
route = charger("09_type_route_agglo.csv")
idf_acc = charger("11_idf_vs_reste.csv")
deps = charger("13_taux_departements.csv")
idf_taux = charger("14_taux_idf_vs_reste.csv")
regression = charger("15_regression_odds_ratios.csv")

annees = sorted(tendance["annee"].unique())
total_acc = int(tendance["accidents"].sum())
total_tues = int(tendance["tues"].sum())

# ---------------------------------------------------------------
# En-tete et barre laterale
# ---------------------------------------------------------------

# ---------------------------------------------------------------
# En-tete fige : titre, legende et navigation restent visibles au defilement
# ---------------------------------------------------------------
PAGES = ["Vue d'ensemble", "Quand", "Où", "Qui et dans quelles conditions",
         "Ce que dit le modèle", "Méthode et limites"]

st.markdown(
    """
    <style>
    header[data-testid="stHeader"] { display: none; }
    [data-testid="stMainBlockContainer"] { padding-top: 0.5rem; }
    /* Le bloc a cle est enveloppe dans un conteneur de meme hauteur que lui :
       c'est ce conteneur parent, enfant direct de la zone principale, qui doit
       etre "collant". */
    [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :has(.st-key-entete),
    [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > .st-key-entete {
        position: sticky;
        top: 0;
        z-index: 1000;
        background: #FFFFFF;
        padding: 0.7rem 0 0.5rem 0;
        border-bottom: 1px solid #E0E0E0;
    }
    .st-key-entete h1 { font-size: 1.7rem; padding: 0; margin: 0; }
    @media (max-width: 768px) {
        [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > :has(.st-key-entete),
        [data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] > .st-key-entete {
            position: static;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def garder_page():
    """Empeche de deselectionner la page active."""
    if st.session_state.get("page") is None:
        st.session_state["page"] = st.session_state.get("page_precedente", PAGES[0])
    else:
        st.session_state["page_precedente"] = st.session_state["page"]


st.session_state.setdefault("page", PAGES[0])

with st.container(key="entete"):
    st.title("Accidents de la route en France, 2021-2025")
    st.caption(
        "Fichier des accidents corporels de la circulation routière (ONISR, data.gouv.fr). "
        "Population : INSEE, recensement 2023. Un tué est une personne décédée dans les "
        "30 jours."
    )
    st.segmented_control("Navigation", PAGES, key="page", on_change=garder_page,
                        label_visibility="collapsed")

page = st.session_state.get("page") or PAGES[0]

with st.sidebar:
    st.header("À propos")
    st.write(
        "Projet d'analyse de données : chargement et nettoyage en SQL (DuckDB), "
        "taux par habitant, régression logistique, dashboard Streamlit."
    )
    st.write(f"Période : {annees[0]} à {annees[-1]}")
    st.write(f"Accidents : {fmt(total_acc)}")
    st.write(f"Personnes tuées : {fmt(total_tues)}")
    st.info(
        "Les données décrivent les accidents, pas les personnes qui circulent. "
        "On compare des gravités, pas des risques."
    )


# ---------------------------------------------------------------
# 1. Vue d'ensemble
# ---------------------------------------------------------------
if page == PAGES[0]:
    c1, c2, c3 = st.columns(3)
    c1.metric("Accidents corporels", fmt(total_acc))
    c2.metric("Personnes tuées", fmt(total_tues))
    c3.metric("Tués pour 100 accidents", fmt(100 * total_tues / total_acc, 2))

    fig = go.Figure()
    fig.add_bar(x=tendance["annee"], y=tendance["tues"], name="Tués", marker_color=BLEU)
    fig.add_scatter(x=tendance["annee"], y=tendance["tues_pour_100_accidents"],
                    name="Tués pour 100 accidents", yaxis="y2", mode="lines+markers",
                    line=dict(color=ROUGE, width=3))
    fig.update_layout(
        title="Personnes tuées par an et gravité des accidents",
        yaxis=dict(title="Personnes tuées"),
        yaxis2=dict(title="Tués pour 100 accidents", overlaying="y", side="right"),
        xaxis=dict(type="category"), legend=dict(orientation="h", y=-0.2),
        height=380, margin=dict(t=60),
    )
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "2021 reste marquée par des restrictions de déplacement liées au Covid : "
        "ce point de départ peut tirer la tendance vers le bas."
    )

    st.subheader("Ce qu'il faut retenir")
    hors = route[route["agg"] == 1]
    dept_hors = route[(route["catr"] == 3) & (route["agg"] == 1)]
    part_acc_hors = 100 * hors["accidents"].sum() / route["accidents"].sum()
    part_tues_hors = 100 * hors["tues"].sum() / route["tues"].sum()
    part_acc_dep = 100 * dept_hors["accidents"].sum() / route["accidents"].sum()
    part_tues_dep = 100 * dept_hors["tues"].sum() / route["tues"].sum()
    idf = idf_acc[idf_acc["zone"] == "Ile-de-France"].iloc[0]
    part_acc_idf = 100 * idf["accidents"] / idf_acc["accidents"].sum()
    part_tues_idf = 100 * idf["tues"] / idf_acc["tues"].sum()
    nuit = par_heure[par_heure["heure"] <= 5]
    jour = par_heure[(par_heure["heure"] >= 8) & (par_heure["heure"] <= 19)]
    taux_nuit = 100 * nuit["tues"].sum() / nuit["accidents"].sum()
    taux_jour = 100 * jour["tues"].sum() / jour["accidents"].sum()

    st.markdown(
        f"- **Hors agglomération**, {part_acc_hors:.0f} % des accidents mais "
        f"{part_tues_hors:.0f} % des personnes tuées.\n"
        f"- **Routes départementales hors agglomération** : {part_acc_dep:.0f} % des "
        f"accidents, {part_tues_dep:.0f} % des tués.\n"
        f"- **Île-de-France** : {part_acc_idf:.0f} % des accidents, "
        f"{part_tues_idf:.0f} % des tués.\n"
        f"- **La nuit** (0 h à 5 h), {taux_nuit:.1f} tués pour 100 accidents, "
        f"contre {taux_jour:.1f} entre 8 h et 19 h."
    )

# ---------------------------------------------------------------
# 2. Quand
# ---------------------------------------------------------------
if page == PAGES[1]:
    pivot = jour_heure.pivot_table(index="jour_semaine", columns="heure",
                                   values="accidents", aggfunc="sum").sort_index()
    pivot.index = [JOURS[i] for i in pivot.index]
    fig = px.imshow(pivot, aspect="auto", color_continuous_scale="YlOrRd",
                    labels=dict(x="Heure", y="", color="Accidents"))
    fig.update_layout(title="Accidents par jour de la semaine et par heure (5 ans)",
                      height=380, margin=dict(t=60))
    st.plotly_chart(fig, width="stretch")
    st.caption("Les accidents se concentrent aux heures de déplacement domicile-travail.")

    g1, g2 = st.columns(2)
    with g1:
        fig = go.Figure()
        fig.add_bar(x=par_heure["heure"], y=par_heure["accidents"], marker_color=BLEU)
        fig.update_layout(title="Nombre d'accidents par heure", xaxis_title="Heure",
                          yaxis_title="Accidents", height=360, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    with g2:
        fig = go.Figure()
        fig.add_scatter(x=par_heure["heure"], y=par_heure["tues_pour_100_accidents"],
                        mode="lines+markers", line=dict(color=ROUGE, width=3))
        fig.update_layout(title="Tués pour 100 accidents, par heure",
                          xaxis_title="Heure", yaxis_title="Tués pour 100 accidents",
                          height=360, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    st.caption(
        "Le trafic est faible la nuit : il y a peu d'accidents, mais ils sont "
        "proportionnellement plus souvent mortels."
    )

    saison["annee"] = saison["annee"].astype(str)
    fig = px.line(saison, x="mois", y="accidents", color="annee", markers=True,
                  labels=dict(mois="Mois", accidents="Accidents", annee="Année"))
    fig.update_layout(title="Saisonnalité : accidents par mois", height=360,
                      margin=dict(t=60), xaxis=dict(dtick=1))
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------
# 3. Ou
# ---------------------------------------------------------------
if page == PAGES[2]:
    st.write(
        "Les taux rapportent les accidents survenus dans un département à sa population. "
        "Ils ne mesurent pas le risque couru par ses habitants : un territoire très "
        "fréquenté par des non-résidents voit son taux gonflé."
    )
    choix = {
        "Tués pour 100 000 habitants et par an": "tues_100k_hab_an",
        "Accidents pour 100 000 habitants et par an": "accidents_100k_hab_an",
        "Tués pour 100 accidents": "tues_100_accidents",
    }
    nom_metrique = st.selectbox("Indicateur", list(choix.keys()))
    metrique = choix[nom_metrique]
    pop_min = st.slider("Population minimale des départements affichés (habitants)",
                        0, 500000, 0, step=50000)
    donnees = deps[deps["population"] >= pop_min]

    geo = charger_geo()
    codes_carte = {f["properties"]["code"] for f in geo["features"]}
    carte = donnees[donnees["dep"].isin(codes_carte)]
    fig = px.choropleth(
        carte, geojson=geo, locations="dep", featureidkey="properties.code",
        color=metrique, color_continuous_scale="Reds", hover_name="nom_dep",
        hover_data={"dep": False, "population": ":,", "accidents": ":,", "tues": ":,"},
        labels={metrique: nom_metrique},
    )
    fig.update_geos(fitbounds="locations", visible=False)
    fig.update_layout(height=560, margin=dict(t=20, b=0, l=0, r=0))
    st.plotly_chart(fig, width="stretch")
    st.caption("Carte de la France métropolitaine. Les départements d'outre-mer figurent dans les tableaux.")

    t1, t2 = st.columns(2)
    classement = donnees.sort_values(metrique, ascending=False)
    colonnes = ["nom_dep", "population", "accidents", "tues", metrique]
    noms = {"nom_dep": "Département", "population": "Population",
            "accidents": "Accidents", "tues": "Tués", metrique: nom_metrique}
    with t1:
        st.markdown("**Valeurs les plus élevées**")
        st.dataframe(classement.head(10)[colonnes].rename(columns=noms),
                     hide_index=True, width="stretch")
    with t2:
        st.markdown("**Valeurs les plus basses**")
        st.dataframe(classement.tail(10)[colonnes].rename(columns=noms),
                     hide_index=True, width="stretch")
    st.caption(
        "Pour les petits départements, quelques accidents suffisent à faire varier "
        "fortement le taux : utilisez le filtre de population pour comparer."
    )

    st.subheader("Île-de-France contre le reste du territoire couvert")
    zones = idf_taux.copy()
    fig = go.Figure()
    fig.add_bar(x=zones["zone"], y=zones["accidents_100k_hab_an"],
                name="Accidents pour 100 000 habitants", marker_color=BLEU)
    fig.add_bar(x=zones["zone"], y=zones["tues_100k_hab_an"],
                name="Tués pour 100 000 habitants", marker_color=ROUGE)
    fig.update_layout(barmode="group", height=360, margin=dict(t=30),
                      legend=dict(orientation="h", y=-0.2), yaxis_title="Par an")
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "L'Île-de-France compte plus d'accidents par habitant, mais moins de morts : "
        "beaucoup d'accidents urbains à faible vitesse, peu d'accidents routiers graves."
    )

# ---------------------------------------------------------------
# 4. Qui et dans quelles conditions
# ---------------------------------------------------------------
if page == PAGES[3]:
    m = modes.copy()
    m["mode"] = m["mode"].map(MODES).fillna(m["mode"])
    m = m.sort_values("tues_pour_100_usagers", ascending=True)
    fig = go.Figure(go.Bar(
        x=m["tues_pour_100_usagers"], y=m["mode"], orientation="h",
        marker_color=BLEU,
        text=[f"{fmt(u)} usagers" for u in m["usagers"]], textposition="inside"))
    fig.update_layout(title="Tués pour 100 usagers impliqués, selon le mode de déplacement",
                      xaxis_title="Tués pour 100 usagers", height=380, margin=dict(t=60))
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Cette mesure compare des usagers impliqués dans un accident. Elle ne dit pas "
        "quel mode est le plus dangereux par kilomètre parcouru."
    )

    c1, c2 = st.columns(2)
    with c1:
        d = lum[lum["lum"].isin(LUM)].copy()
        d["Luminosité"] = d["lum"].map(LUM)
        fig = px.bar(d, x="Luminosité", y="tues_pour_100_accidents",
                     labels=dict(tues_pour_100_accidents="Tués pour 100 accidents"),
                     color_discrete_sequence=[BLEU])
        fig.update_layout(title="Selon la luminosité", height=380, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    with c2:
        d = meteo[meteo["atm"].isin(ATM)].copy()
        d["Météo"] = d["atm"].map(ATM)
        fig = px.bar(d, x="Météo", y="tues_pour_100_accidents",
                     labels=dict(tues_pour_100_accidents="Tués pour 100 accidents"),
                     color_discrete_sequence=[BLEU])
        fig.update_layout(title="Selon la météo", height=380, margin=dict(t=60))
        st.plotly_chart(fig, width="stretch")
    st.caption("Les modalités « non renseigné » (code -1) sont exclues.")

    d = route[route["catr"].isin(CATR)].copy()
    d["Route"] = d["catr"].map(CATR)
    d["Zone"] = d["agg"].map(AGG)
    fig = px.bar(d, x="Route", y="tues_pour_100_accidents", color="Zone", barmode="group",
                 labels=dict(tues_pour_100_accidents="Tués pour 100 accidents"),
                 color_discrete_map={"En agglomération": BLEU,
                                     "Hors agglomération": ROUGE})
    fig.update_layout(title="Selon le type de route et la zone", height=380,
                      margin=dict(t=60), legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig, width="stretch")

# ---------------------------------------------------------------
# 5. Modele
# ---------------------------------------------------------------
if page == PAGES[4]:
    st.write(
        "Régression logistique sur l'ensemble des accidents : un accident compte-t-il "
        "au moins un tué ? Un odds ratio de 2 signifie que la cote d'un accident mortel "
        "est doublée par rapport à la modalité de référence, toutes choses égales par "
        "ailleurs. C'est une association entre conditions et gravité d'un accident, pas "
        "une cause et pas un risque de circulation."
    )
    r = regression[~regression["variable"].str.startswith("annee")].copy()
    r["Variable"] = r["variable"].apply(libelle_variable)
    r = r.sort_values("odds_ratio_ajuste")

    fig = go.Figure()
    fig.add_scatter(
        x=r["odds_ratio_ajuste"], y=r["Variable"], mode="markers", name="Ajusté",
        marker=dict(color=ROUGE, size=9),
        error_x=dict(type="data", symmetric=False,
                     array=r["ic95_haut"] - r["odds_ratio_ajuste"],
                     arrayminus=r["odds_ratio_ajuste"] - r["ic95_bas"],
                     color=ROUGE, thickness=1.5))
    bruts = r.dropna(subset=["odds_ratio_brut"])
    fig.add_scatter(x=bruts["odds_ratio_brut"], y=bruts["Variable"], mode="markers",
                    name="Brut (variable seule)",
                    marker=dict(color=GRIS, size=8, symbol="circle-open", line=dict(width=2)))
    fig.add_vline(x=1, line_dash="dash", line_color="black")
    fig.update_layout(
        title="Odds ratios avec intervalle de confiance à 95 %",
        xaxis=dict(type="log", title="Odds ratio (échelle logarithmique)"),
        height=max(500, 24 * len(r)), margin=dict(t=60, l=10),
        legend=dict(orientation="h", y=-0.08))
    st.plotly_chart(fig, width="stretch")
    st.caption(
        "Le point gris est l'effet de la variable seule, le point rouge son effet une fois "
        "tout le reste pris en compte. L'écart entre les deux indique un effet de confusion."
    )

    st.markdown(
        "**Lecture.** La vitesse maximale autorisée, le fait d'être hors agglomération et "
        "l'absence d'éclairage public sont associées à des accidents plus souvent mortels. "
        "La pluie légère l'est à des accidents moins souvent mortels, avant comme après "
        "ajustement. Une grande partie de l'effet brut de la nuit, du brouillard ou du type "
        "de route disparaît une fois le lieu et la vitesse pris en compte."
    )
    st.warning(
        "Le modèle explique une partie limitée de la gravité (pseudo-R² d'environ 0,11). "
        "Il ne contient ni l'alcool, ni la vitesse réelle, ni la ceinture. Les effets liés "
        "aux types d'usagers (piéton, vélo, deux-roues) changent selon la spécification du "
        "modèle : ils ne doivent pas être cités comme des résultats stables."
    )
    tableau = r[["Variable", "odds_ratio_brut", "odds_ratio_ajuste", "ic95_bas",
                 "ic95_haut", "p_value"]].sort_values("Variable")
    tableau.columns = ["Variable", "OR brut", "OR ajusté", "IC 95 % bas", "IC 95 % haut",
                       "p-value"]
    st.dataframe(tableau.round(3), hide_index=True, width="stretch")

# ---------------------------------------------------------------
# 6. Methode et limites
# ---------------------------------------------------------------
if page == PAGES[5]:
    st.subheader("Données")
    st.write(
        "Fichiers annuels des accidents corporels de la circulation routière (ministère "
        "de l'Intérieur, ONISR), 2021 à 2025 : caractéristiques, lieux, usagers, "
        "véhicules. Populations départementales : INSEE, population municipale au "
        "1er janvier 2023."
    )
    st.subheader("Traitements")
    st.markdown(
        "- Chargement des CSV dans DuckDB, tous les champs d'abord lus en texte.\n"
        "- L'identifiant d'accident porte un nom différent en 2022 (`Accident_Id`) : "
        "les deux noms sont fusionnés.\n"
        "- En 2025, l'identifiant du véhicule se trouve dans une colonne dont le nom "
        "contient un saut de ligne : fusion avec la colonne habituelle.\n"
        "- À partir de 2023, le fichier des lieux contient une ligne par voie concernée "
        "(jusqu'à 5 lignes par accident). Une seule ligne est conservée par accident : "
        "la catégorie de route la plus élevée, puis la vitesse maximale la plus élevée.\n"
        "- Contrôles : volumes concordants entre tables, aucun usager ni véhicule "
        "orphelin, aucune date, heure ou coordonnée illisible.\n"
        "- Les valeurs « non renseigné » (code -1) sont exclues des analyses de luminosité, "
        "de météo et du modèle."
    )
    st.subheader("Limites")
    st.markdown(
        "- Les données ne contiennent que les accidents : pas d'exposition (nombre de "
        "personnes qui circulent, kilomètres parcourus). On compare des gravités, pas des "
        "risques.\n"
        "- Population 2023 utilisée pour les cinq années. Pas de taux pour Mayotte ni pour "
        "les collectivités d'outre-mer, absentes du fichier INSEE.\n"
        "- Les départements peu peuplés ont des taux instables.\n"
        "- Le modèle mesure l'association entre conditions et gravité d'un accident. Il ne "
        "démontre aucune causalité et n'explique qu'une partie de la gravité.\n"
        "- La qualification « blessé hospitalisé » n'est pas comparable d'une période à "
        "l'autre selon l'ONISR : l'indicateur retenu est le nombre de tués.\n"
        "- À partir de 2021, les usagers en fuite sont ajoutés aux fichiers, ce qui crée "
        "des valeurs manquantes sur certaines caractéristiques."
    )