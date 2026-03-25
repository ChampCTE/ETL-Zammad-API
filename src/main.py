# main.py - ETL per Zammad
import pandas as pd
import os
import logging

from extract import get_tickets, get_users, get_organizations, get_status,get_time_accountings, get_time_accounting_types
from transform import transform_time_entries
from load_postgre import load_all_postgres
from dotenv import load_dotenv


def main():
    load_dotenv()

    # ---------------------------
    # EXTRACCIÓ
    # ---------------------------
    tickets = get_tickets()
    users = get_users()
    organizations = get_organizations()
    status = get_status()
    time_entries = get_time_accountings()
    type_map = get_time_accounting_types()

    # ---------------------------
    # TRANSFORMACIÓ
    # ---------------------------
    df_time = transform_time_entries(time_entries, users)

    df_tickets = pd.DataFrame(tickets)[[
        "id", "number", "title", "customer_id", "organization_id",
        "owner_id", "time_unit", "created_at", "close_at", "state_id"
    ]]

    df_tickets["customer_name"] = df_tickets["customer_id"].map(users)
    df_tickets["organization_name"] = df_tickets["organization_id"].map(organizations)
    df_tickets["owner_name"] = df_tickets["owner_id"].map(users)
    df_tickets["state_name"] = df_tickets["state_id"].map(status)

    # ---------------------------
    # CONNEXIÓ
    # ---------------------------
    conn_params = {
        "host": os.getenv("DB_HOST"),
        "port": os.getenv("DB_PORT"),
        "dbname": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD")
    }

    load_all_postgres(
        df_tickets=df_tickets,
        df_time=df_time,
        users_map=users,
        org_map=organizations,
        state_map=status,
        type_map=type_map,
        conn_params=conn_params
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    try:
        main()
    except Exception as e:
        logging.error(f"Error en ETL: {e}")
        raise