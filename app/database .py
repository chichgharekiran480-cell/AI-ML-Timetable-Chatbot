
import sqlite3
import csv
from pathlib import Path

# Project root directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Default database location
DEFAULT_DB = PROJECT_ROOT / "database" / "timetable.db"


# Connect to SQLite database
def get_connection(db_path=None):

    if db_path:
        db_path = Path(db_path)
    else:
        db_path = DEFAULT_DB

    # Create database folder if it does not exist
    db_path.parent.mkdir(parents=True, exist_ok=True)

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row

    return con


# Initialize timetable database
def init_db(db_path=None):

    con = get_connection(db_path)

    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS timetable (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                faculty TEXT,
                subject TEXT,
                course TEXT,
                semester TEXT,
                section TEXT,
                day TEXT,
                start_time TEXT,
                end_time TEXT,
                room TEXT,
                session_type TEXT
            )
        """)

        con.commit()

    finally:
        con.close()


# Import timetable data from CSV
def import_csv(csv_path=None, db_path=None):

    if csv_path is None:
        csv_path = PROJECT_ROOT / "data" / "timetable.csv"

    columns = [
        "faculty", "subject", "course", "semester", "section",
        "day", "start_time", "end_time", "room", "session_type"
    ]

    with open(csv_path, "r", newline="", encoding="utf-8-sig") as file:

        reader = csv.DictReader(line for line in file if line.strip())

        if reader.fieldnames is None or not all(
            col in reader.fieldnames for col in columns
        ):
            raise ValueError("CSV file columns are incorrect!")

        rows = [
            tuple((row.get(col) or "").strip() for col in columns)
            for row in reader
        ]

    # Create table before importing data
    init_db(db_path)

    con = get_connection(db_path)

    try:
        con.execute("DELETE FROM timetable")

        con.executemany("""
            INSERT INTO timetable (
                faculty, subject, course, semester, section,
                day, start_time, end_time, room, session_type
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, rows)

        con.commit()

    finally:
        con.close()

    return len(rows)


# Get distinct values from a column
def get_distinct_values(column, db_path=None):

    allowed_columns = [
        "faculty", "subject", "course", "semester",
        "section", "day", "room", "session_type"
    ]

    if column not in allowed_columns:
        raise ValueError(f"Invalid column: {column}")

    con = get_connection(db_path)

    try:
        rows = con.execute(
            f"""
            SELECT DISTINCT {column}
            FROM timetable
            WHERE {column} IS NOT NULL
            AND TRIM({column}) != ''
            ORDER BY {column}
            """
        ).fetchall()

        return [row[0] for row in rows]

    finally:
        con.close()


# Search timetable using filters
def search_timetable(filters, db_path=None):

    allowed_filters = [
        "faculty", "subject", "course", "semester",
        "section", "day", "room", "session_type"
    ]

    query = "SELECT * FROM timetable WHERE 1=1"
    params = []

    for column, value in (filters or {}).items():

        if column not in allowed_filters:
            raise ValueError(f"Invalid filter: {column}")

        if value is not None and str(value).strip():
            query += f" AND LOWER({column}) = LOWER(?)"
            params.append(str(value).strip())

    query += " ORDER BY day, start_time"

    con = get_connection(db_path)

    try:
        rows = con.execute(query, params).fetchall()
        return [dict(row) for row in rows]

    finally:
        con.close()
