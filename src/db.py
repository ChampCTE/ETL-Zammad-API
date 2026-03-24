import os

# ---------------------------
# BBDD
# ---------------------------
def get_database_url():
    db_type = os.getenv("DB_TYPE", "sqlite")

    if db_type == "postgres":
        return (
            f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@"
            f"{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/"
            f"{os.getenv('DB_NAME')}"
        )
    
    else:
        return f"sqlite:///{os.getenv('SQLITE_PATH', 'data/etl.db')}"