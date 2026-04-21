import requests
import pandas as pd
import sqlite3
import logging
from datetime import datetime
from tenacity import retry, stop_after_attempt, wait_exponential
from logging.handlers import RotatingFileHandler


def setup_logging():
    handler = RotatingFileHandler(
        'etl_pipeline.log', maxBytes=1_000_000, backupCount=3
    )

    logging.basicConfig(
        level=logging.INFO,
        handlers=[handler],
        format='%(asctime)s - %(levelname)s - %(message)s'
    )


@retry(stop=stop_after_attempt(3), wait=wait_exponential())
def extract(existing_emails=None):
    url = "https://randomuser.me/api/?results=20"
    response = requests.get(url)
    response.raise_for_status()

    data = response.json()['results']
    df = pd.json_normalize(data)

    if existing_emails:
        df = df[~df['email'].isin(existing_emails)]

    return df


def transform(df):
    if df.empty:
        return df

    df['first_name'] = df['name.first']
    df['last_name'] = df['name.last']
    df['age'] = df['dob.age']
    df['dob_date'] = df['dob.date']
    df['nationality'] = df['nat']

    def age_group(age):
        if age < 18:
            return 'Child'
        elif age <= 30:
            return 'Young Adult'
        elif age <= 60:
            return 'Adult'
        else:
            return 'Senior'

    df['age_group'] = df['age'].apply(age_group)
    df['email_domain'] = df['email'].str.split('@').str[1]
    df['loaded_at'] = datetime.utcnow().isoformat()

    df = df.drop_duplicates(subset=['email'])
    df = df.dropna(subset=['email'])

    return df[['email', 'gender', 'first_name', 'last_name',
               'nationality', 'age', 'age_group',
               'email_domain', 'dob_date', 'loaded_at']]


def load(df, db_path='users.db'):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        email TEXT PRIMARY KEY,
        gender TEXT,
        first_name TEXT,
        last_name TEXT,
        nationality TEXT,
        age INTEGER,
        age_group TEXT,
        email_domain TEXT,
        dob_date TEXT,
        loaded_at TEXT
    )
    """)

    rows = df.values.tolist()

    cursor.executemany("""
    INSERT OR IGNORE INTO users VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)

    conn.commit()
    inserted = cursor.rowcount
    conn.close()

    return inserted


def get_last_email(db_path='users.db'):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS etl_control (
        key TEXT PRIMARY KEY,
        value TEXT
    )
    """)

    cursor.execute("SELECT value FROM etl_control WHERE key='last_email'")
    result = cursor.fetchone()

    conn.close()
    return result[0] if result else None


def update_last_email(last_email, db_path='users.db'):
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    cursor.execute("""
    INSERT OR REPLACE INTO etl_control (key, value)
    VALUES ('last_email', ?)
    """, (last_email,))

    conn.commit()
    conn.close()


def run_etl():
    setup_logging()

    try:
        last_email = get_last_email()

        existing_emails = set()  # can be improved

        df = extract(existing_emails)
        logging.info(f"Extracted {len(df)} rows")

        df = transform(df)
        logging.info(f"Transformed {len(df)} rows")

        loaded = load(df)
        logging.info(f"Loaded {loaded} rows")

        if not df.empty:
            update_last_email(max(df['email']))

    except Exception as e:
        with open("alert.log", "a") as f:
            f.write(str(e) + "\n")
        raise


if __name__ == "__main__":
    run_etl()