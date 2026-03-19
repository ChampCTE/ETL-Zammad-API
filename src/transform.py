#TRanformació de les dades crues que ens dona Zammad en "elements" llegibles.
import pandas as pd

# ---------------------------
#Transformació de les Unitates de temps (Ara 1 quart = 15 minuts)
# ---------------------------
def transform_time_entries(time_entries, users_map):
    df = pd.DataFrame(time_entries)

    cols =[
        "id",
        "ticket_id",
        "ticket_article_id",
        "time_unit",
        "type_id",
        "created_by_id",
        "created_at"
    ]

    df = df[cols]

    # Neteja dels tipos
    df["time_unit"] = pd.to_numeric(df["time_unit"], errors="coerce")
    df["type_id"] = pd.to_numeric(df["type_id"], errors="coerce")

    # Dates
    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")

    # Usuaris
    # df["user_name"] = df["created_by_id"].map(users_map)

    # Temps = 1 unidad = 15 minutos = 0.25 horas
    # df["time_hours"] = df["time_unit"] * 0.25

    # Neteja rápida
    df = df.sort_values("created_at")

    return df