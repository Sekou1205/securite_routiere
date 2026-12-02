"""
Etape 2 : nettoyage. Les tables raw_* ne sont pas modifiees.

Cree quatre tables propres :
  accidents       une ligne par accident (identifiant 2022 harmonise, types corriges)
  lieux_accident  une ligne par accident (route principale)
  usagers         une ligne par usager
  vehicules       une ligne par vehicule (identifiant 2025 harmonise)

Decisions a documenter dans le README :
  1. L'identifiant d'accident s'appelle Num_Acc sauf en 2022 (Accident_Id).
  2. A partir de 2023, le fichier lieux contient une ligne par voie concernee.
     On garde une seule ligne par accident : categorie de route la plus elevee
     (autoroute > nationale > departementale > communale), puis vitesse maximale
     autorisee la plus elevee. Le nombre de lignes d'origine est conserve dans
     nb_lignes_lieux.
  3. En 2025, l'identifiant vehicule est dans une colonne dont le nom se termine
     par un saut de ligne.
"""
import duckdb

BASE = "securite_routiere.duckdb"

# Nom exact de la colonne parasite du fichier vehicules 2025
COL_VEH_2025 = "id_vehicule\n"

con = duckdb.connect(BASE)

# ---------------------------------------------------------------
# 1. ACCIDENTS
# ---------------------------------------------------------------
con.execute("""
CREATE OR REPLACE TABLE accidents AS
WITH b AS (
    SELECT COALESCE(Num_Acc, Accident_Id) AS num_acc,
           TRY_CAST(regexp_extract(filename, '([0-9]{4})\\.csv', 1) AS INTEGER) AS annee,
           TRY_CAST(jour AS INTEGER) AS jour,
           TRY_CAST(mois AS INTEGER) AS mois,
           TRY_CAST(an   AS INTEGER) AS an,
           hrmn, lum, dep, com, agg, "int" AS inter, atm, col AS collision,
           lat, "long" AS lon, adr
    FROM raw_caracteristiques
)
SELECT num_acc,
       annee,
       TRY_CAST(printf('%04d-%02d-%02d',
                       CASE WHEN an < 100 THEN an + 2000 ELSE an END,
                       mois, jour) AS DATE) AS date_acc,
       jour,
       mois,
       TRY_CAST(substr(lpad(replace(hrmn, ':', ''), 4, '0'), 1, 2) AS INTEGER) AS heure,
       TRY_CAST(lum AS INTEGER)       AS lum,
       dep,
       com,
       TRY_CAST(agg AS INTEGER)       AS agg,
       TRY_CAST(inter AS INTEGER)     AS inter,
       TRY_CAST(atm AS INTEGER)       AS atm,
       TRY_CAST(collision AS INTEGER) AS collision,
       TRY_CAST(replace(lat, ',', '.') AS DOUBLE) AS lat,
       TRY_CAST(replace(lon, ',', '.') AS DOUBLE) AS lon,
       adr
FROM b
""")

# ---------------------------------------------------------------
# 2. LIEUX : une ligne par accident (route principale)
# ---------------------------------------------------------------
con.execute("""
CREATE OR REPLACE TABLE lieux_accident AS
WITH l AS (
    SELECT Num_Acc AS num_acc,
           TRY_CAST(catr  AS INTEGER) AS catr,
           voie,
           TRY_CAST(circ  AS INTEGER) AS circ,
           TRY_CAST(nbv   AS INTEGER) AS nbv,
           TRY_CAST(vosp  AS INTEGER) AS vosp,
           TRY_CAST(prof  AS INTEGER) AS prof,
           TRY_CAST(plan  AS INTEGER) AS plan,
           TRY_CAST(surf  AS INTEGER) AS surf,
           TRY_CAST(infra AS INTEGER) AS infra,
           TRY_CAST(situ  AS INTEGER) AS situ,
           NULLIF(TRY_CAST(vma AS INTEGER), -1) AS vma
    FROM raw_lieux
),
r AS (
    SELECT *,
           COUNT(*) OVER (PARTITION BY num_acc) AS nb_lignes_lieux,
           ROW_NUMBER() OVER (
               PARTITION BY num_acc
               ORDER BY CASE WHEN catr BETWEEN 1 AND 4 THEN catr ELSE 99 END,
                        vma DESC NULLS LAST,
                        voie
           ) AS rang
    FROM l
)
SELECT * EXCLUDE (rang) FROM r WHERE rang = 1
""")

# ---------------------------------------------------------------
# 3. USAGERS
# ---------------------------------------------------------------
con.execute("""
CREATE OR REPLACE TABLE usagers AS
SELECT Num_Acc AS num_acc,
       TRY_CAST(regexp_extract(filename, '([0-9]{4})\\.csv', 1) AS INTEGER) AS annee,
       id_usager,
       id_vehicule,
       num_veh,
       TRY_CAST(place   AS INTEGER) AS place,
       TRY_CAST(catu    AS INTEGER) AS catu,
       TRY_CAST(grav    AS INTEGER) AS grav,
       TRY_CAST(sexe    AS INTEGER) AS sexe,
       TRY_CAST(an_nais AS INTEGER) AS an_nais,
       TRY_CAST(trajet  AS INTEGER) AS trajet
FROM raw_usagers
""")

# ---------------------------------------------------------------
# 4. VEHICULES : fusion des deux colonnes d'identifiant
# ---------------------------------------------------------------
sql_veh = """
CREATE OR REPLACE TABLE vehicules AS
SELECT Num_Acc AS num_acc,
       TRY_CAST(regexp_extract(filename, '([0-9]{4})\\.csv', 1) AS INTEGER) AS annee,
       COALESCE(id_vehicule, "__COL__") AS id_vehicule,
       num_veh,
       TRY_CAST(senc  AS INTEGER) AS senc,
       TRY_CAST(catv  AS INTEGER) AS catv,
       TRY_CAST(obs   AS INTEGER) AS obs,
       TRY_CAST(obsm  AS INTEGER) AS obsm,
       TRY_CAST(choc  AS INTEGER) AS choc,
       TRY_CAST(manv  AS INTEGER) AS manv,
       TRY_CAST(motor AS INTEGER) AS motor
FROM raw_vehicules
""".replace("__COL__", COL_VEH_2025)
con.execute(sql_veh)

# ---------------------------------------------------------------
# 5. CONTROLES
# ---------------------------------------------------------------
def afficher(titre, requete):
    print(f"\n--- {titre} ---")
    print(con.execute(requete).df().to_string(index=False))

afficher("0. Volumes des tables propres", """
    SELECT 'accidents' AS table_, COUNT(*) AS lignes FROM accidents
    UNION ALL SELECT 'lieux_accident', COUNT(*) FROM lieux_accident
    UNION ALL SELECT 'usagers',        COUNT(*) FROM usagers
    UNION ALL SELECT 'vehicules',      COUNT(*) FROM vehicules
""")

afficher("1. Accidents vs lieux (les deux colonnes doivent etre egales)", """
    SELECT a.annee,
           COUNT(*)           AS accidents,
           COUNT(l.num_acc)   AS accidents_avec_lieu
    FROM accidents a LEFT JOIN lieux_accident l USING (num_acc)
    GROUP BY 1 ORDER BY 1
""")

afficher("2. Usagers et vehicules orphelins (doit etre 0)", """
    SELECT (SELECT COUNT(*) FROM usagers u
            WHERE u.num_acc NOT IN (SELECT num_acc FROM accidents)) AS usagers_orphelins,
           (SELECT COUNT(*) FROM vehicules v
            WHERE v.num_acc NOT IN (SELECT num_acc FROM accidents)) AS vehicules_orphelins
""")

afficher("3. Identifiants vehicules manquants par annee (doit etre 0)", """
    SELECT annee, COUNT(*) AS lignes,
           COUNT(*) FILTER (WHERE id_vehicule IS NULL) AS id_manquants
    FROM vehicules GROUP BY 1 ORDER BY 1
""")

afficher("4. Dates, heures et GPS non lus par annee", """
    SELECT annee,
           COUNT(*) FILTER (WHERE date_acc IS NULL) AS dates_nulles,
           COUNT(*) FILTER (WHERE heure IS NULL)    AS heures_nulles,
           COUNT(*) FILTER (WHERE lat IS NULL)      AS gps_nuls
    FROM accidents GROUP BY 1 ORDER BY 1
""")

afficher("5. Valeurs de dep (apercu)", """
    SELECT dep, COUNT(*) AS n FROM accidents
    GROUP BY 1 ORDER BY 1
""")

con.close()
