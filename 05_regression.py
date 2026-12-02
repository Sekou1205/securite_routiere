"""
Etape 5 : regression logistique.

Question : quelles conditions sont associees a un accident mortel (au moins un tue),
une fois les autres facteurs pris en compte ?

On compare, pour la luminosite et la meteo, l'odds ratio BRUT (variable seule) et
l'odds ratio AJUSTE (avec zone, route, vitesse, heure, usagers impliques...).
Un ecart entre les deux signale un effet de confusion (exemple : la pluie legere
semble "proteger" parce qu'elle coincide avec des trajets plus urbains et plus lents).

A lire correctement :
  * un odds ratio de 2 signifie que la COTE (p / (1-p)) d'un accident mortel est
    doublee par rapport a la modalite de reference, toutes choses egales par ailleurs ;
  * on mesure une association entre conditions et gravite D'UN ACCIDENT, pas le risque
    de rouler dans ces conditions (les donnees ne contiennent pas l'exposition) ;
  * les odds ratios ne disent pas la cause.

Le modele controle aussi le nombre d'usagers (plafonne a 6, effet lineaire) et le nombre de
vehicules (en categories : 1, 2 = reference, 3, 4 et plus). Pour les vehicules, l'effet n'est
pas lineaire : la part d'accidents mortels est la plus haute avec 1 vehicule, la plus basse
avec 2, puis remonte avec 3 et 4. Une variable lineaire donnerait un resultat trompeur.

Prerequis : pip install statsmodels
"""
import os
import re

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from sklearn.metrics import roc_auc_score

BASE = "securite_routiere.duckdb"
SORTIE = "resultats"
IDF = ("75", "77", "78", "91", "92", "93", "94", "95")

os.makedirs(SORTIE, exist_ok=True)

# ---------------------------------------------------------------
# 1. Table d'analyse : une ligne par accident
# ---------------------------------------------------------------
con = duckdb.connect(BASE, read_only=True)
df = con.execute("""
WITH g AS (
    SELECT u.num_acc,
           COUNT(*) FILTER (WHERE u.grav = 2)                  AS nb_tues,
           COUNT(*)                                            AS nb_usagers,
           COUNT(DISTINCT u.id_vehicule)                       AS nb_vehicules,
           BOOL_OR(u.catu = 3)                                 AS pieton,
           BOOL_OR(v.catv IN (2,30,31,32,33,34,41,42,43))      AS deux_roues,
           BOOL_OR(v.catv IN (1, 80))                          AS velo
    FROM usagers u
    LEFT JOIN vehicules v
           ON u.id_vehicule = v.id_vehicule AND u.num_acc = v.num_acc
    GROUP BY u.num_acc
)
SELECT a.num_acc, a.annee, a.lum, a.atm, a.agg, a.heure, a.dep,
       isodow(a.date_acc)                  AS jour_semaine,
       l.catr, l.vma,
       (g.nb_tues > 0)::INTEGER            AS mortel,
       COALESCE(g.pieton, false)::INTEGER     AS pieton,
       COALESCE(g.deux_roues, false)::INTEGER AS deux_roues,
       COALESCE(g.velo, false)::INTEGER       AS velo,
       LEAST(g.nb_usagers, 6)                 AS nb_usagers,
       LEAST(g.nb_vehicules, 4)               AS nb_vehicules
FROM accidents a
JOIN lieux_accident l USING (num_acc)
JOIN g USING (num_acc)
WHERE a.lum BETWEEN 1 AND 5          -- exclut -1 (non renseigne)
  AND a.atm BETWEEN 1 AND 9
  AND a.agg IN (1, 2)
  AND a.heure IS NOT NULL
""").df()
con.close()

n_avant = len(df)
print(f"Accidents retenus : {n_avant:,} | dont mortels : {df['mortel'].sum():,} "
      f"({100 * df['mortel'].mean():.2f} %)".replace(",", " "))

# ---------------------------------------------------------------
# 2. Variables explicatives (libelles lisibles)
# ---------------------------------------------------------------
df["lum_l"] = df["lum"].map({1: "plein_jour", 2: "crepuscule_aube", 3: "nuit_sans_eclairage",
                             4: "nuit_eclairage_eteint", 5: "nuit_eclairage_allume"})
df["atm_l"] = df["atm"].map({1: "normale", 2: "pluie_legere", 3: "pluie_forte", 4: "neige_grele",
                             5: "brouillard", 6: "vent_fort", 7: "eblouissant",
                             8: "couvert", 9: "autre"})
df["agg_l"] = df["agg"].map({1: "hors_agglo", 2: "agglo"})
df["catr_l"] = df["catr"].map({1: "autoroute", 2: "nationale", 3: "departementale",
                               4: "voie_communale"}).fillna("autre")


def groupe_heure(h):
    if h >= 22 or h <= 6:
        return "nuit"
    if h <= 9:
        return "pointe_matin"
    if h <= 15:
        return "jour"
    if h <= 19:
        return "pointe_soir"
    return "soiree"


def groupe_vma(v):
    if pd.isna(v):
        return "inconnue"
    if v <= 30:
        return "30_ou_moins"
    if v <= 50:
        return "50"
    if v <= 80:
        return "70_80"
    if v <= 90:
        return "90"
    return "100_plus"


df["heure_g"] = df["heure"].apply(groupe_heure)
df["vma_c"] = df["vma"].apply(groupe_vma)
df["nb_veh_g"] = df["nb_vehicules"].map({1: "1", 2: "2", 3: "3"}).fillna("4_plus")
df["weekend"] = df["jour_semaine"].isin([6, 7]).astype(int)
df["idf"] = df["dep"].isin(IDF).astype(int)

# ---------------------------------------------------------------
# 3. Modele ajuste
# ---------------------------------------------------------------
formule = (
    "mortel ~ C(atm_l, Treatment('normale'))"
    " + C(lum_l, Treatment('plein_jour'))"
    " + C(agg_l, Treatment('agglo'))"
    " + C(catr_l, Treatment('voie_communale'))"
    " + C(vma_c, Treatment('50'))"
    " + C(heure_g, Treatment('jour'))"
    " + weekend + idf + pieton + deux_roues + velo + nb_usagers + C(nb_veh_g, Treatment('2')) + C(annee)"
)
modele = smf.logit(formule, data=df).fit(disp=False, maxiter=200)


def lisible(terme):
    t = re.sub(r"C\((\w+),\s*Treatment\('[^']*'\)\)\[T\.([^\]]+)\]", r"\1 = \2", terme)
    t = re.sub(r"C\((\w+)\)\[T\.([^\]]+)\]", r"\1 = \2", t)
    return t


ci = modele.conf_int()
ajuste = pd.DataFrame({
    "variable": [lisible(t) for t in modele.params.index],
    "odds_ratio_ajuste": np.exp(modele.params.values),
    "ic95_bas": np.exp(ci[0].values),
    "ic95_haut": np.exp(ci[1].values),
    "p_value": modele.pvalues.values,
})
ajuste = ajuste[ajuste["variable"] != "Intercept"].reset_index(drop=True)

auc = roc_auc_score(df["mortel"], modele.predict(df))
print(f"\nAUC du modele : {auc:.3f}   |   pseudo-R2 (McFadden) : {modele.prsquared:.3f}")

# ---------------------------------------------------------------
# 4. Odds ratios bruts (une variable a la fois), pour comparer
# ---------------------------------------------------------------
bruts = []
for nom, ref in [("atm_l", "normale"), ("lum_l", "plein_jour"), ("agg_l", "agglo"),
                 ("catr_l", "voie_communale"), ("vma_c", "50"), ("heure_g", "jour")]:
    m = smf.logit(f"mortel ~ C({nom}, Treatment('{ref}'))", data=df).fit(disp=False)
    for t, v in m.params.items():
        if t != "Intercept":
            bruts.append({"variable": lisible(t), "odds_ratio_brut": float(np.exp(v))})
bruts = pd.DataFrame(bruts)

res = ajuste.merge(bruts, on="variable", how="left")
res = res[["variable", "odds_ratio_brut", "odds_ratio_ajuste",
           "ic95_bas", "ic95_haut", "p_value"]]
res.to_csv(os.path.join(SORTIE, "15_regression_odds_ratios.csv"), index=False)

pd.set_option("display.float_format", lambda x: f"{x:,.3f}")
print("\n=== Meteo : brut contre ajuste ===")
print(res[res["variable"].str.startswith("atm_l")].to_string(index=False))
print("\n=== Luminosite : brut contre ajuste ===")
print(res[res["variable"].str.startswith("lum_l")].to_string(index=False))
print("\n=== Autres variables (ajuste) ===")
print(res[~res["variable"].str.startswith(("atm_l", "lum_l", "annee"))].to_string(index=False))
print(f"\nResultats exportes dans '{SORTIE}/15_regression_odds_ratios.csv'.")