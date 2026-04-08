#!/bin/bash

echo "Starting Zammad ETL..."

python src/main.py

echo "First execution completed. Starting cron..."
cron && tail -f /var/log/cron.log