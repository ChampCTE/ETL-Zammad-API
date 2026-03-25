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
# Transformació historia tipus
# ---------------------------
def transform_ticket_history_from_articles(articles):
    df = pd.DataFrame(articles)

    cols = [
        "id",
        "ticket_id",
        "created_at",
        "type_id"
    ]

    df = df[cols]

    df["ticket_id"] = pd.to_numeric(df["ticket_id"], errors="coerce")
    df["type_id"] = pd.to_numeric(df["type_id"], errors="coerce")

    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")

    df = df.sort_values(["ticket_id", "created_at"])

    df["next_event"] = df.groupby("ticket_id")["created_at"].shift(-1)

    df["duration_minutes"] = (
        df["next_event"] - df["created_at"]
    ).dt.total_seconds() / 60

    df["duration_h_m"] = df["duration_minutes"].apply(
    lambda x: None if pd.isna(x) else f"{int(x//60)}h {int(x%60)}m"
    )

    df = df.where(pd.notnull(df), None)

    return df

# ---------------------------
# Transformació d'estats
# ---------------------------
def transform_ticket_state_history(df_tickets):

    df = df_tickets.copy()

    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")
    df["close_at"] = pd.to_datetime(df["close_at"], errors="coerce")

    rows = []

    for _, row in df.iterrows():

        # 🟢 Obert
        rows.append({
            "ticket_id": row["id"],
            "state_id": row["state_id"],
            "start_time": row["created_at"],
            "end_time": row["close_at"]
        })

        # 🔴 Tancat
        if pd.notna(row["close_at"]):
            rows.append({
                "ticket_id": row["id"],
                "state_id": "closed",
                "start_time": row["close_at"],
                "end_time": None
            })

    df_states = pd.DataFrame(rows)

    # duración
    df_states["duration_minutes"] = (
        df_states["end_time"] - df_states["start_time"]
    ).dt.total_seconds() / 60

    df_states["duration_h_m"] = df_states["duration_minutes"].apply(
        lambda x: None if pd.isna(x) else f"{int(x//60)}h {int(x%60)}m"
    )

    return df_states