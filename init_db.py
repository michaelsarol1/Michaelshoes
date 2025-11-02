import sqlite3
import os
from werkzeug.security import generate_password_hash

# Get the absolute path to the database
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data.db')

def init_db():
    # Connect to database (creates it if it doesn't exist)
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    
    # Create tables
    cur.executescript('''
    -- Users table
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        is_admin INTEGER DEFAULT 0,
        email TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Products table
    CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT,
        price INTEGER NOT NULL,
        image TEXT,
        stock INTEGER DEFAULT 0,
        category TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

    -- Orders table
    CREATE TABLE IF NOT EXISTS orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        fullname TEXT,
        email TEXT,
        phone TEXT,
        address TEXT,
        total INTEGER,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users (id)
    );

    -- Order items table
    CREATE TABLE IF NOT EXISTS order_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_id INTEGER,
        product_id INTEGER,
        name TEXT,
        price INTEGER,
        size TEXT,
        color TEXT,
        quantity INTEGER,
        FOREIGN KEY (order_id) REFERENCES orders (id),
        FOREIGN KEY (product_id) REFERENCES products (id)
    );

    -- Categories table
    CREATE TABLE IF NOT EXISTS categories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        description TEXT
    );
    ''')

    # Insert default admin user if not exists
    cur.execute("SELECT COUNT(*) FROM users WHERE username = 'admin'")
    if cur.fetchone()[0] == 0:
        cur.execute(
            "INSERT INTO users (username, password, is_admin, email) VALUES (?, ?, 1, ?)",
            ('admin', generate_password_hash('adminpass'), 'admin@michaelshoes.com')
        )

    # Insert sample categories
    categories = [
        ('Running', 'Performance running shoes for athletes'),
        ('Casual', 'Everyday comfort casual shoes'),
        ('Sports', 'Athletic shoes for various sports'),
        ('Formal', 'Elegant formal wear shoes'),
        ('Limited Edition', 'Special collection shoes')
    ]
    cur.executemany(
        "INSERT OR IGNORE INTO categories (name, description) VALUES (?, ?)",
        categories
    )

    # Insert sample products
    products = [
        ('Air Stride', 'Premium running shoes with advanced cushioning', 1299, 's1.avif', 50, 'Running'),
        ('Urban Sprint', 'Stylish urban sneakers for daily wear', 1299, 's2.avif', 30, 'Casual'),
        ('Classic Leather', 'Timeless leather shoes for formal occasions', 1499, 's4.avif', 25, 'Formal'),
        ('SportFlex', 'Flexible athletic shoes for multiple sports', 1199, 's6.avif', 40, 'Sports'),
        ('Vintage Classic', 'Retro-styled casual sneakers', 1399, 's7.avif', 35, 'Casual'),
        ('Trail Blazer', 'Durable trail running shoes', 1599, 's10.avif', 20, 'Running')
    ]
    
    cur.execute("SELECT COUNT(*) FROM products")
    if cur.fetchone()[0] == 0:
        cur.executemany(
            "INSERT INTO products (name, description, price, image, stock, category) VALUES (?, ?, ?, ?, ?, ?)",
            products
        )

    # Commit changes and close connection
    conn.commit()
    conn.close()

if __name__ == '__main__':
    # Create database and tables
    init_db()
    print(f"Database initialized successfully at: {DB_PATH}")
    print("Default admin account created:")
    print("Username: admin")
    print("Password: adminpass")