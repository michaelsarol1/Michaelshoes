"""
Small helper script that demonstrates how to connect to the SQLite database
created by this project and run a few simple queries.

Usage (PowerShell):
    py -3 db_example.py

Make sure you've created the DB first by running:
    py -3 init_db.py
or start the app with the DB enabled (the app will create the DB on first start):
    $env:USE_DB = '1'
    py -3 app.py

"""
import os
import sqlite3

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data.db')

if not os.path.exists(DB_PATH):
    print('Database file not found at:', DB_PATH)
    print('Create it with: py -3 init_db.py  OR start the app with USE_DB=1')
    raise SystemExit(1)

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

print('Connected to:', DB_PATH)

# Example queries
cur.execute("SELECT COUNT(*) FROM products")
prod_count = cur.fetchone()[0]
cur.execute("SELECT COUNT(*) FROM users")
user_count = cur.fetchone()[0]

print('Products:', prod_count)
print('Users:', user_count)

# Show first few products
cur.execute("SELECT id, name, price, image FROM products ORDER BY id LIMIT 5")
rows = cur.fetchall()
print('\nSample products:')
for r in rows:
    print(f" - {r[0]}: {r[1]} (₱{r[2]}) image={r[3]}")

conn.close()
