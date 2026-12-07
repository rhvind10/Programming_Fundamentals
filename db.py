import sqlite3
from datetime import date
from models import Duty, Roulette

DB_NAME = "mentor_roulette.db"

def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    with get_connection() as conn:
        cursor = conn.cursor()

        # Creates the duties and roulettes tables if they do not exist.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS duties (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT UNIQUE NOT NULL,
            duty_type TEXT NOT NULL,
            expansion TEXT NOT NULL
            );
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS roulettes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                duty_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                completion_status INTEGER NOT NULL DEFAULT 0 CHECK (completion_status IN (0, 1)),
                notes TEXT,
                FOREIGN KEY (duty_id) REFERENCES duties(id)
            );
        """)

        conn.commit()
        

def load_duty_data():
    # Pulls all duties and associated roulette data
    init_db()
    duty_list = []

    with get_connection() as conn:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT *
            FROM duties;
        """)
        duty_rows = cursor.fetchall()

        for row in duty_rows:
            db_id, title, duty_type, expansion = row

            cursor.execute("""
                SELECT id, date, completion_status, notes
                FROM roulettes
                WHERE duty_id=?;
            """, (db_id,))

            roulette_rows = cursor.fetchall()

            # Create Roulette list
            roulette_list = []

            for roulette_row in roulette_rows:
                roulette_id, roulette_date, completion_status, notes = roulette_row

                roulette = Roulette(
                    duty_id=db_id,
                    date=date.fromisoformat(roulette_date),
                    completion_status=bool(completion_status),
                    notes=notes,
                    db_id=roulette_id
                )

                roulette_list.append(roulette)

            # Create Duty object with associated roulettes
            duty = Duty(
                title=title,
                duty_type=duty_type,
                expansion=expansion,
                roulettes=roulette_list,
                db_id=db_id
            )

            duty_list.append(duty)

    return duty_list
    

def save_duty_data(duty_list):
    # Save and update duties and roulettes in the database
    init_db()
    with get_connection() as conn:
        cursor = conn.cursor()

        for duty in duty_list:
            if duty.db_id is None:
                # Add new duty
                cursor.execute("""
                    INSERT INTO duties
                    (title, duty_type, expansion) VALUES (?, ?, ?);
                    """, (duty.title, duty.duty_type, duty.expansion))

                duty.db_id = cursor.lastrowid
            else:
                # Modify an existing duty
                cursor.execute("""
                    UPDATE duties
                    SET title=?, duty_type=?, expansion=?
                    WHERE id=?;
                """, (duty.title, duty.duty_type, duty.expansion, duty.db_id))

            # Sync roulette data (clear exisitng then re-insert)
            cursor.execute("""
                DELETE FROM roulettes
                WHERE duty_id=?;
                """, (duty.db_id,))

            for roulette in duty.roulettes:
                cursor.execute("""
                    INSERT INTO roulettes
                    (duty_id, date, completion_status, notes) VALUES (?, ?, ?, ?);
                """, (duty.db_id, roulette.date.isoformat(), roulette.completion_status, roulette.notes))

                roulette.db_id = cursor.lastrowid

        conn.commit()
            

































            







            
