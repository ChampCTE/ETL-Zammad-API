#Data transformation functions for the OTRS API ETL process
import pandas as pd

# ---------------------------
# Transformation of time entries (Now 1 quarter = 15 minutes)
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

    # Clean up types
    df["time_unit"] = pd.to_numeric(df["time_unit"], errors="coerce")
    df["type_id"] = pd.to_numeric(df["type_id"], errors="coerce")

    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")

    # Quick clean-up
    df = df.sort_values("created_at")

    return df

# ---------------------------
# Transformation of the real change history of ticket states
# ---------------------------
def transform_ticket_state_history(all_history):
    rows = []

    for entry in all_history:
        if entry.get("attribute") != "state": 
            continue
        rows.append({
            "ticket_id":  entry["ticket_id"],
            "state_id":   entry.get("id_to"),
            "state_name": entry.get("value_to"),
            "start_time": pd.to_datetime(entry.get("created_at"), errors="coerce"),
        })

    if not rows:
        return pd.DataFrame(columns=[
            "ticket_id", "state_id", "state_name",
            "start_time", "end_time", "duration_minutes", "duration_h_m"
        ])

    df = pd.DataFrame(rows)
    df = df.drop_duplicates(subset=["ticket_id", "state_id", "start_time"])  # avoid duplicates
    df = df.sort_values(["ticket_id", "start_time"])

    # end_time = start_time of the next state change for the same ticket
    df["end_time"] = df.groupby("ticket_id")["start_time"].shift(-1)

    df["duration_minutes"] = (
        df["end_time"] - df["start_time"]
    ).dt.total_seconds() / 60

    df["duration_h_m"] = df["duration_minutes"].apply(
        lambda x: None if pd.isna(x) else f"{int(x // 60)}h {int(x % 60)}m"
    )

    return df

# ---------------------------
# Transformation of all events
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