###################1. Importer les modules nécessaires######################################

import pandas as pd
from io import StringIO
from my_ds_babel import csv_to_sql

def my_m_and_a(table1, table2, table3):
    # Charger les 3 tables

    df1 = pd.read_csv(table1)
    df2 = pd.read_csv(table2)
    df3 = pd.read_csv(table3)


    #pd.concat() colle (concatène) les trois DataFrames les uns à la suite des autres.
    #ignore_index=True réinitialise les index pour éviter les doublons dans les numéros de lignes.

    df = pd.concat([df1, df2, df3], ignore_index=True)

    if "name" in df.columns:
        split_name = df["name"].astype(str).str.split(" ", n=1, expand=True)
        df["firstname"] = split_name[0]
        df["lastname"] = split_name[0] if split_name.shape(1) > 1 else None
        df .drop(columns = ["name"], inplace = True)

    # Nettoyer les noms de colonnes : enlever espaces, tout en minuscule
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "")

    #Si une colonne est manquante, on la crée et on met None (valeur vide) dedans.

    expected_cols = ["gender", "firstname", "lastname", "email", "age", "city", "country", "created_at", "referral"]
    for col in expected_cols:
        if col not in df.columns:
            df[col] = None

    #reorganiser les colonnes

    df = df[expected_cols]

    # Corriger la casse des noms de colonnes pour correspondre au test
    df.rename(columns={
        "gender": "Gender",
        "firstname": "FirstName",
        "lastname": "LastName",
        "email": "Email",
        "age": "Age",
        "city": "City",
        "country": "Country",
        "created_at": "Created_at",
        "referral": "Referral"
    }, inplace=True)

    # Mapping des valeurs possibles vers 'Female' ou 'Male'
    gender_map = {
        "f": "Female",
        "female": "Female",
        "woman": "Female",
        "m": "Male",
        "male": "Male",
        "man": "Male",
        "0": "Male",
        "1": "Female"
    }

    df["Gender"] = df["Gender"].map(gender_map).fillna("Female")  # ou Male/Female selon les données
     
    # Nettoyer les valeurs : enlever "string_" au début des noms s’il y en a
    df["FirstName"] = df["FirstName"].astype(str).str.replace("^string_", "", regex=True)
    df["LastName"] = df["LastName"].astype(str).str.replace("^string_", "", regex=True)

    #convertir les colonnes en chaine de caractere
    df = df.astype(str)

    #Formater les valeurs de "City" en majuscules initiales
    if "City" in df.columns:
        df["City"] = df["City"].apply(lambda x: x.title() if isinstance(x, str) else x)

    #Nettoyage des doublons
    df.drop_duplicates(inplace=True)

    #reconvertir la frame en csv
    csv_data = df.to_csv(index = False)

    #convertion en table sql
    csv_to_sql(StringIO(csv_data), 'plastic_free_boutique.sql', 'customers')

    return df