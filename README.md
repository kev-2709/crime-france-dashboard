# Crime in France: where should we look first?

A Streamlit business intelligence dashboard about crime recorded by the police and the gendarmerie in France, by department, from 2016 to 2025.

## 1. Problem and target user

**Problem.** Crime does not change in the same way for every offence or in every territory. Between 2016 and 2025, recorded sexual violence more than doubled, while violent thefts without weapon almost halved. Decision-makers need to know where to look first.

**Target user.** A prefect's office or a regional crime observatory.

**Decisions supported.**
- Where to send analysis or resources first.
- Which types of offences to monitor.
- Which trends need to be checked before any action (for example, a change in procedure).

## 2. Business questions

1. How has each type of crime evolved since 2016? (tab "Trends over time")
2. Which departments have the highest and the lowest rates? (tab "Map & ranking")
3. How does a department compare with its region and with France? (tab "Benchmark & drill-down")
4. Which departments are outliers, and which trends may not be real? (tabs "Benchmark & drill-down", "Data quality" and "Decision Support")

## 3. Dataset

- **Name:** Bases statistiques communale, départementale et régionale de la délinquance enregistrée par la police et la gendarmerie nationales
- **Producer:** SSMSI, French Ministry of the Interior
- **Link:** https://www.data.gouv.fr/datasets/bases-statistiques-communale-departementale-et-regionale-de-la-delinquance-enregistree-par-la-police-et-la-gendarmerie-nationales
- **Resource used:** the department-level file (`data/dataset.csv`)
- **Licence:** Open Licence 2.0 (Etalab)
- **Content:** 18,180 rows = 101 departments x 10 years (2016-2025) x 18 indicators. Each row has the number of cases, the population and a rate per 1,000 inhabitants.
- **Map file:** `data/departements.geojson` (department boundaries). Source: [data.gouv.fr/datasets/contours-administratifs](https://www.data.gouv.fr/datasets/contours-administratifs).

## 4. KPIs

| KPI | Question it answers |
|---|---|
| Recorded cases in France | What is the size of the phenomenon? |
| Change vs previous year | Is it getting better or worse? |
| National rate per 1,000 inhabitants | What is the level, independent of population size? |
| Change vs 2016 | What is the long-term trend? |
| Median department rate | What is a typical department? |
| Highest and lowest department | Where are the extremes? |
| Departments above the national rate | How many areas may need attention? |

The national rate is total cases / total population x 1,000. It is not the mean of the department rates, so large departments weigh more.

## 5. Dashboard structure

Sidebar filters: indicator family, indicator, year, region(s), department (drill-down). The Executive overview is always visible at the top. Then six tabs:

1. Context
2. Trends over time
3. Map & ranking
4. Benchmark & drill-down
5. Data quality
6. Decision Support / Recommendations (3 insights, 2 recommendations, 1 limitation)

Downloads: the department ranking table and the cleaned dataset (CSV).

## 6. Data cleaning and assumptions

- The CSV is read with `;` as separator, a decimal comma and UTF-8 with BOM.
- Department codes are kept as text (`01`, `2A`).
- Columns and indicators are translated into English.
- Missing values and duplicates were checked (none found).
- The rate per 1,000 inhabitants is recomputed from cases and population, because the official rate sometimes uses a different population year.
- The 18 indicators are grouped into 4 families (our own choice, to make the filters simpler).
- The drug use sub-categories (AFD and non-AFD) are hidden in the filters, because "Drug use (total)" is exactly their sum.
- INSEE population stops in 2023 and is reused for 2024-2025, so recent rates are approximate.

A full quality report is shown in the "Data quality" tab.

## 7. Limitations

The data contains recorded offences, not the real level of crime. The numbers depend on reporting behaviour, police activity and changes of procedure (such as the AFD fine from 2020). The dashboard shows differences and trends, not their causes. A high rate does not mean that a department is "more dangerous". Rates in large cities such as Paris are also affected by visitors and commuters, who are not counted in the resident population.

## 8. Project structure

```
app.py                 Streamlit application
requirements.txt       Python packages
README.md              This file
data/
    dataset.csv        Crime data (SSMSI)
    departements.geojson   Department boundaries for the map
src/
    __init__.py
    load_data.py       Loading, cleaning and quality checks
    kpis.py            KPI and comparison calculations
```

## 9. How to run

Python 3.10 or newer is recommended.

```
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. To test the data loading alone, run `python src/load_data.py`.

## 10. Deployment (Streamlit Community Cloud)

1. Put the project in a public GitHub repository.
2. On https://share.streamlit.io, create a new app and choose the repository, the branch and `app.py` as main file.
3. Deploy. The app link is the public URL.

Deployed app: https://crime-france-dashboard.streamlit.app/
