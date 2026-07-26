import os
import sqlite3
import pandas as pd
from typing import Optional

DEFAULT_DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "database", "cold_storage.db")

def get_db_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """
    Establishes and returns a connection to the SQLite database.
    Creates parent directories if they do not exist.
    """
    db_dir = os.path.dirname(db_path)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)
    return sqlite3.connect(db_path, timeout=20.0)

def init_db(db_path: str = DEFAULT_DB_PATH) -> None:
    """
    Initializes the database schema. Creates the temperature_logs table if it does not exist.
    """
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS temperature_logs (
            reading_id TEXT PRIMARY KEY,
            chamber_id TEXT NOT NULL,
            temperature_c REAL,
            door_state TEXT NOT NULL,
            alarm_flag INTEGER NOT NULL,
            recorded_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

def upsert_readings(df: pd.DataFrame, db_path: str = DEFAULT_DB_PATH) -> int:
    """
    Inserts or updates (UPSERT) rows from a pandas DataFrame into the temperature_logs table.
    Returns the number of rows inserted/updated.
    """
    if df.empty:
        return 0
        
    conn = get_db_connection(db_path)
    cursor = conn.cursor()
    
    # SQLite INSERT OR REPLACE works as an UPSERT when reading_id is PRIMARY KEY
    query = """
        INSERT OR REPLACE INTO temperature_logs (
            reading_id, chamber_id, temperature_c, door_state, alarm_flag, recorded_at
        ) VALUES (?, ?, ?, ?, ?, ?)
    """
    
    # Convert dataframe rows to tuples, handling NaN/None values cleanly
    records = []
    for _, row in df.iterrows():
        # Handle nan values for temperature
        temp = None if pd.isna(row['temperature_c']) else float(row['temperature_c'])
        records.append((
            str(row['reading_id']),
            str(row['chamber_id']),
            temp,
            str(row['door_state']),
            int(row['alarm_flag']),
            str(row['recorded_at'])
        ))
        
    cursor.executemany(query, records)
    conn.commit()
    inserted_count = len(records)
    conn.close()
    return inserted_count
