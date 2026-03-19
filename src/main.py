# main.py - ETL per Zammad
import pandas as pd
import os

from extract import get_tickets, get_users, get_organizations, get_status,get_time_accountings, get_time_accounting_types
from transform import transform_time_entries
from load_sqlite import load_all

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

# Associem empresa a cada ticket
df_tickets = pd.DataFrame(tickets)[["id", "number", "title", "customer_id", "organization_id",
                                   "owner_id", "time_unit", "created_at", "close_at", "state_id"]]

# Mapear noms
df_tickets["customer_name"] = df_tickets["customer_id"].map(users)
df_tickets["organization_name"] = df_tickets["organization_id"].map(organizations)
df_tickets["owner_name"] = df_tickets["owner_id"].map(users)
df_tickets["state_name"] = df_tickets["state_id"].map(status)

# ---------------------------
# CARREGA A BBDD
# ---------------------------
os.makedirs('data', exist_ok=True)
db_path = os.path.join('data', 'etl.db')

load_all(
    df_tickets=df_tickets,
    df_time=df_time,
    users_map=users,        # ya es {id: name}
    org_map=organizations,   # ya es {id: name}
    state_map=status,        # ya es {id: name}
    type_map=type_map,       # opcional, puede ser {}
    db_path=db_path
)