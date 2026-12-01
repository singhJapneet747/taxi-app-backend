import os
import subprocess
import sys
from sqlalchemy.engine import make_url

import psycopg
from app.core.config import settings
from app.db.seed import seed_database


def get_db_connection_params():
    """Extract host, port, user, password, and database name from DATABASE_URL using SQLAlchemy make_url."""
    url = make_url(settings.DATABASE_URL)
    return {
        "user": url.username or "postgres",
        "password": url.password or "",
        "host": url.host or "127.0.0.1",
        "port": url.port or 5432,
        "dbname": url.database or "taxi_app",
    }



def ensure_database_exists():
    """Connect to default 'postgres' database and create the target database if missing."""
    params = get_db_connection_params()
    target_db = params["dbname"]

    print(f"Connecting to PostgreSQL server at {params['host']}:{params['port']}...")
    try:
        # Connect to maintenance database 'postgres' with autocommit for DDL
        conn = psycopg.connect(
            host=params["host"],
            port=params["port"],
            user=params["user"],
            password=params["password"],
            dbname="postgres",
            autocommit=True,
        )
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s;", (target_db,))
            exists = cur.fetchone()
            if not exists:
                print(f"Database '{target_db}' does not exist. Creating database...")
                cur.execute(f'CREATE DATABASE "{target_db}";')
                print(f"✓ Database '{target_db}' created successfully.")
            else:
                print(f"✓ Database '{target_db}' already exists.")
        conn.close()
    except Exception as e:
        print(f"Error checking/creating PostgreSQL database: {e}")
        sys.exit(1)


def run_migrations():
    """Run Alembic migrations to apply all tables and schema up to head."""
    print("Running Alembic migrations (alembic upgrade head)...")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            capture_output=True,
            text=True,
            check=True,
        )
        print(result.stdout)
        print("✓ Database tables and migrations are up to date.")
    except subprocess.CalledProcessError as e:
        print(f"Migration failed:\n{e.stderr}")
        sys.exit(1)


def main():
    print("=" * 65)
    print("POSTGRESQL INITIALIZATION & SEEDER TOOL")
    print("=" * 65)
    ensure_database_exists()
    run_migrations()
    seed_database()


if __name__ == "__main__":
    main()
