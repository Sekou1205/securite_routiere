"""
Etape 4 : taux par departement, avec la population INSEE.

- Lit la feuille "Departements" du fichier ensemble.xlsx (INSEE, recensement 2023).
- Charge les populations dans la base (table population_dep).
- Calcule, pour chaque departement, les accidents et les tues pour 100 000 habitants
  et par an (moyenne sur les annees presentes dans la base).
- Exporte resultats/13_taux_departements.csv et resultats/14_taux_idf_vs_reste.csv.

Limites a ecrire dans le README :
  * Population 2023 utilisee comme reference pour les 5 annees.
  * Le fichier INSEE ne couvre pas Mayotte (976) ni les collectivites d'outre-mer
    (975, 977, 978, 986, 987, 988) : pas de taux pour ces territoires.
  * Le taux rapporte les accidents survenus dans un departement a ses habitants.
    Ce n'est pas le risque couru par ses habitants : un departement traverse par
    beaucoup de non-residents (touristes, navetteurs) voit son taux gonfle.
  * Les petits departements ont des taux instables (peu de tues en valeur absolue).
"""
import os
import duckdb
import pandas as pd

BASE = "securite_routiere.duckdb"
FICHIER_INSEE = r"D:\securite_routiere\data\ensemble.xlsx"
SORTIE = "resultats"
IDF = ("75", "77", "78", "91", "92", "93", "94", "95")

os.makedirs(SORTIE, exist_ok=True)

# ---------------------------------------------------------------
# 1. Lecture de la feuille Departements (l'en-tete est a la 8e ligne)
# ---------------------------------------------------------------
pop = pd.read_excel(FICHIER_INSEE, sheet_name="Départements", header=7, dtype=str)
pop.columns = pop.columns.str.strip()
pop = pop[["Code département", "Nom du département",
           "Population municipale", "Population totale"]].copy()
pop.columns = ["dep", "nom_dep", "pop_municipale", "pop_totale"]

pop = pop.dropna(subset=["dep"])
pop["dep"] = pop["dep"].str.strip()
# codes numeriques courts : "1" -> "01" (les codes 2A, 2B et 971 restent tels quels)
pop["dep"] = pop["dep"].apply(lambda s: s.zfill(2) if s.isdigit() and len(s) < 3 else s)
for col in ["pop_municipale", "pop_totale"]:
    pop[col] = pd.to_numeric(pop[col].str.replace(r"\s", "", regex=True), errors="coerce")
pop = pop.dropna(subset=["pop_municipale"])

print(f"Departements lus dans le fichier INSEE : {len(pop)} (100 attendus : 96 metropole + 4 DOM)")
print(f"Population municipale totale : {int(pop['pop_municipale'].sum()):,}".replace(",", " "))

# ---------------------------------------------------------------
# 2. Chargement dans la base
# ---------------------------------------------------------------
con = duckdb.connect(BASE)
con.register("pop_df", pop)
con.execute("CREATE OR REPLACE TABLE population_dep AS SELECT * FROM pop_df")

con.execute("""
CREATE OR REPLACE TEMP VIEW accident_gravite AS
SELECT num_acc,
       COUNT(*)                         AS nb_usagers,
       COUNT(*) FILTER (WHERE grav = 2) AS nb_tues
FROM usagers
GROUP BY num_acc
""")

# ---------------------------------------------------------------
# 3. Controles de jointure
# ---------------------------------------------------------------
print("\n--- Departements des accidents sans population (attendu : 976 et collectivites d'outre-mer) ---")
print(con.execute("""
    SELECT a.dep, COUNT(*) AS accidents
    FROM accidents a
    LEFT JOIN population_dep p ON a.dep = p.dep
    WHERE p.dep IS NULL
    GROUP BY 1 ORDER BY 2 DESC
""").df().to_string(index=False))

print("\n--- Departements INSEE sans aucun accident (attendu : aucun) ---")
print(con.execute("""
    SELECT p.dep, p.nom_dep
    FROM population_dep p
    WHERE p.dep NOT IN (SELECT DISTINCT dep FROM accidents)
""").df().to_string(index=False))

# ---------------------------------------------------------------
# 4. Taux par departement
# ---------------------------------------------------------------
taux = con.execute("""
WITH n AS (SELECT COUNT(DISTINCT annee) AS nb_annees FROM accidents),
t AS (
    SELECT a.dep,
           COUNT(*)         AS accidents,
           SUM(g.nb_tues)   AS tues
    FROM accidents a
    JOIN accident_gravite g USING (num_acc)
    GROUP BY a.dep
)
SELECT t.dep,
       p.nom_dep,
       CAST(p.pop_municipale AS BIGINT)                                   AS population,
       t.accidents,
       CAST(t.tues AS BIGINT)                                             AS tues,
       ROUND(t.accidents * 1.0 / n.nb_annees / p.pop_municipale * 100000, 1) AS accidents_100k_hab_an,
       ROUND(t.tues * 1.0      / n.nb_annees / p.pop_municipale * 100000, 2) AS tues_100k_hab_an,
       ROUND(100.0 * t.tues / t.accidents, 2)                             AS tues_100_accidents
FROM t
JOIN population_dep p ON t.dep = p.dep
CROSS JOIN n
ORDER BY tues_100k_hab_an DESC
""").df()
taux.to_csv(os.path.join(SORTIE, "13_taux_departements.csv"), index=False)

print("\n=== 10 departements avec le plus de tues pour 100 000 habitants par an ===")
print(taux.head(10).to_string(index=False))
print("\n=== 10 departements avec le moins de tues pour 100 000 habitants par an ===")
print(taux.tail(10).to_string(index=False))

# ---------------------------------------------------------------
# 5. Ile-de-France contre le reste (departements couverts)
# ---------------------------------------------------------------
nb_annees = con.execute("SELECT COUNT(DISTINCT annee) FROM accidents").fetchone()[0]
taux["zone"] = taux["dep"].apply(
    lambda d: "Ile-de-France" if d in IDF else "Reste (departements couverts)")
zones = taux.groupby("zone", as_index=False).agg(
    population=("population", "sum"),
    accidents=("accidents", "sum"),
    tues=("tues", "sum"),
)
zones["accidents_100k_hab_an"] = (zones["accidents"] / nb_annees / zones["population"] * 1e5).round(1)
zones["tues_100k_hab_an"] = (zones["tues"] / nb_annees / zones["population"] * 1e5).round(2)
zones["tues_100_accidents"] = (100 * zones["tues"] / zones["accidents"]).round(2)
zones.to_csv(os.path.join(SORTIE, "14_taux_idf_vs_reste.csv"), index=False)

print("\n=== Ile-de-France contre le reste, en taux par habitant ===")
print(zones.to_string(index=False))

con.close()
print(f"\nResultats exportes dans '{SORTIE}'.")