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

    # Neteja rápida
    df = df.sort_values("created_at")

    return df

# ---------------------------
# Transformació de l'historial real de canvis d'estat
# ---------------------------
def transform_ticket_state_history(all_history):
    rows = []

    for entry in all_history:
        if entry.get("attribute") != "state":  # camp real és 'attribute', no 'history_attribute'
            continue
        rows.append({
            "ticket_id":  entry["ticket_id"],
            "state_id":   entry.get("id_to"),        # camp real és 'id_to', no 'history_relation_id'
            "state_name": entry.get("value_to"),
            "start_time": pd.to_datetime(entry.get("created_at"), errors="coerce"),
        })

    if not rows:
        return pd.DataFrame(columns=[
            "ticket_id", "state_id", "state_name",
            "start_time", "end_time", "duration_minutes", "duration_h_m"
        ])

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["ticket_id", "state_id", "start_time"])  # evita duplicats
    df = df.sort_values(["ticket_id", "start_time"])

    # end_time = start_time del següent canvi d'estat del mateix ticket
    df["end_time"] = df.groupby("ticket_id")["start_time"].shift(-1)

    df["duration_minutes"] = (
        df["end_time"] - df["start_time"]
    ).dt.total_seconds() / 60

    df["duration_h_m"] = df["duration_minutes"].apply(
        lambda x: None if pd.isna(x) else f"{int(x // 60)}h {int(x % 60)}m"
    )

    return df

# ---------------------------
# Transformació de tots els events (no només estats)
# ---------------------------
def transform_ticket_event_history(all_history):
    rows = []

    for entry in all_history:
        rows.append({
            "id":         entry.get("id"),
            "ticket_id":  entry["ticket_id"],
            "type_id":    str(entry.get("type", "")) if entry.get("type") else None,
            "created_at": pd.to_datetime(entry.get("created_at"), errors="coerce"),
        })

    if not rows:
        return pd.DataFrame(columns=[
            "id", "ticket_id", "type_id",
            "created_at", "next_event", "duration_minutes", "duration_h_m"
        ])

    df = pd.DataFrame(rows)
    df = df.sort_values(["ticket_id", "created_at"])

    df["next_event"] = df.groupby("ticket_id")["created_at"].shift(-1)

    df["duration_minutes"] = (
        df["next_event"] - df["created_at"]
    ).dt.total_seconds() / 60

    df["duration_h_m"] = df["duration_minutes"].apply(
        lambda x: None if pd.isna(x) else f"{int(x // 60)}h {int(x % 60)}m"
    )

    df = df.where(pd.notnull(df), None)
    return df