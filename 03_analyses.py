"""
Etape 3 : premieres analyses en SQL sur les tables propres.

Chaque requete est affichee et exportee en CSV dans le dossier resultats/
(ces CSV alimenteront le dashboard).

Codes utilises (a verifier dans le PDF de description de l'ONISR) :
  grav : 1 indemne, 2 tue, 3 blesse hospitalise, 4 blesse leger
  catu : 1 conducteur, 2 passager, 3 pieton
  lum  : 1 plein jour, 2 crepuscule/aube, 3 nuit sans eclairage,
         4 nuit eclairage non allume, 5 nuit eclairage allume
  atm  : 1 normale, 2 pluie legere, 3 pluie forte, 4 neige/grele,
         5 brouillard/fumee, 6 vent fort, 7 temps eblouissant, 8 couvert, 9 autre
  agg  : 1 hors agglomeration, 2 en agglomeration
  catr : 1 autoroute, 2 nationale, 3 departementale, 4 voie communale
  catv : 1 velo, 80 velo a assistance electrique, 50/60 EDP (trottinette...),
         2/30/31/32/33/34/41/42/43 deux-roues motorise, 7/10/3 voiture ou utilitaire

Attention : l'indicateur "tue" (grav = 2) est le plus fiable. La qualification
"hospitalise" n'est plus comparable depuis 2018 selon l'ONISR.
"""
import os
import duckdb

BASE = "securite_routiere.duckdb"
SORTIE = "resultats"
IDF = ("75", "77", "78", "91", "92", "93", "94", "95")

os.makedirs(SORTIE, exist_ok=True)
con = duckdb.connect(BASE)


def q(nom, titre, sql):
    df = con.execute(sql).df()
    df.to_csv(os.path.join(SORTIE, f"{nom}.csv"), index=False)
    print(f"\n=== {titre} ===  ({nom}.csv)")
    print(df.head(25).to_string(index=False))
    return df


# Vue de travail : gravite agregee par accident (temporaire, rien n'est ecrit dans la base)
con.execute("""
CREATE OR REPLACE TEMP VIEW accident_gravite AS
SELECT num_acc,
       COUNT(*)                          AS nb_usagers,
       COUNT(*) FILTER (WHERE grav = 2)  AS nb_tues,
       COUNT(*) FILTER (WHERE grav = 3)  AS nb_hospitalises
FROM usagers
GROUP BY num_acc
""")

# ---------------------------------------------------------------
# QUAND ?
# ---------------------------------------------------------------
q("01_tendance_annuelle", "Tendance annuelle", """
SELECT a.annee,
       COUNT(*)                                            AS accidents,
       SUM(g.nb_tues)                                      AS tues,
       ROUND(100.0 * SUM(g.nb_tues) / COUNT(*), 2)         AS tues_pour_100_accidents
FROM accidents a
JOIN accident_gravite g USING (num_acc)
GROUP BY 1 ORDER BY 1
""")

q("02_jour_heure", "Accidents par jour de semaine et heure", """
SELECT isodow(date_acc) AS jour_semaine,   -- 1 = lundi ... 7 = dimanche
       heure,
       COUNT(*)         AS accidents
FROM accidents
WHERE date_acc IS NOT NULL AND heure IS NOT NULL
GROUP BY 1, 2 ORDER BY 1, 2
""")

q("03_gravite_par_heure", "Gravite selon l'heure", """
SELECT a.heure,
       COUNT(*)                                    AS accidents,
       SUM(g.nb_tues)                              AS tues,
       ROUND(100.0 * SUM(g.nb_tues) / COUNT(*), 2) AS tues_pour_100_accidents
FROM accidents a
JOIN accident_gravite g USING (num_acc)
GROUP BY 1 ORDER BY 1
""")

q("04_saisonnalite", "Accidents par mois", """
SELECT annee, mois, COUNT(*) AS accidents
FROM accidents
GROUP BY 1, 2 ORDER BY 1, 2
""")

# ---------------------------------------------------------------
# QUI ?
# ---------------------------------------------------------------
q("05_controle_jointure_vehicules", "Controle : usagers non pietons sans vehicule retrouve", """
SELECT u.annee,
       COUNT(*)                                       AS usagers_non_pietons,
       COUNT(*) FILTER (WHERE v.id_vehicule IS NULL)  AS sans_vehicule
FROM usagers u
LEFT JOIN vehicules v
       ON u.id_vehicule = v.id_vehicule AND u.num_acc = v.num_acc
WHERE u.catu <> 3
GROUP BY 1 ORDER BY 1
""")

q("06_mode_deplacement", "Gravite par mode de deplacement", """
WITH m AS (
    SELECT u.grav,
           CASE
             WHEN u.catu = 3                                          THEN 'Pieton'
             WHEN v.catv = 1                                          THEN 'Velo'
             WHEN v.catv = 80                                         THEN 'Velo a assistance electrique'
             WHEN v.catv IN (50, 60)                                  THEN 'EDP (trottinette, etc.)'
             WHEN v.catv IN (2,30,31,32,33,34,41,42,43)               THEN 'Deux-roues motorise'
             WHEN v.catv IN (7, 10, 3)                                THEN 'Voiture ou utilitaire'
             WHEN v.catv IS NULL                                      THEN 'Inconnu'
             ELSE 'Autre'
           END AS mode
    FROM usagers u
    LEFT JOIN vehicules v
           ON u.id_vehicule = v.id_vehicule AND u.num_acc = v.num_acc
)
SELECT mode,
       COUNT(*)                                     AS usagers,
       COUNT(*) FILTER (WHERE grav = 2)             AS tues,
       ROUND(100.0 * COUNT(*) FILTER (WHERE grav = 2) / COUNT(*), 2) AS tues_pour_100_usagers
FROM m
GROUP BY 1 ORDER BY usagers DESC
""")

# ---------------------------------------------------------------
# QUOI ? (conditions)
# ---------------------------------------------------------------
q("07_luminosite", "Gravite selon la luminosite", """
SELECT a.lum,
       COUNT(*)                                    AS accidents,
       SUM(g.nb_tues)                              AS tues,
       ROUND(100.0 * SUM(g.nb_tues) / COUNT(*), 2) AS tues_pour_100_accidents
FROM accidents a JOIN accident_gravite g USING (num_acc)
GROUP BY 1 ORDER BY 1
""")

q("08_meteo", "Gravite selon la meteo", """
SELECT a.atm,
       COUNT(*)                                    AS accidents,
       SUM(g.nb_tues)                              AS tues,
       ROUND(100.0 * SUM(g.nb_tues) / COUNT(*), 2) AS tues_pour_100_accidents
FROM accidents a JOIN accident_gravite g USING (num_acc)
GROUP BY 1 ORDER BY 1
""")

q("09_type_route_agglo", "Gravite selon le type de route et l'agglomeration", """
SELECT l.catr, a.agg,
       COUNT(*)                                    AS accidents,
       SUM(g.nb_tues)                              AS tues,
       ROUND(100.0 * SUM(g.nb_tues) / COUNT(*), 2) AS tues_pour_100_accidents
FROM accidents a
JOIN lieux_accident l  USING (num_acc)
JOIN accident_gravite g USING (num_acc)
GROUP BY 1, 2 ORDER BY 1, 2
""")

# ---------------------------------------------------------------
# OU ? (volumes bruts : les taux viendront avec le fichier INSEE)
# ---------------------------------------------------------------
q("10_departements", "Departements : volumes", """
SELECT a.dep,
       COUNT(*)                                    AS accidents,
       SUM(g.nb_tues)                              AS tues,
       ROUND(100.0 * SUM(g.nb_tues) / COUNT(*), 2) AS tues_pour_100_accidents
FROM accidents a JOIN accident_gravite g USING (num_acc)
GROUP BY 1 ORDER BY accidents DESC
""")

liste_idf = ", ".join(f"'{d}'" for d in IDF)
q("11_idf_vs_reste", "Ile-de-France contre le reste de la France", f"""
SELECT CASE WHEN a.dep IN ({liste_idf}) THEN 'Ile-de-France'
            ELSE 'Reste de la France' END               AS zone,
       COUNT(*)                                         AS accidents,
       SUM(g.nb_tues)                                   AS tues,
       ROUND(100.0 * SUM(g.nb_tues) / COUNT(*), 2)      AS tues_pour_100_accidents
FROM accidents a JOIN accident_gravite g USING (num_acc)
GROUP BY 1 ORDER BY 1
""")

q("12_codes_communes_paris", "Controle : codes commune utilises pour Paris", """
SELECT com, COUNT(*) AS accidents
FROM accidents
WHERE dep = '75'
GROUP BY 1 ORDER BY 1
""")

con.close()
print(f"\nResultats exportes dans le dossier '{SORTIE}'.")



import pandas as pd
xl = pd.ExcelFile(r"D:\securite_routiere\data\ensemble.xlsx")
print(xl.sheet_names)
for nom in xl.sheet_names:
    print("\n===", nom)
    print(xl.parse(nom, header=None, nrows=8).to_string())