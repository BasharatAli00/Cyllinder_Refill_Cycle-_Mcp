import database

FLATMATES = ["Aman", "Basharat", "UK", "Zishan", "Israr", "Karamat"]

def seed():
    # Ensure tables exist
    database.init_db()
    
    with database.get_conn() as conn:
        for i, name in enumerate(FLATMATES, start=1):
            conn.execute(
                "INSERT OR IGNORE INTO people (name, order_position) VALUES (?, ?)",
                (name, i)
            )
        conn.commit()
    
    print(f"✅ Seeded {len(FLATMATES)} flatmates.")

if __name__ == "__main__":
    seed()
