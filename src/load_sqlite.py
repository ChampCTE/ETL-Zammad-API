#Carrega de la informació per SQLite, entorn de proves abans de poder accedir a una Base de Dades.
import os
import sqlite3
import pandas as pd

# ---------------------------
# Utils - Correció de les dates a String per evitar problemes a la BBDD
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
# TAULA TIKCETS
# ---------------------------
def create_table_tickets(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY,
        number TEXT,
        title TEXT,
        customer_name TEXT,
        organization_name TEXT,
        owner_name TEXT,
        time_h_m TEXT,
        created_at TEXT,
        close_at TEXT,
        state_name TEXT
    )
    """)

def upsert_tickets_sqlite(conn, df):
    df = to_str_datetime(df, ["created_at", "close_at"])
    df["time_h_m"] = (pd.to_numeric(df.get("time_unit", 0), errors="coerce").fillna(0) * 0.25)\
        .apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")
    for _, row in df.iterrows():
        conn.execute("""
            INSERT INTO tickets VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                number=excluded.number,
                title=excluded.title,
                customer_name=excluded.customer_name,
                organization_name=excluded.organization_name,
                owner_name=excluded.owner_name,
                time_h_m=excluded.time_h_m,
                created_at=excluded.created_at,
                close_at=excluded.close_at,
                state_name=excluded.state_name
        """, tuple(row[[
            "id","number","title","customer_name","organization_name",
            "owner_name","time_h_m","created_at","close_at","state_name"
        ]]))

# ---------------------------
# TAULA TIME ENTRIES
# ---------------------------
def create_table_time_entries(conn):
    conn.execute("""
    CREATE TABLE IF NOT EXISTS time_entries (
        id INTEGER PRIMARY KEY,
        ticket_id INTEGER,
        ticket_article_id INTEGER,
        type_id INTEGER,
        created_by_id INTEGER,
        created_at TEXT,
        user_name TEXT,
        time_h_m TEXT,
        time_unit REAL
    )
    """)

def upsert_time_entries_sqlite(conn, df_time):
    df_time = to_str_datetime(df_time, ["created_at"])
    df_time["time_h_m"] = (pd.to_numeric(df_time.get("time_unit",0), errors="coerce").fillna(0)*0.25)\
        .apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")
    for _, row in df_time.iterrows():
        conn.execute("""
            INSERT INTO time_entries VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                ticket_id=excluded.ticket_id,
                ticket_article_id=excluded.ticket_article_id,
                type_id=excluded.type_id,
                created_by_id=excluded.created_by_id,
                created_at=excluded.created_at,
                user_name=excluded.user_name,
                time_h_m=excluded.time_h_m,
                time_unit=excluded.time_unit
        """, tuple(row[[
            "id","ticket_id","ticket_article_id","type_id",
            "created_by_id","created_at","user_name","time_h_m","time_unit"
        ]]))

# ---------------------------
# TAULA SUMMARY (PIVOT DiNÁMIC)
# ---------------------------
def create_table_ticket_summary(conn, df_time, df_tickets, type_map):
    # Todos los tipos de actividad únicos
    df_time["type_name"] = df_time["type_id"].map(type_map)
    df_time["type_name"] = df_time["type_name"].apply(clean_column)
    unique_types = df_time["type_name"].dropna().unique()

    base_cols = [
        "ticket_id INTEGER PRIMARY KEY",
        "number TEXT",
        "title TEXT",
        "customer_name TEXT",
        "organization_name TEXT",
        "owner_name TEXT",
        "state_name TEXT",
        "total_time TEXT"
    ]

    type_cols = [f'"{t}" TEXT' for t in unique_types]

    conn.execute(f"""
        CREATE TABLE IF NOT EXISTS ticket_summary (
            {",".join(base_cols + type_cols)}
        )
    """)

# ---------------------------
# PUJADA AMB DESGRANATJE COMPLET
# ---------------------------
def upsert_ticket_summary(conn, df_tickets, df_time, type_map):
    df_time["type_name"] = df_time["type_id"].map(type_map)
    df_time["type_name"] = df_time["type_name"].apply(clean_column)

    # Total
    df_total = df_time.groupby("ticket_id")["time_unit"].sum().reset_index()
    df_total["total_time"] = (df_total["time_unit"]*0.25)\
        .apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    # Pivot!
    df_pivot = df_time.pivot_table(
        index="ticket_id",
        columns="type_name",
        values="time_unit",
        aggfunc="sum",
        fill_value=0
    ).reset_index()

    # Conversció H:M
    for col in df_pivot.columns:
        if col != "ticket_id":
            df_pivot[col] = (df_pivot[col]*0.25).apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    # merge total + pivot + info tickets
    df_final = df_total.merge(df_pivot, on="ticket_id", how="left")
    df_final = df_final.merge(
        df_tickets[["id","number","title","customer_name","organization_name","owner_name","state_name"]],
        left_on="ticket_id",
        right_on="id",
        how="left"
    )

    cols = [c for c in df_final.columns if c not in ["id","time_unit"]]

    # Insert/Update
    for _, row in df_final.iterrows():
        values = [row.get(c, "0h 0m") for c in cols]
        placeholders = ",".join(["?"]*len(cols))
        update = ",".join([f'"{c}"=excluded."{c}"' for c in cols if c != "ticket_id"])
        conn.execute(f"""
            INSERT INTO ticket_summary ({",".join([f'"{c}"' for c in cols])})
            VALUES ({placeholders})
            ON CONFLICT(ticket_id) DO UPDATE SET {update}
        """, values)

# ---------------------------
# CARREGA FINAL DE LES DADES
# ---------------------------
def load_all(df_tickets, df_time, db_path=None, type_map=None):
    if db_path is None:
        os.makedirs("data", exist_ok=True)
        db_path = os.path.join("data","etl.db")
    if type_map is None:
        type_map = {}

    conn = sqlite3.connect(db_path)
    create_table_tickets(conn)
    create_table_time_entries(conn)
    create_table_ticket_summary(conn, df_time, df_tickets, type_map)
    upsert_tickets_sqlite(conn, df_tickets)
    upsert_time_entries_sqlite(conn, df_time)
    upsert_ticket_summary(conn, df_tickets, df_time, type_map)
    conn.commit()
    conn.close()
    print(f"ETL incremental SQLite completo: {db_path}")