import os
import sqlite3
from datetime import date

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "tracker.db")

def get_conn():
    """Returns a connection to the SQLite database."""
    return sqlite3.connect(DB_PATH)

def init_db():
    """Initializes the database schema if it doesn't already exist."""
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS people (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                order_position INTEGER NOT NULL UNIQUE
            );
            CREATE TABLE IF NOT EXISTS refills (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER NOT NULL REFERENCES people(id),
                filled_on TEXT NOT NULL DEFAULT (date('now')),
                notes TEXT
            );
            CREATE TABLE IF NOT EXISTS skips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                person_id INTEGER NOT NULL REFERENCES people(id),
                skipped_on TEXT NOT NULL DEFAULT (date('now')),
                reason TEXT
            );
        """)
        conn.commit()

def get_total_events(cur):
    """Calculates total refills and skips to determine rotation."""
    refills = cur.execute("SELECT COUNT(*) FROM refills").fetchone()[0]
    skips = cur.execute("SELECT COUNT(*) FROM skips").fetchone()[0]
    return refills + skips

def get_current_turn() -> str:
    """Returns a string indicating whose turn it is next."""
    with get_conn() as conn:
        cur = conn.cursor()
        total = get_total_events(cur)
        next_pos = (total % 6) + 1
        
        row = cur.execute(
            "SELECT name FROM people WHERE order_position = ?", 
            (next_pos,)
        ).fetchone()
        
        if not row:
            return "❌ No flatmates found in the rotation. Please run seed.py."
        
        return f"It's {row[0]}'s turn (turn #{total + 1})"

def log_refill(name: str, notes: str = "", filled_on: str = None) -> str:
    """Logs a refill for the given flatmate name. Allows optional historical date (YYYY-MM-DD)."""
    with get_conn() as conn:
        cur = conn.cursor()
        # Find person (case-insensitive)
        person = cur.execute(
            "SELECT id, name, order_position FROM people WHERE LOWER(name) = LOWER(?)", 
            (name,)
        ).fetchone()
        
        if not person:
            return f"❌ '{name}' not found. Check the rotation list and try again."
        
        person_id, actual_name, pos = person
        
        # Determine the date
        today = filled_on if filled_on else date.today().isoformat()
        
        # Validation: check if it was actually their turn (only for today's refills)
        warning = ""
        if not filled_on:
            total = get_total_events(cur)
            expected_pos = (total % 6) + 1
            if pos != expected_pos:
                expected_person = cur.execute(
                    "SELECT name FROM people WHERE order_position = ?", 
                    (expected_pos,)
                ).fetchone()
                warning = f" (Note: It was actually {expected_person[0]}'s turn, but I've logged it for you anyway.)"
        
        # Duplicate guard: check if they already filled on this date
        already = cur.execute(
            "SELECT id FROM refills WHERE person_id = ? AND filled_on = ?", 
            (person_id, today)
        ).fetchone()
        if already:
            warning += f"\n⚠️ Warning: {actual_name} already logged a refill on {today}."

        # Insert refill
        cur.execute(
            "INSERT INTO refills (person_id, notes, filled_on) VALUES (?, ?, ?)",
            (person_id, notes, today)
        )
        conn.commit()
        
        # Get next up
        new_total = get_total_events(cur)
        next_up_pos = (new_total % 6) + 1
        next_up = cur.execute(
            "SELECT name FROM people WHERE order_position = ?", 
            (next_up_pos,)
        ).fetchone()
        
        return f"✅ Logged! {actual_name} filled the gas on {today}.{warning}\nNext up: {next_up[0]} (turn #{new_total + 1})"

def log_skip(name: str, reason: str = "") -> str:
    """Logs a skip for the given flatmate name, advancing the rotation."""
    with get_conn() as conn:
        cur = conn.cursor()
        person = cur.execute(
            "SELECT id, name FROM people WHERE LOWER(name) = LOWER(?)", 
            (name,)
        ).fetchone()
        
        if not person:
            return f"❌ '{name}' not found."
            
        cur.execute(
            "INSERT INTO skips (person_id, reason) VALUES (?, ?)",
            (person[0], reason)
        )
        conn.commit()
        
        total = get_total_events(cur)
        next_up_pos = (total % 6) + 1
        next_up = cur.execute(
            "SELECT name FROM people WHERE order_position = ?", 
            (next_up_pos,)
        ).fetchone()
        
        return f"✅ {person[1]}'s turn skipped. Next up: {next_up[0]} (turn #{total + 1})"

def swap_positions(name_a: str, name_b: str) -> str:
    """Swaps the rotation positions of two flatmates."""
    with get_conn() as conn:
        cur = conn.cursor()
        p1 = cur.execute("SELECT id, name, order_position FROM people WHERE LOWER(name) = LOWER(?)", (name_a,)).fetchone()
        p2 = cur.execute("SELECT id, name, order_position FROM people WHERE LOWER(name) = LOWER(?)", (name_b,)).fetchone()
        
        if not p1 or not p2:
            missing = name_a if not p1 else name_b
            return f"❌ '{missing}' not found."
            
        # Swap positions
        cur.execute("UPDATE people SET order_position = ? WHERE id = ?", (p2[2], p1[0]))
        cur.execute("UPDATE people SET order_position = ? WHERE id = ?", (p1[2], p2[0]))
        conn.commit()
        
        return f"✅ Swapped positions for {p1[1]} and {p2[1]}. This change is permanent until swapped back."

def get_history(limit: int = 10) -> str:
    """Returns the last N refill events."""
    with get_conn() as conn:
        cur = conn.cursor()
        rows = cur.execute("""
            SELECT p.name, r.filled_on, r.notes 
            FROM refills r 
            JOIN people p ON r.person_id = p.id 
            ORDER BY r.id DESC 
            LIMIT ?
        """, (limit,)).fetchall()
        
        if not rows:
            return "No refills have been logged yet."
            
        output = "Recent Refills:\n"
        for i, (name, d, notes) in enumerate(rows, 1):
            note_str = f" ({notes})" if notes else ""
            output += f"{i}. {name} — {d}{note_str}\n"
        return output

def get_rotation() -> str:
    """Returns the full rotation order with stats."""
    with get_conn() as conn:
        cur = conn.cursor()
        # Get counts
        counts = {row[0]: row[1] for row in cur.execute("""
            SELECT person_id, COUNT(*) FROM refills GROUP BY person_id
        """).fetchall()}
        
        people = cur.execute("SELECT name, order_position, id FROM people ORDER BY order_position ASC").fetchall()
        
        total = get_total_events(cur)
        next_pos = (total % 6) + 1
        
        output = "Gas Rotation Order:\n"
        for name, pos, pid in people:
            rcount = counts.get(pid, 0)
            status = " [NEXT UP]" if pos == next_pos else ""
            output += f"{pos}. {name} — {rcount} refills{status}\n"
        return output
