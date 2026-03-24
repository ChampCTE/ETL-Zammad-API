#Carrega de la informació per POSTGESQL, entorn final. SIN TESTEAR!
import os
import pandas as pd
import psycopg2
from dotenv import load_dotenv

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
# Creació de les TAULES
# ---------------------------
def create_tables(conn):
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        name TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS organizations (
        id INTEGER PRIMARY KEY,
        name TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ticket_states (
        id INTEGER PRIMARY KEY,
        name TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS time_entry_types (
        id INTEGER PRIMARY KEY,
        name TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY,
        number TEXT,
        title TEXT,
        customer_id INTEGER REFERENCES users(id),
        organization_id INTEGER REFERENCES organizations(id),
        owner_id INTEGER REFERENCES users(id),
        time_h_m TEXT,
        created_at TIMESTAMP,
        close_at TIMESTAMP,
        state_id INTEGER REFERENCES ticket_states(id)
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS time_entries (
        id INTEGER PRIMARY KEY,
        ticket_id INTEGER REFERENCES tickets(id),
        ticket_article_id INTEGER,
        type_id INTEGER REFERENCES time_entry_types(id),
        created_by_id INTEGER REFERENCES users(id),
        created_at TIMESTAMP,
        time_unit FLOAT,
        time_h_m TEXT
    );
    """)

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ticket_summary (
        ticket_id INTEGER PRIMARY KEY REFERENCES tickets(id),
        number TEXT,
        title TEXT,
        customer_name TEXT,
        organization_name TEXT,
        owner_name TEXT,
        state_name TEXT,
        total_time TEXT
    );
    """)

    conn.commit()

# ---------------------------
# Actualizació DIMENSIONES
# ---------------------------
def upsert_dim(conn, table, data_map):
    cursor = conn.cursor()
    for id, name in data_map.items():
        cursor.execute(f"""
            INSERT INTO {table} (id, name)
            VALUES (%s, %s)
            ON CONFLICT (id) DO UPDATE SET name = EXCLUDED.name
        """, (id, name))
    conn.commit()

# ---------------------------
# Actualizació TIKCETS
# ---------------------------
def upsert_tickets(conn, df):
    df = to_str_datetime(df, ["created_at","close_at"])

    df["time_h_m"] = (
        pd.to_numeric(df.get("time_unit", 0), errors="coerce").fillna(0) * 0.25
    ).apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    cursor = conn.cursor()

    for _, row in df.iterrows():
        cursor.execute("""
            INSERT INTO tickets (
                id, number, title, customer_id, organization_id,
                owner_id, time_h_m, created_at, close_at, state_id
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (id) DO UPDATE SET
                number=EXCLUDED.number,
                title=EXCLUDED.title,
                customer_id=EXCLUDED.customer_id,
                organization_id=EXCLUDED.organization_id,
                owner_id=EXCLUDED.owner_id,
                time_h_m=EXCLUDED.time_h_m,
                created_at=EXCLUDED.created_at,
                close_at=EXCLUDED.close_at,
                state_id=EXCLUDED.state_id
        """, tuple(row[[
            "id","number","title","customer_id","organization_id",
            "owner_id","time_h_m","created_at","close_at","state_id"
        ]]))

    conn.commit()

# ---------------------------
# Actualizació TIME ENTRIES
# ---------------------------
def upsert_time_entries(conn, df_time):
    df_time = to_str_datetime(df_time, ["created_at"])

    df_time["time_h_m"] = (
        pd.to_numeric(df_time.get("time_unit", 0), errors="coerce").fillna(0) * 0.25
    ).apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    cursor = conn.cursor()

    for _, row in df_time.iterrows():
        cursor.execute("""
            INSERT INTO time_entries (
                id, ticket_id, ticket_article_id, type_id,
                created_by_id, created_at, time_unit, time_h_m
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (id) DO UPDATE SET
                ticket_id=EXCLUDED.ticket_id,
                ticket_article_id=EXCLUDED.ticket_article_id,
                type_id=EXCLUDED.type_id,
                created_by_id=EXCLUDED.created_by_id,
                created_at=EXCLUDED.created_at,
                time_unit=EXCLUDED.time_unit,
                time_h_m=EXCLUDED.time_h_m
        """, tuple(row[[
            "id","ticket_id","ticket_article_id","type_id",
            "created_by_id","created_at","time_unit","time_h_m"
        ]]))

    conn.commit()

# ---------------------------
# PUJADA AMB DESGRANATJE COMPLET
# ---------------------------
def upsert_ticket_summary(conn, df_tickets, df_time, type_map, users_map, org_map, state_map):
    df_time["type_name"] = df_time["type_id"].map(type_map)
    df_time["type_name"] = df_time["type_name"].apply(clean_column)

    df_total = df_time.groupby("ticket_id")["time_unit"].sum().reset_index()
    df_total["total_time"] = (df_total["time_unit"]*0.25)\
        .apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    df_tickets = df_tickets.copy()
    df_tickets["customer_name"] = df_tickets["customer_id"].map(users_map)
    df_tickets["owner_name"] = df_tickets["owner_id"].map(users_map)
    df_tickets["organization_name"] = df_tickets["organization_id"].map(org_map)
    df_tickets["state_name"] = df_tickets["state_id"].map(state_map)

    df_final = df_total.merge(
        df_tickets[["id","number","title","customer_name","organization_name","owner_name","state_name"]],
        left_on="ticket_id",
        right_on="id",
        how="left"
    )

    cursor = conn.cursor()

    for _, row in df_final.iterrows():
        cursor.execute("""
            INSERT INTO ticket_summary (
                ticket_id, number, title, customer_name,
                organization_name, owner_name, state_name, total_time
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (ticket_id) DO UPDATE SET
                number=EXCLUDED.number,
                title=EXCLUDED.title,
                customer_name=EXCLUDED.customer_name,
                organization_name=EXCLUDED.organization_name,
                owner_name=EXCLUDED.owner_name,
                state_name=EXCLUDED.state_name,
                total_time=EXCLUDED.total_time
        """, (
            row["ticket_id"], row["number"], row["title"],
            row["customer_name"], row["organization_name"],
            row["owner_name"], row["state_name"], row["total_time"]
        ))

    conn.commit()

# ---------------------------
# CARREGA FINAL DE LES DADES
# ---------------------------
def load_all_postgres(df_tickets, df_time, users_map, org_map, state_map, type_map, conn_params):
    conn = psycopg2.connect(**conn_params)

    # 1. Creació de taules
    create_tables(conn)

    # 2. Dimesionat
    upsert_dim(conn, "users", users_map)
    upsert_dim(conn, "organizations", org_map)
    upsert_dim(conn, "ticket_states", state_map)
    upsert_dim(conn, "time_entry_types", type_map)

    # 3. Incremnetals
    upsert_tickets(conn, df_tickets)
    upsert_time_entries(conn, df_time)

    # 4. Visualizació BI
    upsert_ticket_summary(conn, df_tickets, df_time, type_map, users_map, org_map, state_map)

    conn.close()
    print("ETL PostgreSQL completo.")