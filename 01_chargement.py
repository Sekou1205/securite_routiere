"""
Etape 1 : charge les CSV bruts de l'ONISR dans une base DuckDB.

Cree une table raw_* par type de fichier (caracteristiques, lieux, usagers,
vehicules), avec toutes les annees empilees. Tout est lu en texte : les types
sont corriges a l'etape 2 (02_nettoyage.py).
"""
import duckdb
import glob
import os

DOSSIER = r"D:\securite_routiere\data"        # dossier contenant les CSV
BASE = "securite_routiere.duckdb"             # fichier base cree au premier lancement
ANNEES_ATTENDUES = 5                          # 2021 a 2025

# Mots-cles presents dans le nom de chaque type de fichier.
# (les fichiers 2021 et 2022 s'appellent "carcteristiques", avec une faute)
TABLES = {
    "caracteristiques": ["caract", "carcteristiques"],
    "lieux":            ["lieux"],
    "usagers":          ["usagers"],
    "vehicules":        ["vehicules"],
}

con = duckdb.connect(BASE)

for table, mots in TABLES.items():
    fichiers = sorted(
        f for f in glob.glob(os.path.join(DOSSIER, "*.csv"))
        if any(m in os.path.basename(f).lower() for m in mots)
    )
    print(f"{table}: {len(fichiers)} fichier(s)")
    for f in fichiers:
        print("   ", os.path.basename(f))
    if len(fichiers) != ANNEES_ATTENDUES:
        print(f"   ATTENTION : {ANNEES_ATTENDUES} fichiers attendus")

    liste = ", ".join("'" + f.replace("\\", "/") + "'" for f in fichiers)
    con.execute(f"""
        CREATE OR REPLACE TABLE raw_{table} AS
        SELECT * FROM read_csv([{liste}],
                               all_varchar = true,
                               union_by_name = true,
                               filename = true)
    """)
    n = con.execute(f"SELECT COUNT(*) FROM raw_{table}").fetchone()[0]
    print(f"   -> raw_{table} : {n:,} lignes\n")

con.close()



