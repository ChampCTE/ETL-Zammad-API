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
            df[col] = pd.to_datetime(df[col], errors="coerce")
            df[col] = df[col].astype(object)
            df[col] = df[col].where(pd.notnull(df[col]), None)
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

    # Usuaris
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id BIGINT PRIMARY KEY,
        name TEXT
    );
    """)
    # Empresas
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS organizations (
        id BIGINT PRIMARY KEY,
        name TEXT
    );
    """)
    # Estat dels Tickets
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ticket_states (
        id BIGINT PRIMARY KEY,
        name TEXT
    );
    """)
    # Tipos d'entradas
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS time_entry_types (
        id BIGINT PRIMARY KEY,
        name TEXT
    );
    """)
    # Tickets
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id BIGINT PRIMARY KEY,
        number TEXT,
        title TEXT,
        customer_id BIGINT REFERENCES users(id),
        organization_id BIGINT REFERENCES organizations(id),
        owner_id BIGINT REFERENCES users(id),
        time_h_m TEXT,
        created_at TIMESTAMP,
        close_at TIMESTAMP,
        state_id BIGINT REFERENCES ticket_states(id)
    );
    """)
    # Entrdas de Temps
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS time_entries (
        id BIGINT PRIMARY KEY,
        ticket_id BIGINT REFERENCES tickets(id),
        ticket_article_id BIGINT,
        type_id BIGINT REFERENCES time_entry_types(id),
        created_by_id BIGINT REFERENCES users(id),
        created_at TIMESTAMP,
        time_unit FLOAT,
        time_h_m TEXT
    );
    """)
    # Resum dels Tickets (Cosum Huma, No optimitzat)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ticket_summary (
        ticket_id BIGINT PRIMARY KEY REFERENCES tickets(id),
        number TEXT,
        title TEXT,
        customer_name TEXT,
        organization_name TEXT,
        owner_name TEXT,
        state_name TEXT,
        total_time TEXT
    );
    """)
    # Historic d'events dels tickets
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ticket_event_history (
        id BIGINT PRIMARY KEY,
        ticket_id BIGINT REFERENCES tickets(id),
        event_type_id TEXT,
        event_time TIMESTAMP,
        next_event_time TIMESTAMP,
        duration_minutes FLOAT,
        duration_h_m TEXT
    );
    """)
    # Histocis d'estat dels tickets
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ticket_state_history (
        id SERIAL PRIMARY KEY,
        ticket_id BIGINT REFERENCES tickets(id),
        state_id BIGINT,
        state_name TEXT,
        start_time TIMESTAMP,
        end_time TIMESTAMP,
        duration_minutes FLOAT,
        duration_h_m TEXT
    );
    """)
    # Temps amb contexte
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fact_ticket_time (
        id SERIAL PRIMARY KEY,
        ticket_id BIGINT REFERENCES tickets(id),
        organization_id BIGINT,
        customer_id BIGINT,
        owner_id BIGINT,
        type_id BIGINT REFERENCES time_entry_types(id),
        created_at TIMESTAMP,
        time_unit FLOAT
    );
    """)
    # Temps + Estat
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS fact_ticket_time_enriched (
        id SERIAL PRIMARY KEY,
        ticket_id BIGINT REFERENCES tickets(id),
        organization_id BIGINT,
        customer_id BIGINT,
        owner_id BIGINT,
        state_id BIGINT,
        type_id BIGINT REFERENCES time_entry_types(id),
        created_at TIMESTAMP,
        time_unit FLOAT
    );
    """)

    conn.commit()

# ---------------------------
# Dimensions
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
# Tickets
# ---------------------------
def upsert_tickets(conn, df):
    df = to_str_datetime(df, ["created_at", "close_at"]) 

    df["time_h_m"] = None

    id_cols = ["id", "customer_id", "organization_id", "owner_id", "state_id"]

    for col in id_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
            df[col] = df[col].astype("Int64")  # permite NULLs
            df[col] = df[col].where(pd.notnull(df[col]), None)

    cursor = conn.cursor()

    for _, row in df.iterrows():
        values = tuple(
                    None if pd.isna(v) else v
                    for v in row[[
                        "id","number","title","customer_id","organization_id",
                        "owner_id","time_h_m","created_at","close_at","state_id"
                    ]]
                )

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
        """, values)

    conn.commit()

# ---------------------------
# Entrades de Temps
# ---------------------------
def upsert_time_entries(conn, df_time):
    df_time = to_str_datetime(df_time, ["created_at"])

    df_time["time_h_m"] = (
        pd.to_numeric(df_time.get("time_unit", 0), errors="coerce").fillna(0) * 0.25
    ).apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    id_cols = ["id","ticket_id","ticket_article_id","type_id","created_by_id"]

    for col in id_cols:
        if col in df_time.columns:
            df_time[col] = pd.to_numeric(df_time[col], errors="coerce")
            df_time[col] = df_time[col].astype("Int64")
            df_time[col] = df_time[col].where(pd.notnull(df_time[col]), None)

    cursor = conn.cursor()

    for _, row in df_time.iterrows():

        values = tuple(
            None if pd.isna(v) else v
            for v in row[[
                "id","ticket_id","ticket_article_id","type_id",
                "created_by_id","created_at","time_unit","time_h_m"
            ]]
        )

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
        """, values)

    conn.commit()

# ---------------------------
# Históric de Tipus
# ---------------------------
def upsert_ticket_event_history(conn, df_hist):

    df_hist = df_hist.rename(columns={
        "created_at": "event_time",
        "next_event": "next_event_time"
    })
    
    df_hist = to_str_datetime(df_hist, ["event_time", "next_event_time"])

    cursor = conn.cursor()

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

        cursor.execute("""
            INSERT INTO ticket_event_history (
                id, ticket_id, event_type_id,
                event_time, next_event_time, duration_minutes, duration_h_m
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (id) DO UPDATE SET
                ticket_id=EXCLUDED.ticket_id,
                event_type_id=EXCLUDED.event_type_id,
                event_time=EXCLUDED.event_time,
                next_event_time=EXCLUDED.next_event_time,
                duration_minutes=EXCLUDED.duration_minutes,
                duration_h_m=EXCLUDED.duration_h_m
        """, values)

    conn.commit()

# ---------------------------
# Históric d'estats
# ---------------------------
def upsert_ticket_state_history(conn, df_states):

    df_states = to_str_datetime(df_states, ["start_time", "end_time"])

    cursor = conn.cursor()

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
                row["duration_h_m"],
            ]
        )
        cursor.execute("""
            INSERT INTO ticket_state_history (
                ticket_id, state_id, state_name, start_time, end_time,
                duration_minutes, duration_h_m
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, values)

    conn.commit()

# ---------------------------
#  Temps amb contexte
# ---------------------------
def upsert_fact_ticket_time(conn, df_time, df_tickets):

    df = df_time.merge(
        df_tickets[["id","organization_id","customer_id","owner_id"]],
        left_on="ticket_id",
        right_on="id",
        how="left"
    )

    cursor = conn.cursor()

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

        cursor.execute("""
            INSERT INTO fact_ticket_time (
                ticket_id, organization_id, customer_id,
                owner_id, type_id, created_at, time_unit
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, values)

    conn.commit()

# ---------------------------
# Temps + Estat
# ---------------------------
def upsert_fact_ticket_time_enriched(conn, df_time, df_state, df_tickets):

    # merge amb tickets
    df = df_time.merge(
        df_tickets[["id","organization_id","customer_id","owner_id"]],
        left_on="ticket_id",
        right_on="id",
        how="left"
    )

    df = df.merge(
        df_state,
        on="ticket_id",
        how="left"
    )

    # filtrat
    df = df[
        (df["created_at"] >= df["start_time"]) &
        ((df["end_time"].isna()) | (df["created_at"] <= df["end_time"]))
    ]

    df = df.drop_duplicates(subset=[
         "ticket_id", "created_at", "type_id", "state_id"
    ])

    cursor = conn.cursor()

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

        cursor.execute("""
            INSERT INTO fact_ticket_time_enriched (
                ticket_id, organization_id, customer_id,
                owner_id, state_id, type_id, created_at, time_unit
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, values)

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

    df_total["total_time"] = (df_total["time_unit"] * 0.25)\
        .apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")
    
    df_final = df_tickets.merge(
        df_total,
        left_on="id",
        right_on="ticket_id",
        how="left"
    )

    df_final["total_time"] = df_final["total_time"].fillna("0h 0m")

    cursor = conn.cursor()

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
        """, values)

    conn.commit()

# ---------------------------
# CARREGA FINAL DE LES DADES
# ---------------------------
def load_all_postgres(df_tickets, df_time, df_history, df_state, users_map, org_map, state_map, type_map, conn_params):
    conn = psycopg2.connect(**conn_params)

    # 1. Creació de taules
    create_tables(conn)

    # 2. Dimesionat
    upsert_dim(conn, "users", users_map)
    upsert_dim(conn, "organizations", org_map)
    upsert_dim(conn, "ticket_states", state_map)
    upsert_dim(conn, "time_entry_types", type_map)

    cursor = conn.cursor()
    cursor.execute("TRUNCATE fact_ticket_time;")
    cursor.execute("TRUNCATE fact_ticket_time_enriched;")
    cursor.execute("TRUNCATE ticket_state_history;") 
    conn.commit()

    # 3. Incremnetals
    upsert_tickets(conn, df_tickets)
    upsert_time_entries(conn, df_time)
    upsert_ticket_event_history(conn, df_history)
    upsert_ticket_state_history(conn, df_state)
    upsert_fact_ticket_time(conn, df_time, df_tickets)
    upsert_fact_ticket_time_enriched(conn, df_time, df_state, df_tickets)

    # 4. Visualizació BI
    upsert_ticket_summary(conn, df_tickets, df_time, type_map, users_map, org_map, state_map)

    conn.close()
    print("ETL PostgreSQL completo.")