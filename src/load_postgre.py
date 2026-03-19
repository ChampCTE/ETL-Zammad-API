#Carrega de la informació per POSTGESQL, entorn final. SIN TESTEAR!
import pandas as pd
import psycopg2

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
def upsert_tickets_postgres(conn, df):
    df = to_str_datetime(df, ["created_at","close_at"])
    df["time_unit"] = pd.to_numeric(df.get("time_unit",0), errors="coerce").fillna(0)
    df["time_hours"] = df["time_unit"] * 0.25
    df["hours"] = df["time_hours"].astype(int)
    df["minutes"] = ((df["time_hours"] - df["hours"])*60).astype(int)
    df["time_h_m"] = df["hours"].astype(str) + "h " + df["minutes"].astype(str) + "m"

    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY,
        number TEXT,
        title TEXT,
        customer_name TEXT,
        organization_name TEXT,
        owner_name TEXT,
        time_unit NUMERIC,
        hours INTEGER,
        minutes INTEGER,
        time_h_m TEXT,
        created_at TIMESTAMP,
        close_at TIMESTAMP,
        state_name TEXT
    )
    """)
    conn.commit()

    for _, row in df.iterrows():
        cursor.execute("""
            INSERT INTO tickets (
                id, number, title, customer_name, organization_name,
                owner_name, time_unit, hours, minutes, time_h_m,
                created_at, close_at, state_name
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET
                number=EXCLUDED.number,
                title=EXCLUDED.title,
                customer_name=EXCLUDED.customer_name,
                organization_name=EXCLUDED.organization_name,
                owner_name=EXCLUDED.owner_name,
                time_unit=EXCLUDED.time_unit,
                hours=EXCLUDED.hours,
                minutes=EXCLUDED.minutes,
                time_h_m=EXCLUDED.time_h_m,
                created_at=EXCLUDED.created_at,
                close_at=EXCLUDED.close_at,
                state_name=EXCLUDED.state_name
        """, tuple(row[["id","number","title","customer_name","organization_name",
                        "owner_name","time_unit","hours","minutes","time_h_m",
                        "created_at","close_at","state_name"]]))
    conn.commit()

# ---------------------------
# TAULA TIME ENTRIES
# ---------------------------
def upsert_time_entries_postgres(conn, df_time):
    df_time = to_str_datetime(df_time, ["created_at"])
    df_time["time_unit"] = pd.to_numeric(df_time.get("time_unit",0), errors="coerce").fillna(0)
    df_time["time_hours"] = df_time["time_unit"] * 0.25
    df_time["hours"] = df_time["time_hours"].astype(int)
    df_time["minutes"] = ((df_time["time_hours"] - df_time["hours"])*60).astype(int)
    df_time["time_h_m"] = df_time["hours"].astype(str) + "h " + df_time["minutes"].astype(str) + "m"

    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS time_entries (
        id INTEGER PRIMARY KEY,
        ticket_id INTEGER,
        ticket_article_id INTEGER,
        type_id INTEGER,
        created_by_id INTEGER,
        created_at TIMESTAMP,
        user_name TEXT,
        time_unit NUMERIC,
        time_hours NUMERIC,
        hours INTEGER,
        minutes INTEGER,
        time_h_m TEXT
    )
    """)
    conn.commit()

    for _, row in df_time.iterrows():
        cursor.execute("""
            INSERT INTO time_entries (
                id, ticket_id, ticket_article_id, type_id,
                created_by_id, created_at, user_name,
                time_unit, time_hours, hours, minutes, time_h_m
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(id) DO UPDATE SET
                ticket_id=EXCLUDED.ticket_id,
                ticket_article_id=EXCLUDED.ticket_article_id,
                type_id=EXCLUDED.type_id,
                created_by_id=EXCLUDED.created_by_id,
                created_at=EXCLUDED.created_at,
                user_name=EXCLUDED.user_name,
                time_unit=EXCLUDED.time_unit,
                time_hours=EXCLUDED.time_hours,
                hours=EXCLUDED.hours,
                minutes=EXCLUDED.minutes,
                time_h_m=EXCLUDED.time_h_m
        """, tuple(row[["id","ticket_id","ticket_article_id","type_id",
                        "created_by_id","created_at","user_name",
                        "time_unit","time_hours","hours","minutes","time_h_m"]]))
    conn.commit()

# ---------------------------
# TAULA SUMMARY (PIVOT DiNÁMIC)
# ---------------------------
def upsert_ticket_activity_postgres(conn, df_tickets, df_time, type_map):
    df_time["type_name"] = df_time["type_id"].map(type_map)
    df_time["type_name"] = df_time["type_name"].apply(clean_column)

    df_activity = df_time.groupby(["ticket_id","type_name"])["time_unit"].sum().reset_index()
    df_activity["time_h_m"] = (df_activity["time_unit"]*0.25)\
        .apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    df_activity = df_activity.merge(
        df_tickets[["id","number","title","customer_name","organization_name","owner_name","state_name"]],
        left_on="ticket_id", right_on="id", how="left"
    )

    cursor = conn.cursor()
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS ticket_activity_summary (
        ticket_id INTEGER,
        type_name TEXT,
        time_h_m TEXT,
        number TEXT,
        title TEXT,
        customer_name TEXT,
        organization_name TEXT,
        owner_name TEXT,
        state_name TEXT,
        PRIMARY KEY(ticket_id, type_name)
    )
    """)
    conn.commit()

    for _, row in df_activity.iterrows():
        cursor.execute("""
            INSERT INTO ticket_activity_summary (
                ticket_id, type_name, time_h_m,
                number, title, customer_name, organization_name, owner_name, state_name
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT(ticket_id, type_name) DO UPDATE SET
                time_h_m=EXCLUDED.time_h_m
        """, (
            row["ticket_id"], row["type_name"], row["time_h_m"],
            row["number"], row["title"], row["customer_name"],
            row["organization_name"], row["owner_name"], row["state_name"]
        ))
    conn.commit()

# ---------------------------
# PUJADA AMB DESGRANATJE COMPLET
# ---------------------------
def upsert_ticket_summary_postgres(conn, df_tickets, df_time, type_map):
    df_time["type_name"] = df_time["type_id"].map(type_map)
    df_time["type_name"] = df_time["type_name"].apply(clean_column)

    df_total = df_time.groupby("ticket_id")["time_unit"].sum().reset_index()
    df_total["total_time"] = (df_total["time_unit"]*0.25).apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    df_pivot = df_time.pivot_table(
        index="ticket_id",
        columns="type_name",
        values="time_unit",
        aggfunc="sum",
        fill_value=0
    ).reset_index()

    for col in df_pivot.columns:
        if col != "ticket_id":
            df_pivot[col] = (df_pivot[col]*0.25).apply(lambda x: f"{int(x)}h {int((x-int(x))*60)}m")

    df_final = df_total.merge(df_pivot, on="ticket_id", how="left")
    df_final = df_final.merge(
        df_tickets[["id","number","title","customer_name","organization_name","owner_name","state_name"]],
        left_on="ticket_id", right_on="id", how="left"
    )

    cursor = conn.cursor()
    base_cols = ["ticket_id","number","title","customer_name","organization_name","owner_name","state_name","total_time"]
    dynamic_cols = [c for c in df_final.columns if c not in base_cols+["id","time_unit"]]

    all_cols = base_cols + dynamic_cols
    col_defs = []
    for c in all_cols:
        col_defs.append(f'"{c}" TEXT')
    cursor.execute(f"""
        CREATE TABLE IF NOT EXISTS ticket_summary ({", ".join(col_defs)})
    """)
    conn.commit()

    # Insert/Update
    for _, row in df_final.iterrows():
        values = [row.get(c, "0h 0m") for c in all_cols]
        placeholders = ",".join(["%s"]*len(all_cols))
        update = ",".join([f'"{c}"=EXCLUDED."{c}"' for c in all_cols if c!="ticket_id"])
        cursor.execute(f"""
            INSERT INTO ticket_summary ({",".join([f'"{c}"' for c in all_cols])})
            VALUES ({placeholders})
            ON CONFLICT(ticket_id) DO UPDATE SET {update}
        """, values)
    conn.commit()

# ---------------------------
# CARREGA FINAL DE LES DADES
# ---------------------------
def load_all_postgres(df_tickets, df_time, conn_params, type_map=None):
    if type_map is None:
        type_map = {}
    conn = psycopg2.connect(**conn_params)
    upsert_tickets_postgres(conn, df_tickets)
    upsert_time_entries_postgres(conn, df_time)
    upsert_ticket_activity_postgres(conn, df_tickets, df_time, type_map)
    upsert_ticket_summary_postgres(conn, df_tickets, df_time, type_map)
    conn.close()
    print("ETL incremental PostgreSQL completo")