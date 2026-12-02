# Accidents de la route en France, 2021-2025

Analyse de 276 137 accidents corporels de la circulation : où, quand et dans quelles conditions ils sont les plus graves, de la donnée brute au dashboard.

**Dashboard en ligne :** [https://securiteroutiere-3wa9s6qnxm68c5i7hvjwpl.streamlit.app/]

![Aperçu du dashboard](docs/apercu.png)

## Question

Où, quand et dans quelles conditions les accidents de la route sont-ils les plus graves en France, et que faudrait-il regarder en priorité pour les réduire ?

Le projet répond à quatre sous-questions :

| Question | Ce qui est mesuré |
|---|---|
| Quand ? | heures, jours de la semaine, saisons, tendance sur 5 ans |
| Où ? | départements, taux pour 100 000 habitants, Île-de-France contre le reste |
| Qui ? | mode de déplacement (piéton, vélo, deux-roues motorisé, voiture) |
| Dans quelles conditions ? | luminosité, météo, type de route, vitesse, agglomération |

L'indicateur de gravité retenu est le **nombre de tués** (personnes décédées dans les 30 jours), le plus fiable des indicateurs de gravité des fichiers.

## Ce que j'ai trouvé

- **Les accidents sont urbains, les morts sont rurales.** Hors agglomération, on compte 37 % des accidents mais 68 % des personnes tuées. Les routes départementales hors agglomération pèsent 19 % des accidents et 45 % des tués.
- **L'Île-de-France compte 29 % des accidents mais 8 % des tués.** Par habitant, elle a plus d'accidents (127 contre 70 pour 100 000 habitants par an) mais moins de morts (2,2 contre 5,5). Paris : 216 accidents pour 100 000 habitants par an, 1,7 tués. Haute-Marne : 66 accidents, 11,5 tués.
- **La nuit est plus meurtrière.** Entre 0 h et 5 h, 9,5 à 13,7 tués pour 100 accidents, contre 4,3 à 6,2 entre 8 h et 19 h. La nuit sans éclairage public arrive à 14,4 tués pour 100 accidents, contre 5,3 en plein jour.
- **Les usagers les plus vulnérables.** Tués pour 100 usagers impliqués : piétons 5,3, vélos à assistance électrique 4,4, vélos 4,0, deux-roues motorisés 3,9, voitures 2,1.

### Hypothèses testées et écartées

- **« La pluie légère protège, c'est un effet de confusion. »** Faux. Après ajustement sur la zone, la route, la vitesse, l'heure et les usagers impliqués, un accident sous pluie légère reste moins souvent mortel qu'un accident par temps normal (odds ratio 0,85 en brut, 0,82 ajusté, IC à 95 % de 0,78 à 0,87).
- **« Les accidents à un seul véhicule sont très mortels à cause des piétons percutés. »** Faux. Sans piéton, 10,7 % de ces accidents sont mortels, contre 5,5 % avec piéton.
- **« La part du brouillard ou de la nuit est un effet direct. »** En grande partie faux. L'odds ratio du brouillard passe de 2,35 à 1,16 une fois le lieu et la vitesse pris en compte, celui de la nuit sans éclairage de 2,90 à 1,33. Une partie importante de ce qui ressemble à un effet de la météo ou de l'éclairage vient du lieu et de la vitesse.

### Ce que je ne conclus pas

- Les odds ratios portant sur le type d'usager changent avec la spécification du modèle (piéton : 2,10, 1,58 puis 1,42 selon la version). Je ne les cite pas comme des résultats stables. Pour les usagers vulnérables, j'utilise les taux par usager ci-dessus, avec leurs limites.
- L'odds ratio de l'autoroute (0,73) ne montre pas qu'elle est plus sûre : le type de route et la vitesse maximale sont fortement liés, et le modèle répartit leur effet entre les deux.
- Le taux de 2021 à 2025 ne permet pas de conclure à une hausse : 2021 a encore connu des restrictions de déplacement liées au Covid.

## Données

| Source | Contenu | Utilisation |
|---|---|---|
| ONISR, [data.gouv.fr](https://www.data.gouv.fr/fr/datasets/53698f4ca3a729239d2036df/) : bases annuelles des accidents corporels | 4 tables par année (caractéristiques, lieux, usagers, véhicules), 2021 à 2025 | analyse principale |
| INSEE, populations de référence (recensement 2023), feuille « Départements » | population municipale au 1er janvier 2023 | taux par habitant |
| Fond de carte des départements (dépôt `gregoiredavid/france-geojson`, version simplifiée) | contours de la France métropolitaine | carte du dashboard |

Volumes après chargement : 276 137 accidents, 633 262 usagers, 471 936 véhicules, 17 114 personnes tuées.

Les fichiers bruts ne sont pas versionnés. Voir la page data.gouv.fr pour la licence des données.

## Méthode

### Pipeline

```
CSV bruts ONISR -> DuckDB (tables raw_*) -> nettoyage SQL -> analyses SQL -> CSV (resultats/) -> dashboard
                                           population INSEE -> taux par département
                                           régression logistique -> odds ratios
```

| Script | Rôle |
|---|---|
| `01_chargement.py` | charge les 20 CSV dans DuckDB, tous les champs lus en texte |
| `02_nettoyage.py` | harmonise les identifiants, corrige les types, ramène `lieux` à une ligne par accident, lance les contrôles |
| `03_analyses.py` | 12 analyses SQL (tendance, jour et heure, mode de déplacement, conditions, départements) exportées en CSV |
| `04_taux_departements.py` | joint les populations INSEE, calcule les taux pour 100 000 habitants |
| `05_regression.py` | régression logistique : un accident compte-t-il au moins un tué ? |
| `app.py` | dashboard Streamlit, lit uniquement les CSV de `resultats/` |

### Problèmes rencontrés dans les données et décisions

| Constat | Décision |
|---|---|
| L'identifiant d'accident s'appelle `Num_Acc` sauf en 2022 (`Accident_Id`) | fusion des deux colonnes |
| Les fichiers 2021 et 2022 des caractéristiques portent un nom mal orthographié (`carcteristiques`) | le chargement accepte les deux orthographes |
| À partir de 2023, le fichier `lieux` contient une ligne par voie concernée : 70 860 lignes pour 54 822 accidents en 2023, jusqu'à 5 lignes par accident | une seule ligne par accident : catégorie de route la plus élevée, puis vitesse maximale autorisée la plus élevée. Le nombre de lignes d'origine est conservé dans `nb_lignes_lieux`. Sans cette règle, plus de 4 victimes sur 10 de 2023 à 2025 auraient été comptées en double dans les jointures |
| En 2025, l'identifiant du véhicule se trouve dans une colonne dont le nom contient un saut de ligne | fusion avec la colonne habituelle |
| Valeurs `-1` (non renseigné) sur la luminosité et la météo | exclues des analyses et du modèle |
| Codes de modalités | vérifiés contre la description officielle de l'ONISR ; tous les codes des fichiers 2024 et 2025 figurent dans la liste officielle |

### Contrôles de qualité

- Autant d'accidents dans `caracteristiques` que dans `lieux` pour chacune des 5 années.
- Aucun usager ni véhicule orphelin.
- Aucun identifiant de véhicule manquant.
- Aucune date, heure ou coordonnée GPS illisible.
- Total des tués identique dans tous les tableaux (17 114).

### Taux par département

Moyenne annuelle des accidents et des tués sur 5 ans, divisée par la population municipale 2023, pour 100 départements (métropole et 4 DOM).

### Modèle

Régression logistique sur 276 122 accidents (15 écartés pour valeurs non renseignées), dont 16 115 mortels (5,84 %). Variable expliquée : l'accident compte au moins un tué. Variables explicatives : météo, luminosité, agglomération, type de route, vitesse maximale autorisée, tranche horaire, week-end, année, Île-de-France, piéton, vélo ou deux-roues motorisé impliqué, nombre d'usagers, nombre de véhicules (en catégories, la relation n'étant pas linéaire).

Pour la météo et la luminosité, le projet compare l'odds ratio **brut** (variable seule) à l'odds ratio **ajusté** : l'écart révèle les effets de confusion.

| Indicateur | Valeur |
|---|---|
| AUC | 0,765 |
| Pseudo-R² de McFadden | 0,113 |

**Analyse de sensibilité.** Le modèle a été estimé en trois versions (sans comptage d'usagers et de véhicules, avec un comptage linéaire, avec les véhicules en catégories). Météo, éclairage, zone, vitesse et Île-de-France bougent de moins de 5 %. Les effets liés au type d'usager varient fortement, d'où ma prudence sur leur interprétation.

## Limites

- **Pas d'exposition.** Les fichiers ne contiennent que les accidents, pas le nombre de personnes qui circulent ni les kilomètres parcourus. Je compare des gravités, pas des risques : « un accident de nuit est plus souvent mortel » est correct, « rouler de nuit est plus dangereux » ne l'est pas.
- **Le modèle explique peu** (pseudo-R² 0,11). Alcool, vitesse réelle, ceinture et casque ne sont pas dans les variables, ou trop peu renseignés.
- **Association, pas causalité.** Un odds ratio décrit un lien entre une condition et la gravité d'un accident. Il ne démontre pas de cause.
- **Population de 2023** utilisée pour les 5 années. Pas de taux pour Mayotte ni pour les collectivités d'outre-mer, absentes du fichier INSEE.
- **Un taux départemental n'est pas le risque de ses habitants** : il rapporte les accidents survenus dans un département à sa population, et un territoire très fréquenté par des non-résidents voit son taux gonflé. Les petits départements ont des taux instables.
- **Hospitalisés non comparables.** Selon l'ONISR, la qualification de blessé hospitalisé n'est plus comparable depuis 2018, d'où le choix des tués.
- **Usagers en fuite.** Ajoutés aux fichiers à partir de 2021, ils créent des valeurs manquantes sur certaines caractéristiques.
- **Quads.** Les quads (codes 35 et 36) sont rangés dans « Autre ».

## Reproduire le projet

Prérequis : Python 3.10 ou plus récent.

```bash
pip install duckdb pandas openpyxl statsmodels scikit-learn streamlit plotly
```

1. Télécharger les 20 CSV de 2021 à 2025 sur data.gouv.fr (lien ci-dessus) dans un dossier `data/`.
2. Télécharger le fichier d'ensemble des populations INSEE (`ensemble.xlsx`) dans le même dossier.
3. Adapter les chemins en tête de `01_chargement.py` (`DOSSIER`) et de `04_taux_departements.py` (`FICHIER_INSEE`).
4. Depuis le dossier du projet, lancer dans l'ordre :

```bash
python 01_chargement.py
python 02_nettoyage.py
python 03_analyses.py
python 04_taux_departements.py
python 05_regression.py
```

5. Lancer le dashboard :

```bash
streamlit run app.py
```

Le dossier `resultats/` est versionné : le dashboard fonctionne sans la base DuckDB ni les CSV bruts.

## Structure du dépôt

```
.
├── app.py                      dashboard Streamlit
├── departements.geojson        fond de carte
├── requirements.txt            dépendances du dashboard
├── 01_chargement.py
├── 02_nettoyage.py
├── 03_analyses.py
├── 04_taux_departements.py
├── 05_regression.py
├── resultats/                  CSV produits par les scripts 03 à 05
└── .streamlit/config.toml      thème clair
```

Non versionnés : `data/` (CSV bruts) et `securite_routiere.duckdb`.

## Pistes d'amélioration

- Modèle au niveau de l'usager (âge, sexe, équipement de sécurité) pour répondre directement à « qui meurt le plus ? ».
- Vérifier avec les variables d'obstacle heurté (`obs`, `obsm`) l'explication de la gravité des accidents à un seul véhicule.
- Populations par année plutôt qu'un millésime unique, et intervalles de confiance (loi de Poisson) sur les taux départementaux.
- Intégrer des données d'exposition (trafic routier) pour passer de la gravité au risque.

## Outils

Python, DuckDB, pandas, statsmodels, scikit-learn, Streamlit, Plotly.

## Auteur

OULARE Sekou, diplômé en mathématiques et sciences des données.
[LinkedIn : (https://www.linkedin.com/in/s%C3%A9kou-oular%C3%A9-a3297b2ba/)]
