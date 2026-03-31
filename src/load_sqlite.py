# Carrega de la informació per SQLite, entorn de proves.
import os
import sqlite3
import pandas as pd

# ---------------------------
# Utils
# ---------------------------
def to_str_datetime(df, columns):
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-%d %H:%M:%S")
    return df

def clean_column(name):
    if not isinstance(name, str) or not name:
        return None
    return (
        name.lower()
        .replace(" ", "_")
        .replace(".", "")
        .replace("-", "_")
    )

# ---------------------------
# Creació de les TAULES
# ---------------------------
def create_tables(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        name TEXT
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS organizations (
        id INTEGER PRIMARY KEY,
        name TEXT
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS ticket_states (
        id INTEGER PRIMARY KEY,
        name TEXT
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS time_entry_types (
        id INTEGER PRIMARY KEY,
        name TEXT
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY,
        number TEXT,
        title TEXT,
        customer_id INTEGER,
        organization_id INTEGER,
        owner_id INTEGER,
        time_h_m TEXT,
        created_at TEXT,
        close_at TEXT,
        state_id INTEGER,
        FOREIGN KEY (customer_id) REFERENCES users(id),
        FOREIGN KEY (organization_id) REFERENCES organizations(id),
        FOREIGN KEY (owner_id) REFERENCES users(id),
        FOREIGN KEY (state_id) REFERENCES ticket_states(id)
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS time_entries (
        id INTEGER PRIMARY KEY,
        ticket_id INTEGER,
        ticket_article_id INTEGER,
        type_id INTEGER,
        created_by_id INTEGER,
        created_at TEXT,
        time_unit REAL,
        time_h_m TEXT,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id),
        FOREIGN KEY (created_by_id) REFERENCES users(id),
        FOREIGN KEY (type_id) REFERENCES time_entry_types(id)
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS ticket_summary (
        ticket_id INTEGER PRIMARY KEY,
        number TEXT,
        title TEXT,
        customer_name TEXT,
        organization_name TEXT,
        owner_name TEXT,
        state_name TEXT,
        total_time TEXT,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id)
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS ticket_event_history (
        id INTEGER PRIMARY KEY,
        ticket_id INTEGER,
        event_type_id TEXT,
        event_time TEXT,
        next_event_time TEXT,
        duration_minutes REAL,
        duration_h_m TEXT,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id)
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS ticket_state_history (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER,
        state_id INTEGER,
        state_name TEXT,
        start_time TEXT,
        end_time TEXT,
        duration_minutes REAL,
        duration_h_m TEXT,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id)
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS fact_ticket_time (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER,
        organization_id INTEGER,
        customer_id INTEGER,
        owner_id INTEGER,
        type_id INTEGER,
        created_at TEXT,
        time_unit REAL,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id),
        FOREIGN KEY (type_id) REFERENCES time_entry_types(id)
    )""")

    conn.execute("""
    CREATE TABLE IF NOT EXISTS fact_ticket_time_enriched (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id INTEGER,
        organization_id INTEGER,
        customer_id INTEGER,
        owner_id INTEGER,
        state_id INTEGER,
        type_id INTEGER,
        created_at TEXT,
        time_unit REAL,
        FOREIGN KEY (ticket_id) REFERENCES tickets(id),
        FOREIGN KEY (type_id) REFERENCES time_entry_types(id)
    )""")

# ---------------------------
# Dimensions
# ---------------------------
def upsert_dim(conn, table, data_map):
    for id, name in data_map.items():
        conn.execute(f"""
            INSERT INTO {table} (id, name)
            VALUES (?, ?)
            ON CONFLICT(id) DO UPDATE SET name=excluded.name
        """, (id, name))

# ---------------------------
# Tickets
# ---------------------------
def upsert_tickets(conn, df):
    df = to_str_datetime(df, ["created_at", "close_at"])
    df["time_h_m"] = None

    id_cols = ["id", "customer_id", "organization_id", "owner_id", "state_id"]
    for col in id_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df[col] = df[col].where(pd.notnull(df[col]), None)

    for _, row in df.iterrows():
        values = tuple(
            None if pd.isna(v) else v
            for v in row[[
                "id", "number", "title", "customer_id", "organization_id",
                "owner_id", "time_h_m", "created_at", "close_at", "state_id"
            ]]
        )
        conn.execute("""
            INSERT INTO tickets (
                id, number, title, customer_id, organization_id,
                owner_id, time_h_m, created_at, close_at, state_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                number=excluded.number,
                title=excluded.title,
                customer_id=excluded.customer_id,
                organization_id=excluded.organization_id,
                owner_id=excluded.owner_id,
                time_h_m=excluded.time_h_m,
                created_at=excluded.created_at,
                close_at=excluded.close_at,
                state_id=excluded.state_id
        """, values)

# ---------------------------
# Entrades de Temps
# ---------------------------
def upsert_time_entries(conn, df_time):
    df_time = to_str_datetime(df_time, ["created_at"])
    df_time["time_h_m"] = (
        pd.to_numeric(df_time.get("time_unit", 0), errors="coerce").fillna(0) * 0.25
    ).apply(lambda x: f"{int(x)}h {int((x - int(x)) * 60)}m")

    id_cols = ["id", "ticket_id", "ticket_article_id", "type_id", "created_by_id"]
    for col in id_cols:
        if col in df_time.columns:
            df_time[col] = pd.to_numeric(df_time[col], errors="coerce")
            df_time[col] = df_time[col].where(pd.notnull(df_time[col]), None)

    for _, row in df_time.iterrows():
        values = tuple(
            None if pd.isna(v) else v
            for v in row[[
                "id", "ticket_id", "ticket_article_id", "type_id",
                "created_by_id", "created_at", "time_unit", "time_h_m"
            ]]
        )
        conn.execute("""
            INSERT INTO time_entries (
                id, ticket_id, ticket_article_id, type_id,
                created_by_id, created_at, time_unit, time_h_m
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                ticket_id=excluded.ticket_id,
                ticket_article_id=excluded.ticket_article_id,
                type_id=excluded.type_id,
                created_by_id=excluded.created_by_id,
                created_at=excluded.created_at,
                time_unit=excluded.time_unit,
                time_h_m=excluded.time_h_m
        """, values)

# ---------------------------
# Històric d'events
# ---------------------------
def upsert_ticket_event_history(conn, df_hist):
    df_hist = df_hist.rename(columns={
        "created_at": "event_time",
        "next_event": "next_event_time"
    })
    df_hist = to_str_datetime(df_hist, ["event_time", "next_event_time"])

    for _, row in df_hist.iterrows():
        values = tuple(
            None if pd.isna(v) else v
            for v in [
                row["id"],
                row["ticket_id"],
                row["type_id"],
                row["event_time"],
                row["next_event_time"],
                row["duration_minutes"],
                row["duration_h_m"]
            ]
        )
        conn.execute("""
            INSERT INTO ticket_event_history (
                id, ticket_id, event_type_id,
                event_time, next_event_time, duration_minutes, duration_h_m
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                ticket_id=excluded.ticket_id,
                event_type_id=excluded.event_type_id,
                event_time=excluded.event_time,
                next_event_time=excluded.next_event_time,
                duration_minutes=excluded.duration_minutes,
                duration_h_m=excluded.duration_h_m
        """, values)

# ---------------------------
# Històric d'estats
# ---------------------------
def upsert_ticket_state_history(conn, df_states):
    df_states = to_str_datetime(df_states, ["start_time", "end_time"])

    for _, row in df_states.iterrows():
        values = tuple(
            None if pd.isna(v) else v
            for v in [
                row["ticket_id"],
                row["state_id"],
                row.get("state_name"),
                row["start_time"],
                row["end_time"],
                row["duration_minutes"],
                row["duration_h_m"]
            ]
        )
        conn.execute("""
            INSERT INTO ticket_state_history (
                ticket_id, state_id, state_name, start_time, end_time,
                duration_minutes, duration_h_m
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, values)

# ---------------------------
# Temps amb context
# ---------------------------
def upsert_fact_ticket_time(conn, df_time, df_tickets):
    df = df_time.merge(
        df_tickets[["id", "organization_id", "customer_id", "owner_id"]],
        left_on="ticket_id",
        right_on="id",
        how="left"
    )
    df = to_str_datetime(df, ["created_at"])

    for _, row in df.iterrows():
        values = tuple(
            None if pd.isna(v) else v
            for v in [
                row["ticket_id"],
                row["organization_id"],
                row["customer_id"],
                row["owner_id"],
                row["type_id"],
                row["created_at"],
                row["time_unit"]
            ]
        )
        conn.execute("""
            INSERT INTO fact_ticket_time (
                ticket_id, organization_id, customer_id,
                owner_id, type_id, created_at, time_unit
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, values)

# ---------------------------
# Temps + Estat
# ---------------------------
def upsert_fact_ticket_time_enriched(conn, df_time, df_state, df_tickets):
    df = df_time.merge(
        df_tickets[["id", "organization_id", "customer_id", "owner_id"]],
        left_on="ticket_id",
        right_on="id",
        how="left"
    )
    df = df.merge(df_state, on="ticket_id", how="left")

    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")
    df["start_time"] = pd.to_datetime(df["start_time"], errors="coerce")
    df["end_time"] = pd.to_datetime(df["end_time"], errors="coerce")

    df = df[
        (df["created_at"] >= df["start_time"]) &
        ((df["end_time"].isna()) | (df["created_at"] <= df["end_time"]))
    ]
    df = df.drop_duplicates(subset=["ticket_id", "created_at", "type_id", "state_id"])

    df = to_str_datetime(df, ["created_at"])

    for _, row in df.iterrows():
        values = tuple(
            None if pd.isna(v) else v
            for v in [
                row["ticket_id"],
                row["organization_id"],
                row["customer_id"],
                row["owner_id"],
                row["state_id"],
                row["type_id"],
                row["created_at"],
                row["time_unit"]
            ]
        )
        conn.execute("""
            INSERT INTO fact_ticket_time_enriched (
                ticket_id, organization_id, customer_id,
                owner_id, state_id, type_id, created_at, time_unit
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, values)

# ---------------------------
# Ticket Summary
# ---------------------------
def upsert_ticket_summary(conn, df_tickets, df_time, type_map, users_map, org_map, state_map):
    df_time["type_name"] = df_time["type_id"].map(type_map)
    df_time["type_name"] = df_time["type_name"].apply(clean_column)

    df_total = df_time.groupby("ticket_id")["time_unit"].sum().reset_index()
    df_total["total_time"] = (df_total["time_unit"] * 0.25)\
        .apply(lambda x: f"{int(x)}h {int((x - int(x)) * 60)}m")

    df_tickets = df_tickets.copy()
    df_tickets["customer_name"] = df_tickets["customer_id"].map(users_map)
    df_tickets["owner_name"] = df_tickets["owner_id"].map(users_map)
    df_tickets["organization_name"] = df_tickets["organization_id"].map(org_map)
    df_tickets["state_name"] = df_tickets["state_id"].map(state_map)

    df_final = df_tickets.merge(
        df_total,
        left_on="id",
        right_on="ticket_id",
        how="left"
    )
    df_final["total_time"] = df_final["total_time"].fillna("0h 0m")

    for _, row in df_final.iterrows():
        values = tuple(
            None if pd.isna(v) else v
            for v in [
                row["id"],
                row["number"],
                row["title"],
                row["customer_name"],
                row["organization_name"],
                row["owner_name"],
                row["state_name"],
                row["total_time"]
            ]
        )
        conn.execute("""
            INSERT INTO ticket_summary (
                ticket_id, number, title, customer_name,
                organization_name, owner_name, state_name, total_time
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(ticket_id) DO UPDATE SET
                number=excluded.number,
                title=excluded.title,
                customer_name=excluded.customer_name,
                organization_name=excluded.organization_name,
                owner_name=excluded.owner_name,
                state_name=excluded.state_name,
                total_time=excluded.total_time
        """, values)

# ---------------------------
# CARREGA FINAL
# ---------------------------
def load_all(df_tickets, df_time, df_history, df_state, users_map, org_map, state_map, type_map, db_path=None):
    if db_path is None:
        os.makedirs("data", exist_ok=True)
        db_path = os.path.join("data", "etl.db")
    if type_map is None:
        type_map = {}

    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")

    # 1. Creació de taules
    create_tables(conn)

    # 2. Dimensions
    upsert_dim(conn, "users", users_map)
    upsert_dim(conn, "organizations", org_map)
    upsert_dim(conn, "ticket_states", state_map)
    upsert_dim(conn, "time_entry_types", type_map)

    # TRUNCATE equivalent en SQLite
    conn.execute("DELETE FROM fact_ticket_time;")
    conn.execute("DELETE FROM fact_ticket_time_enriched;")
    conn.execute("DELETE FROM ticket_state_history;")

    # 3. Incrementals
    upsert_tickets(conn, df_tickets)
    upsert_time_entries(conn, df_time)
    upsert_ticket_event_history(conn, df_history)
    upsert_ticket_state_history(conn, df_state)
    upsert_fact_ticket_time(conn, df_time, df_tickets)
    upsert_fact_ticket_time_enriched(conn, df_time, df_state, df_tickets)

    # 4. Taula BI
    upsert_ticket_summary(conn, df_tickets, df_time, type_map, users_map, org_map, state_map)

    conn.commit()
    conn.close()
    print(f"ETL SQLite complet: {db_path}")