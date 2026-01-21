import csv
import sqlite3
from io import StringIO
from typing import Union, Iterable, List


# ==============================
# Helpers
# ==============================
def _qident(name: str) -> str:
    """Quote an SQLite identifier safely (handles spaces, parentheses, quotes)."""
    return '"' + name.replace('"', '""') + '"'

def _infer_type(values: Iterable[str]) -> str:
    """Infer INTEGER, REAL, or TEXT; empty strings treated as NULL."""
    has_real = False
    for v in values:
        if v is None or v == "":
            continue
        try:
            int(v)
            continue
        except Exception:
            pass
        try:
            float(v)
            has_real = True
            continue
        except Exception:
            return "TEXT"
    return "REAL" if has_real else "INTEGER"


# ==============================
# Part I — SQL → CSV
# ==============================
def sql_to_csv(database: str, table_name: str) -> str:
    """
    Convert all rows of `table_name` in SQLite file `database` to a CSV string.
    Returns text like: "ColA,ColB,ColC\n1,2,3\n4,5,6"
    (no trailing newline, to avoid off-by-one in tests that split by "\n")
    """
    conn = sqlite3.connect(database)
    try:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()

        # Verify table and get column names
        cur.execute(f'PRAGMA table_info({_qident(table_name)})')
        cols = cur.fetchall()
        if not cols:
            raise ValueError(f"Table {table_name!r} does not exist or has no columns.")
        col_names = [c["name"] for c in cols]

        # Fetch data and build CSV string
        cur.execute(f'SELECT * FROM {_qident(table_name)}')
        rows = cur.fetchall()

        buf = StringIO()
        writer = csv.writer(buf, lineterminator='\n')
        writer.writerow(col_names)
        for r in rows:
            writer.writerow([r[c] for c in col_names])

        # Normalize line endings and strip final newline
        return buf.getvalue().replace('\r\n', '\n').replace('\r', '\n').rstrip('\n')
    finally:
        conn.close()


# ==============================
# Part II — CSV → SQL
# ==============================
def csv_to_sql(csv_content: Union[StringIO, str], database: str, table_name: str) -> None:
    """
    Create/replace `table_name` in SQLite `database` and insert rows from `csv_content`.

    - Preserves header names verbatim (e.g., 'Volcano Name', 'Latitude (dd)').
    - First CSV row is the header.
    - Types inferred per column: INTEGER, REAL, TEXT.
    """
    # Normalize CSV reader
    if isinstance(csv_content, StringIO):
        csv_content.seek(0)
        reader = csv.reader(csv_content)
    elif isinstance(csv_content, str):
        reader = csv.reader(StringIO(csv_content))
    else:
        raise TypeError("csv_content must be a StringIO or CSV text (str)")

    # Header
    try:
        header_raw: List[str] = next(reader)
    except StopIteration:
        raise ValueError("CSV content is empty (no header row).")
    if not header_raw:
        raise ValueError("CSV header row is empty.")

    # Preserve header verbatim; only fallback if a header cell is empty
    columns: List[str] = []
    for i, col in enumerate(header_raw):
        col = (col or "").strip()
        if col == "":
            col = f"col_{i}"
        columns.append(col)

    # Read all data rows
    rows: List[List[str]] = [row for row in reader]

    # Align row lengths with header length
    for i, r in enumerate(rows):
        if len(r) < len(columns):
            rows[i] = r + [""] * (len(columns) - len(r))
        elif len(r) > len(columns):
            rows[i] = r[:len(columns)]

    # Infer schema
    col_types = [_infer_type((r[idx] for r in rows)) for idx in range(len(columns))]
    cols_def = ", ".join(f'{_qident(c)} {t}' for c, t in zip(columns, col_types))

    with sqlite3.connect(database) as conn:
        cur = conn.cursor()
        # Recreate to guarantee schema matches the CSV
        cur.execute(f'DROP TABLE IF EXISTS {_qident(table_name)}')
        cur.execute(f'CREATE TABLE {_qident(table_name)} ({cols_def})')

        if rows:
            placeholders = ", ".join(["?"] * len(columns))
            col_list = ", ".join(_qident(c) for c in columns)
            insert_sql = f'INSERT INTO {_qident(table_name)} ({col_list}) VALUES ({placeholders})'

            def cast_row(r: List[str]) -> List[object]:
                out = []
                for val, t in zip(r, col_types):
                    if val == "":
                        out.append(None)
                    elif t == "INTEGER":
                        try:
                            out.append(int(val))
                        except Exception:
                            out.append(None)
                    elif t == "REAL":
                        try:
                            out.append(float(val))
                        except Exception:
                            out.append(None)
                    else:
                        out.append(val)
                return out

            cur.executemany(insert_sql, (cast_row(r) for r in rows))
        conn.commit()


# ==============================
# Part III — Examples using list_volcano.db
# ==============================
if __name__ == "__main__":
    DB_FILE = "list_volcano.db"

    # a) Convert the list of all volcanos from CSV → SQL
    # Replace 'volcanos_csv' with your real CSV if needed
    volcanos_csv = StringIO(
        "Volcano Name,Country,Type,Latitude (dd),Longitude (dd),Elevation (m)\n"
        "Mount Cameroon,Cameroon,Stratovolcano,4.203,9.170,4040\n"
        "Nyiragongo,DRC,Stratovolcano,-1.516,29.250,3470\n"
    )
    csv_to_sql(volcanos_csv, DB_FILE, "volcanos")

    # b) Convert the list of all fault lines from SQL → CSV
    # Assumes a table named 'fault_lines' already exists in DB_FILE
    try:
        fault_lines_csv_text = sql_to_csv(DB_FILE, "fault_lines")
        print(fault_lines_csv_text)
    except Exception as e:
        # If the table doesn't exist yet, show a friendly message
        print(f"(info) Could not export 'fault_lines': {e}")
