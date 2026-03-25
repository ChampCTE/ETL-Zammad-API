#Extració de les dades de Zammad
import os
import requests
import pandas as pd
from dotenv import load_dotenv

# ---------------------------
#Verificació i connexió a la apliació desde TOKEN
# ---------------------------
load_dotenv()

ZAMMAD_TOKEN = os.getenv("ZAMMAD_TOKEN")
ZAMMAD_URL = os.getenv("ZAMMAD_URL") 

HEADERS = {
    "Authorization": f"Token token={ZAMMAD_TOKEN}",
    "Content-Type": "application/json",
}

# ---------------------------
#Paginació dels enpoints, ja que Zammad te paginació i no volem perdre informació.
# ---------------------------
def fetch_paginated(endpoint):
    data_all = []
    page = 1

    while True:
        response = requests.get(
            url = f"{ZAMMAD_URL}/{endpoint}?page={page}&per_page=100&sort_by=created_at&order=desc",
            headers=HEADERS
        )

        if response.status_code != 200:
            print(f"Error en {endpoint}:", response.status_code, response.text)
            break

        data = response.json()

        if not data:
            break

        data_all.extend(data)
        page += 1

    return data_all
# ---------------------------
#Extracció dels Tickcets
# ---------------------------
def get_tickets():
    return fetch_paginated("tickets")

# ---------------------------
#Extracció Usuarios (Agets + Empreses)
# ---------------------------
def get_users():
    users = fetch_paginated("users")

    return {
        u["id"]: f"{u.get('firstname', '')} {u.get('lastname', '')}".strip()
        for u in users
    }

# ---------------------------
#Extracció Empreses (Nom)
# ---------------------------
def get_organizations():
    organizations = fetch_paginated("organizations")

    return {
        o["id"]: f"{o.get('name', '')}".strip()
        for o in organizations
    }

# ---------------------------
#Extracció dels Estas dels Tickets (Open, Closed, etc...)
# ---------------------------
def get_status():
    status = fetch_paginated("ticket_states")

    return {
        s["id"]: f"{s.get('name', '')}".strip()
        for s in status
    }

# ---------------------------
#Extracció de articles ddels Tickets (Temps, Activitat... etc)
# ---------------------------
def get_ticket_articles():
    return fetch_paginated("ticket_articles")

def get_time_accountings():
    return fetch_paginated("time_accountings")

# ---------------------------
#Extracció de Activiats
# ---------------------------
def get_time_accounting_types():
    types = fetch_paginated("time_accounting/types")
    return {t["id"]: t["name"] for t in types}