"""
load_data.py
------------
Load, clean and validate the French crime dataset (data.gouv.fr).

Main functions:
    load_raw()          -> read the CSV file as it is
    clean_data(raw)     -> clean it and add useful columns
    quality_report(...) -> small table with data-quality checks
    load_data()         -> cached version used by the Streamlit app
"""

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

# Paths (relative to the project folder, so it works on any computer)
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_PATH = BASE_DIR / "data" / "dataset.csv"


# Translation tables (the raw file is in French, the dashboard is in English)
INDICATOR_EN = {
    "Homicides": "Homicides",
    "Tentatives d'homicide": "Attempted homicides",
    "Violences physiques intrafamiliales": "Domestic physical violence",
    "Violences physiques hors cadre familial": "Non-domestic physical violence",
    "Violences sexuelles": "Sexual violence",
    "Vols avec armes": "Armed robberies",
    "Vols violents sans arme": "Violent thefts without weapon",
    "Vols sans violence contre des personnes": "Thefts without violence",
    "Cambriolages de logement": "Home burglaries",
    "Vols de véhicule": "Vehicle thefts",
    "Vols dans les véhicules": "Thefts from vehicles",
    "Vols d'accessoires sur véhicules": "Vehicle accessory thefts",
    "Destructions et dégradations volontaires": "Vandalism",
    "Usage de stupéfiants": "Drug use (total)",
    "Usage de stupéfiants (AFD)": "Drug use (AFD fine)",
    "Usage de stupéfiants (hors AFD)": "Drug use (non-AFD)",
    "Trafic de stupéfiants": "Drug trafficking",
    "Escroqueries et fraudes aux moyens de paiement": "Fraud and scams",
}

# We group the 18 indicators into 4 simple families
FAMILY = {
    "Homicides": "Violence against people",
    "Attempted homicides": "Violence against people",
    "Domestic physical violence": "Violence against people",
    "Non-domestic physical violence": "Violence against people",
    "Sexual violence": "Violence against people",
    "Armed robberies": "Theft and burglary",
    "Violent thefts without weapon": "Theft and burglary",
    "Thefts without violence": "Theft and burglary",
    "Home burglaries": "Theft and burglary",
    "Vehicle thefts": "Theft and burglary",
    "Thefts from vehicles": "Theft and burglary",
    "Vehicle accessory thefts": "Theft and burglary",
    "Vandalism": "Damage and fraud",
    "Fraud and scams": "Damage and fraud",
    "Drug use (total)": "Drugs",
    "Drug use (AFD fine)": "Drugs",
    "Drug use (non-AFD)": "Drugs",
    "Drug trafficking": "Drugs",
}

# "Drug use (total)" = "AFD" + "non-AFD". We must not count them together.
SUBCATEGORY_INDICATORS = ["Drug use (AFD fine)", "Drug use (non-AFD)"]

UNIT_EN = {
    "Victime": "Victim",
    "Infraction": "Offence",
    "Mis en cause": "Suspect",
    "Véhicule": "Vehicle",
    "Victime entendue": "Victim heard",
}

REGION_NAMES = {
    "01": "Guadeloupe",
    "02": "Martinique",
    "03": "Guyane",
    "04": "La Réunion",
    "06": "Mayotte",
    "11": "Île-de-France",
    "24": "Centre-Val de Loire",
    "27": "Bourgogne-Franche-Comté",
    "28": "Normandie",
    "32": "Hauts-de-France",
    "44": "Grand Est",
    "52": "Pays de la Loire",
    "53": "Bretagne",
    "75": "Nouvelle-Aquitaine",
    "76": "Occitanie",
    "84": "Auvergne-Rhône-Alpes",
    "93": "Provence-Alpes-Côte d'Azur",
    "94": "Corse",
}

DEPARTMENT_NAMES = {
    "01": "Ain", "02": "Aisne", "03": "Allier", "04": "Alpes-de-Haute-Provence",
    "05": "Hautes-Alpes", "06": "Alpes-Maritimes", "07": "Ardèche", "08": "Ardennes",
    "09": "Ariège", "10": "Aube", "11": "Aude", "12": "Aveyron",
    "13": "Bouches-du-Rhône", "14": "Calvados", "15": "Cantal", "16": "Charente",
    "17": "Charente-Maritime", "18": "Cher", "19": "Corrèze", "21": "Côte-d'Or",
    "22": "Côtes-d'Armor", "23": "Creuse", "24": "Dordogne", "25": "Doubs",
    "26": "Drôme", "27": "Eure", "28": "Eure-et-Loir", "29": "Finistère",
    "2A": "Corse-du-Sud", "2B": "Haute-Corse", "30": "Gard", "31": "Haute-Garonne",
    "32": "Gers", "33": "Gironde", "34": "Hérault", "35": "Ille-et-Vilaine",
    "36": "Indre", "37": "Indre-et-Loire", "38": "Isère", "39": "Jura",
    "40": "Landes", "41": "Loir-et-Cher", "42": "Loire", "43": "Haute-Loire",
    "44": "Loire-Atlantique", "45": "Loiret", "46": "Lot", "47": "Lot-et-Garonne",
    "48": "Lozère", "49": "Maine-et-Loire", "50": "Manche", "51": "Marne",
    "52": "Haute-Marne", "53": "Mayenne", "54": "Meurthe-et-Moselle", "55": "Meuse",
    "56": "Morbihan", "57": "Moselle", "58": "Nièvre", "59": "Nord",
    "60": "Oise", "61": "Orne", "62": "Pas-de-Calais", "63": "Puy-de-Dôme",
    "64": "Pyrénées-Atlantiques", "65": "Hautes-Pyrénées", "66": "Pyrénées-Orientales",
    "67": "Bas-Rhin", "68": "Haut-Rhin", "69": "Rhône", "70": "Haute-Saône",
    "71": "Saône-et-Loire", "72": "Sarthe", "73": "Savoie", "74": "Haute-Savoie",
    "75": "Paris", "76": "Seine-Maritime", "77": "Seine-et-Marne", "78": "Yvelines",
    "79": "Deux-Sèvres", "80": "Somme", "81": "Tarn", "82": "Tarn-et-Garonne",
    "83": "Var", "84": "Vaucluse", "85": "Vendée", "86": "Vienne",
    "87": "Haute-Vienne", "88": "Vosges", "89": "Yonne", "90": "Territoire de Belfort",
    "91": "Essonne", "92": "Hauts-de-Seine", "93": "Seine-Saint-Denis",
    "94": "Val-de-Marne", "95": "Val-d'Oise",
    "971": "Guadeloupe", "972": "Martinique", "973": "Guyane",
    "974": "La Réunion", "976": "Mayotte",
}


# Step 1: read the raw file
def load_raw(path=DATA_PATH):
    """Read the CSV file without changing the content."""
    df = pd.read_csv(
        path,
        sep=";",                 # the file uses ';' as separator
        decimal=",",             # decimals are written with a comma
        encoding="utf-8-sig",    # utf-8 with BOM
        dtype={"Code_departement": str, "Code_region": str},  # keep "01", "2A"
    )
    return df


# Step 2: clean and transform
def clean_data(raw):
    """Return a clean DataFrame with English column names and new columns."""
    df = raw.copy()

    # 1. Rename columns (short English names)
    df = df.rename(columns={
        "Code_departement": "dept_code",
        "Code_region": "region_code",
        "annee": "year",
        "indicateur": "indicator_fr",
        "unite_de_compte": "unit_fr",
        "nombre": "count",
        "taux_pour_mille": "rate_official",
        "insee_pop": "population",
        "insee_pop_millesime": "population_vintage",
        "insee_log": "housing",
        "insee_log_millesime": "housing_vintage",
    })

    # 2. Remove extra spaces and exact duplicates
    for col in ["dept_code", "region_code", "indicator_fr", "unit_fr"]:
        df[col] = df[col].str.strip()
    df = df.drop_duplicates()

    # 3. Translate indicators and units, and stop if something is unknown
    df["indicator"] = df["indicator_fr"].map(INDICATOR_EN)
    df["unit"] = df["unit_fr"].map(UNIT_EN)
    if df["indicator"].isna().any() or df["unit"].isna().any():
        raise ValueError("Unknown indicator or unit found: update the translation tables.")

    # 4. Add useful columns
    df["family"] = df["indicator"].map(FAMILY)
    df["is_subcategory"] = df["indicator"].isin(SUBCATEGORY_INDICATORS)
    df["dept_name"] = df["dept_code"].map(DEPARTMENT_NAMES)
    df["region_name"] = df["region_code"].map(REGION_NAMES)
    df["dept_label"] = df["dept_code"] + " - " + df["dept_name"]

    # 5. Recompute the rate per 1,000 inhabitants ourselves
    df["rate"] = np.where(df["population"] > 0, df["count"] / df["population"] * 1000, np.nan)

    # 6. Drop the French label columns and sort
    df = df.drop(columns=["indicator_fr", "unit_fr"])
    df = df.sort_values(["indicator", "year", "dept_code"]).reset_index(drop=True)
    return df


# Step 3: data-quality report (shown in the "Data quality" tab)
def quality_report(raw, clean):
    """Return a small table with the main data-quality checks."""
    checks = []

    def add(name, result, comment):
        checks.append({"Check": name, "Result": str(result), "Comment": comment})

    add("Rows x columns (raw)", f"{raw.shape[0]} x {raw.shape[1]}",
        "101 departments x 10 years x 18 indicators = 18,180 rows.")
    add("Missing values", int(raw.isna().sum().sum()), "No missing values, no imputation needed.")
    add("Duplicated rows", int(raw.duplicated().sum()), "No duplicates to remove.")
    add("Years covered", f"{clean['year'].min()} - {clean['year'].max()}", "10 full years.")
    add("Departments", clean["dept_code"].nunique(), "Includes Corse (2A, 2B) and 5 overseas departments.")
    add("Indicators", clean["indicator"].nunique(), "Different counting units: they cannot be summed together.")

    # Zero values
    share_zero = (clean["count"] == 0).mean() * 100
    add("Rows with count = 0", f"{share_zero:.1f}%",
        "Mostly homicides and 'Drug use (AFD)' (AFD did not exist before 2020). Not errors.")

    # Negative values
    add("Negative counts", int((clean["count"] < 0).sum()), "None.")

    # Official rate vs our rate
    gap = (clean["rate_official"] - clean["rate"]).abs()
    add("Rows where official rate differs by more than 0.1 per 1,000",
        int((gap > 0.1).sum()),
        "Caused by different population years. We use our own recomputed rate.")

    # Population not up to date
    old_pop = (clean["population_vintage"] < clean["year"]).mean() * 100
    add("Rows using population data older than the year", f"{old_pop:.0f}%",
        "INSEE population stops in 2023 and is reused for 2024-2025. Rates are approximate.")

    # Double counting of drug use
    drug = clean[clean["indicator"].isin(
        ["Drug use (total)", "Drug use (AFD fine)", "Drug use (non-AFD)"])]
    pivot = drug.pivot_table(index=["dept_code", "year"], columns="indicator", values="count")
    max_gap = (pivot["Drug use (AFD fine)"] + pivot["Drug use (non-AFD)"]
               - pivot["Drug use (total)"]).abs().max()
    add("Max gap: total drug use vs AFD + non-AFD", int(max_gap),
        "Total = AFD + non-AFD exactly, so we never add them together.")

    return pd.DataFrame(checks)


# Cached functions used by app.py
@st.cache_data
def load_data():
    """Load and clean the data once, then keep it in memory."""
    return clean_data(load_raw())


@st.cache_data
def load_quality_report():
    """Build the quality report once."""
    raw = load_raw()
    return quality_report(raw, clean_data(raw))


# Quick test
if __name__ == "__main__":
    raw_df = load_raw()
    clean_df = clean_data(raw_df)
    print(clean_df.head())
    print(clean_df.dtypes)
    print(quality_report(raw_df, clean_df).to_string(index=False))
