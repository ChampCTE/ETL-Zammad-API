#!/bin/bash

echo "Iniciant ETL Zammad..."

python src/main.py

echo "Primera execució completada. Iniciant cron..."
cron && tail -f /var/log/cron.log