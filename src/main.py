# main.py - ETL per Zammad
import pandas as pd
import os
import logging

from extract import get_tickets, get_users, get_organizations, get_status,get_time_accountings, get_time_accounting_types, get_ticket_articles
from transform import transform_time_entries, transform_ticket_history_from_articles, transform_ticket_state_history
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
    articles = get_ticket_articles()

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

    df_event_history = transform_ticket_history_from_articles(articles)
    df_state_history = transform_ticket_state_history(df_tickets)

    #Amb limitacións per evitar problemes.
    df_event_history = df_event_history.head(100)
    df_state_history = df_state_history.head(100)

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
        df_tickets,
        df_time,
        df_event_history,
        df_state_history,
        users,
        organizations,
        status,
        type_map,
        conn_params
    )

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)

    try:
        main()
    except Exception as e:
        logging.error(f"Error en ETL: {e}")
        raise