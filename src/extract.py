#Extraction of data from Zammad API, including pagination handling and specific endpoints 
import os
import logging
import requests
import pandas as pd
from dotenv import load_dotenv

# ---------------------------
# Verification and connection to the application using TOKEN
# ---------------------------
load_dotenv()

ZAMMAD_TOKEN = os.getenv("ZAMMAD_TOKEN")
ZAMMAD_URL = os.getenv("ZAMMAD_URL") 

HEADERS = {
    "Authorization": f"Token token={ZAMMAD_TOKEN}",
    "Content-Type": "application/json",
}

# ---------------------------
# Pagination for endpoints, as Zammad has pagination and we don't want to lose information.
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
            print(f"Error in {endpoint}:", response.status_code, response.text)
            break

        data = response.json()

        if not data:
            break

        data_all.extend(data)
        page += 1

    return data_all
# ---------------------------
# Extraction of tickets
# ---------------------------
def get_tickets():
    return fetch_paginated("tickets")

# ---------------------------
# Extraction of users (Agents + Customers)
# ---------------------------
def get_users():
    users = fetch_paginated("users")

    return {
        u["id"]: f"{u.get('firstname', '')} {u.get('lastname', '')}".strip()
        for u in users
    }

# ---------------------------
# Extraction of organizations (Name)
# ---------------------------
def get_organizations():
    organizations = fetch_paginated("organizations")

    return {
        o["id"]: f"{o.get('name', '')}".strip()
        for o in organizations
    }

# ---------------------------
# Extraction of ticket states (Open, Closed, etc...)
# ---------------------------
def get_status():
    status = fetch_paginated("ticket_states")

    return {
        s["id"]: f"{s.get('name', '')}".strip()
        for s in status
    }

# ---------------------------
# Extraction of ticket articles (Time, Activity... etc)
# ---------------------------
def get_ticket_articles():
    return fetch_paginated("ticket_articles")

def get_time_accountings():
    return fetch_paginated("time_accountings")

# ---------------------------
# Extraction of activities
# ---------------------------
def get_time_accounting_types():
    types = fetch_paginated("time_accounting/types")
    return {t["id"]: t["name"] for t in types}

# ---------------------------
# Extraction of the real change history per ticket
# ---------------------------
def get_ticket_history(ticket_id):
    response = requests.get(
        url=f"{ZAMMAD_URL}/ticket_history/{ticket_id}",
        headers=HEADERS
    )
    if response.status_code != 200:
        logging.warning(f"Could not obtain history for ticket {ticket_id}: {response.status_code}")
        return []
    data = response.json()
    return data.get("history", [])  # the key is actually 'history'


def get_all_ticket_histories(ticket_ids):
    all_history = []
    for ticket_id in ticket_ids:
        history = get_ticket_history(ticket_id)
        for entry in history:
            entry["ticket_id"] = ticket_id  # the ticket_id is already there, but we ensure it
        all_history.extend(history)
    logging.info(f"History obtained: {len(all_history)} events from {len(ticket_ids)} tickets")
    return all_history