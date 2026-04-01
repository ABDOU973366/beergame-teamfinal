
from contextlib import contextmanager
import os
import streamlit as st
from psycopg2 import pool


def get_database_url():
    """
    Reads DATABASE_URL from Streamlit secrets first,
    then from environment variables.
    """
    try:
        if "DATABASE_URL" in st.secrets:
            return st.secrets["DATABASE_URL"]
    except Exception:
        pass

    db_url = os.environ.get("DATABASE_URL")
    if db_url:
        return db_url

    raise RuntimeError("DATABASE_URL not found.")


@st.cache_resource
def get_db_pool():
    """
    Creates one shared PostgreSQL connection pool for the app.
    """
    return pool.SimpleConnectionPool(
        minconn=1,
        maxconn=10,
        dsn=get_database_url()
    )


def get_conn():
    return get_db_pool().getconn()


def release_conn(conn):
    get_db_pool().putconn(conn)


@contextmanager
def db_cursor(commit=False):
    """
    Context manager for database access.
    """
    conn = get_conn()
    cur = conn.cursor()
    try:
        yield conn, cur
        if commit:
            conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        release_conn(conn)


def create_tables():
    """
    Creates all required tables for the Beer Game project.
    Also upgrades older schemas when needed.
    """
    with db_cursor(commit=True) as (_, cur):
        cur.execute("""
            CREATE TABLE IF NOT EXISTS rooms (
                room_id TEXT PRIMARY KEY,
                round_num INTEGER NOT NULL DEFAULT 1,
                customer INTEGER NOT NULL DEFAULT 0,
                processing INTEGER NOT NULL DEFAULT 0,
                is_initialized INTEGER NOT NULL DEFAULT 0
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS players (
                room_id TEXT NOT NULL,
                role TEXT NOT NULL,
                name TEXT NOT NULL,
                start_inventory INTEGER,
                PRIMARY KEY (room_id, role)
            )
        """)

        cur.execute("""
            ALTER TABLE players
            ADD COLUMN IF NOT EXISTS inventory INTEGER NOT NULL DEFAULT 0
        """)

        cur.execute("""
            ALTER TABLE players
            ADD COLUMN IF NOT EXISTS backlog INTEGER NOT NULL DEFAULT 0
        """)

        cur.execute("""
            ALTER TABLE players
            ADD COLUMN IF NOT EXISTS cost DOUBLE PRECISION NOT NULL DEFAULT 0
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS orders (
                room_id TEXT NOT NULL,
                round_num INTEGER NOT NULL,
                role TEXT NOT NULL,
                qty INTEGER NOT NULL,
                PRIMARY KEY (room_id, round_num, role)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS shipments (
                id SERIAL PRIMARY KEY,
                room_id TEXT NOT NULL,
                target_role TEXT NOT NULL,
                qty INTEGER NOT NULL,
                arrival_time DOUBLE PRECISION NOT NULL
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS visible_orders (
                room_id TEXT NOT NULL,
                round_num INTEGER NOT NULL,
                role TEXT NOT NULL,
                qty INTEGER,
                PRIMARY KEY (room_id, round_num, role)
            )
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS history (
                room_id TEXT NOT NULL,
                round_num INTEGER NOT NULL,
                role TEXT NOT NULL,
                inventory INTEGER NOT NULL,
                backlog INTEGER NOT NULL,
                cost DOUBLE PRECISION NOT NULL,
                PRIMARY KEY (room_id, round_num, role)
            )
        """)


def test_db_connection():
    """
    Tests whether the database is reachable.
    """
    try:
        with db_cursor() as (_, cur):
            cur.execute("SELECT 1;")
            cur.fetchone()
        return True, "Database connection successful."
    except Exception as e:
        return False, f"Database connection failed: {e}"