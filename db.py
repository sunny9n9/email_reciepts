import os
import psycopg
from psycopg.rows import dict_row # row represented as dict, easy to use, instead of tuple

DATABASE_URL = os.getenv("DATABASE_URL")

def get_conn():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set")
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=10)

def init_db():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS emails (
                    id TEXT PRIMARY KEY,
                    sent_to TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    sent_by TEXT NOT NULL,
                    created_time TIMESTAMPTZ NOT NULL
                );
            """)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS open_events (
                    id SERIAL PRIMARY KEY,
                    email_id TEXT NOT NULL REFERENCES emails(id) ON DELETE CASCADE,
                    opened_time TIMESTAMPTZ NOT NULL,
                    source TEXT NOT NULL,
                    ip TEXT NOT NULL,
                    user_agent TEXT NOT NULL,
                    fetch_dest TEXT,
                    refferer TEXT,
                    self_fetch BOOLEAN NOT NULL DEFAULT FALSE
                );
            """)

def create_email(email_id, sent_to, subject, sent_by, created_time):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO emails (id, sent_to, subject, sent_by, created_time)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING *
                """,
                (email_id, sent_to, subject, sent_by, created_time),
            )
            return cur.fetchone() # insert doesn't return so returning *

# def check_if_exist(email_id):
#     with get_conn() as conn:
#         with conn.cursor() as cur:
#             cur.execute("SELECT 1 FROM emails WHERE id = %s", (email_id,)) # (email_id) is str, we need to send typle
#             if cur.fetchone() is None:
#                 return False
#     return True

def log_open(email_id, opened_time, source, ip, user_agent, fetch_dest, refferer, self_fetch=False):
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM emails WHERE id = %s", (email_id,))
            if cur.fetchone() is None:
                return
            
            cur.execute(
                """
                INSERT INTO open_events
                    (email_id, opened_time, source, ip, user_agent, fetch_dest, refferer, self_fetch)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (email_id, opened_time, source, ip, user_agent, fetch_dest, refferer, self_fetch),
            )


def list_emails():
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT * FROM emails ORDER BY created_time DESC")
            emails = cur.fetchall()
            cur.execute("SELECT * FROM open_events ORDER BY opened_time ASC")
            events = cur.fetchall()

    by_id = {e["id"]: {**e, "reciever_data": []} for e in emails}
    for ev in events:
        if ev["email_id"] in by_id:
            by_id[ev["email_id"]]["reciever_data"].append(ev)
    return by_id

