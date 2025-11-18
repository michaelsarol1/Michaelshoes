from flask import Flask, render_template, request, redirect, url_for, session, g, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, 'data.db')

app = Flask(__name__, template_folder='template', static_folder='static')
app.secret_key = os.environ.get('FLASK_SECRET', 'dev-secret-key')

# Feature flag: enable real SQLite DB when USE_DB=1. If the environment
# variable is not set but a `data.db` file already exists in the project
# directory, enable DB mode automatically so data written by the app goes to
# that file instead of the in-memory store. This prevents the common case
# where a user creates `data.db` but forgets to set USE_DB before starting
# the app and then sees no persisted orders.
USE_DB = (os.environ.get('USE_DB', '0') == '1') or os.path.exists(DB_PATH)

# In-memory fallback storage when USE_DB is False. This makes the app
# usable without a persistent database; data is lost on restart.
IN_MEM = {
    'users': [],
    'products': [],
    'orders': [],
    'order_items': []
}
IN_MEM_COUNTER = { 'users': 0, 'products': 0, 'orders': 0, 'order_items': 0 }

def get_db():
    if not USE_DB:
        return None
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DB_PATH)
        db.row_factory = sqlite3.Row
    return db

def query_db(query, args=(), one=False):
    # Dual-mode query: use SQLite when enabled, otherwise use in-memory lists
    if USE_DB:
        cur = get_db().execute(query, args)
        rv = cur.fetchall()
        cur.close()
        return (rv[0] if rv else None) if one else rv

    q = query.strip().lower()
    # Simple query routing for the patterns used in this app
    if 'from products' in q:
        if 'where id' in q:
            pid = int(args[0])
            for p in IN_MEM['products']:
                if p['id'] == pid:
                    return p if one else [p]
            return None if one else []
        # count(*) check
        if 'count(*)' in q:
            return ({'c': len(IN_MEM['products'])} if one else [{'c': len(IN_MEM['products'])}])
        return IN_MEM['products']

    if 'from users' in q:
        # select by id
        if 'where id' in q:
            uid = int(args[0])
            for u in IN_MEM['users']:
                if u['id'] == uid:
                    return u if one else [u]
            return None if one else []
        # select by username
        if 'where username' in q:
            uname = args[0]
            for u in IN_MEM['users']:
                if u['username'] == uname:
                    return u if one else [u]
            return None if one else []
        if 'count(*)' in q:
            return ({'c': len(IN_MEM['users'])} if one else [{'c': len(IN_MEM['users'])}])

    if 'from orders' in q:
        # by user_id
        if 'where user_id' in q:
            uid = args[0]
            items = [o for o in IN_MEM['orders'] if o.get('user_id') == uid]
            # support ORDER BY created_at DESC
            items = sorted(items, key=lambda x: x.get('created_at', ''), reverse=True)
            return items if not one else (items[0] if items else None)
        # all orders
        items = sorted(IN_MEM['orders'], key=lambda x: x.get('created_at', ''), reverse=True)
        return items if not one else (items[0] if items else None)

    if 'from order_items' in q:
        oid = int(args[0])
        items = [it for it in IN_MEM['order_items'] if it.get('order_id') == oid]
        return items if not one else (items[0] if items else None)

    # default empty
    return None if one else []


def execute_db(sql, args=()):
    """Execute a write operation either on SQLite or the in-memory store.
    Returns a dict with lastrowid when appropriate.
    """
    if USE_DB:
        db = get_db()
        cur = db.cursor()
        cur.execute(sql, args)
        db.commit()
        return {'lastrowid': cur.lastrowid}

    s = sql.strip().lower()
    # INSERT INTO orders (user_id, fullname, email, phone, address, total, created_at)
    if s.startswith('insert into orders'):
        IN_MEM_COUNTER['orders'] += 1
        oid = IN_MEM_COUNTER['orders']
        user_id, fullname, email, phone, address, total, created_at = args
        order = {
            'id': oid,
            'user_id': user_id,
            'fullname': fullname,
            'email': email,
            'phone': phone,
            'address': address,
            'total': total,
            'status': 'pending',
            'created_at': created_at
        }
        IN_MEM['orders'].append(order)
        return {'lastrowid': oid}

    if s.startswith('insert into order_items'):
        IN_MEM_COUNTER['order_items'] += 1
        iid = IN_MEM_COUNTER['order_items']
        order_id, product_id, name, price, size, color, quantity = args
        item = {
            'id': iid,
            'order_id': order_id,
            'product_id': product_id,
            'name': name,
            'price': price,
            'size': size,
            'color': color,
            'quantity': quantity
        }
        IN_MEM['order_items'].append(item)
        return {'lastrowid': iid}

    if s.startswith('insert into users'):
        # args: (username, password)
        uname, pwd = args
        # check uniqueness
        for u in IN_MEM['users']:
            if u['username'] == uname:
                raise sqlite3.IntegrityError('UNIQUE constraint failed: users.username')
        IN_MEM_COUNTER['users'] += 1
        uid = IN_MEM_COUNTER['users']
        user = { 'id': uid, 'username': uname, 'password': pwd, 'is_admin': 0 }
        IN_MEM['users'].append(user)
        return {'lastrowid': uid}

    if s.startswith('update orders set status'):
        status, oid = args
        for o in IN_MEM['orders']:
            if o['id'] == int(oid):
                o['status'] = status
                return {'rows': 1}
        return {'rows': 0}

    # fallback: do nothing
    return {}

def init_db():
    # Only initialize the on-disk DB when USE_DB is enabled
    if USE_DB:
        db = get_db()
        cur = db.cursor()
        # Create tables
        cur.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            is_admin INTEGER DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price INTEGER NOT NULL,
            image TEXT
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            fullname TEXT,
            email TEXT,
            phone TEXT,
            address TEXT,
            total INTEGER,
            status TEXT DEFAULT 'pending',
            created_at TEXT
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER,
            product_id INTEGER,
            name TEXT,
            price INTEGER,
            size TEXT,
            color TEXT,
            quantity INTEGER
        );
        ''')

        # Ensure 'description' column exists
        cur.execute('PRAGMA table_info(products)')
        cols = [r['name'] for r in cur.fetchall()]
        if 'description' not in cols:
            cur.execute('ALTER TABLE products ADD COLUMN description TEXT')
        
        # Ensure at least 12 sample products exist
        cur.execute('SELECT name FROM products')
        existing = {row['name'] for row in cur.fetchall()}
        sample = [
            ('Air Stride', 'Premium running shoes with advanced cushioning', 1299, 's1.avif'),
            ('Urban Sprint', 'Stylish urban sneakers for daily wear', 1299, 's2.avif'),
            ('Classic Leather', 'Timeless leather shoes for formal occasions', 1499, 's4.avif'),
            ('SportFlex', 'Flexible athletic shoes for multiple sports', 1199, 's6.avif'),
            ('Vintage Classic', 'Retro-styled casual sneakers', 1399, 's7.avif'),
            ('Trail Blazer', 'Durable trail running shoes', 1599, 's10.avif'),
            ('City Runner', 'Lightweight city trainers with breathable mesh', 1299, 's3.jpg'),
            ('Comfort Glide', 'Soft cushioning for all-day comfort', 1199, 's5.webp'),
            ('Street Pro', 'High-traction sneakers for street performance', 1399, 's8.webp'),
            ('Night Sprint', 'Reflective runners for evening workouts', 1499, 's9.webp'),
            ('Eco Pace', 'Eco-friendly materials with great support', 1199, 's11.webp'),
            ('Prime Knit', 'Seamless knit upper for adaptive fit', 1699, 's12.jpg')
        ]
        missing = [t for t in sample if t[0] not in existing]
        if missing:
            if 'description' in cols:
                cur.executemany('INSERT INTO products (name, description, price, image) VALUES (?, ?, ?, ?)', missing)
            else:
                cur.executemany('INSERT INTO products (name, price, image) VALUES (?, ?, ?)', [(n, p, i) for (n, d, p, i) in missing])

        # Ensure an admin user exists
        cur.execute("SELECT COUNT(*) as c FROM users")
        if cur.fetchone()['c'] == 0:
            cur.execute("INSERT INTO users (username, password, is_admin) VALUES (?, ?, 1)",
                        ('admin', generate_password_hash('adminpass')))

        db.commit()
    else:
        # Seed in-memory store to ensure 12 products with descriptions
        existing_names = {p['name'] for p in IN_MEM['products']}
        sample = [
            ('Air Stride', 'Premium running shoes with advanced cushioning', 1299, 's1.avif'),
            ('Urban Sprint', 'Stylish urban sneakers for daily wear', 1299, 's2.avif'),
            ('Classic Leather', 'Timeless leather shoes for formal occasions', 1499, 's4.avif'),
            ('SportFlex', 'Flexible athletic shoes for multiple sports', 1199, 's6.avif'),
            ('Vintage Classic', 'Retro-styled casual sneakers', 1399, 's7.avif'),
            ('Trail Blazer', 'Durable trail running shoes', 1599, 's10.avif'),
            ('City Runner', 'Lightweight city trainers with breathable mesh', 1299, 's3.jpg'),
            ('Comfort Glide', 'Soft cushioning for all-day comfort', 1199, 's5.webp'),
            ('Street Pro', 'High-traction sneakers for street performance', 1399, 's8.webp'),
            ('Night Sprint', 'Reflective runners for evening workouts', 1499, 's9.webp'),
            ('Eco Pace', 'Eco-friendly materials with great support', 1199, 's11.webp'),
            ('Prime Knit', 'Seamless knit upper for adaptive fit', 1699, 's12.jpg')
        ]
        for name, desc, price, img in sample:
            if name not in existing_names:
                IN_MEM_COUNTER['products'] += 1
                IN_MEM['products'].append({'id': IN_MEM_COUNTER['products'], 'name': name, 'description': desc, 'price': price, 'image': img})

        # ensure admin user
        if len(IN_MEM['users']) == 0:
            IN_MEM_COUNTER['users'] += 1
            IN_MEM['users'].append({
                'id': IN_MEM_COUNTER['users'],
                'username': 'admin',
                'password': generate_password_hash('adminpass'),
                'is_admin': 1
            })

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# Some Flask versions/environments can raise when using @before_first_request
# (older/embedded runtimes). Use a robust once-only initializer that runs on
# the first request and is safe across Flask versions.
_INITIALIZED = False

@app.before_request
def _ensure_setup():
    global _INITIALIZED
    if not _INITIALIZED:
        app.logger.info('Running one-time initialization (USE_DB=%s, DB_PATH=%s)', USE_DB, DB_PATH)
        init_db()
        _INITIALIZED = True

@app.context_processor
def inject_user():
    user = None
    if 'user_id' in session:
        user = query_db('SELECT id, username, is_admin FROM users WHERE id = ?', (session['user_id'],), one=True)
    return dict(current_user=user)

@app.route('/')
def home():
    # show featured products on the homepage
    prods = query_db('SELECT * FROM products')
    return render_template('home.html', products=prods)


@app.route('/about')
def about():
    return render_template('about.html')


@app.route('/contact')
def contact():
    try:
        return render_template('contact.html')
    except Exception:
        return redirect(url_for('home'))

@app.route('/products')
def products():
    prods = query_db('SELECT * FROM products')
    return render_template('product.html', products=prods)

@app.route('/product/<int:pid>')
def product_detail(pid):
    p = query_db('SELECT * FROM products WHERE id = ?', (pid,), one=True)
    if not p:
        return redirect(url_for('products'))
    return render_template('product_detail.html', product=p)

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    data = request.get_json() or request.form
    pid = int(data.get('product_id'))
    size = (data.get('size') or '').strip()
    color = (data.get('color') or '').strip()
    quantity = max(1, int(data.get('quantity', 1)))

    if not size or not color:
        return { 'ok': False, 'message': 'Please select size and color' }, 400

    product = query_db('SELECT * FROM products WHERE id = ?', (pid,), one=True)
    if not product:
        return { 'ok': False, 'message': 'Product not found' }, 404

    cart = session.get('cart', [])
    cart.append({
        'product_id': product['id'],
        'name': product['name'],
        'price': product['price'],
        'size': size,
        'color': color,
        'quantity': quantity
    })
    session['cart'] = cart
    session.modified = True
    return { 'ok': True, 'cart_count': len(cart) }

@app.route('/cart')
def cart():
    cart = session.get('cart', [])
    total = sum(item['price'] * item['quantity'] for item in cart)
    return render_template('cart.html', cart=cart, total=total)

@app.route('/update_cart', methods=['POST'])
def update_cart():
    # expects JSON with index and quantity or action
    data = request.get_json() or request.form
    action = data.get('action')
    idx = int(data.get('index', -1))
    cart = session.get('cart', [])
    if action == 'remove' and 0 <= idx < len(cart):
        cart.pop(idx)
    elif action == 'update' and 0 <= idx < len(cart):
        q = int(data.get('quantity', 1))
        cart[idx]['quantity'] = q
    session['cart'] = cart
    session.modified = True
    return { 'ok': True }

@app.route('/checkout', methods=['GET', 'POST'])
def checkout():
    if request.method == 'GET':
        cart = session.get('cart', [])
        if not cart:
            flash('Your cart is empty')
            return redirect(url_for('products'))
        missing = next((it for it in cart if not it.get('size') or not it.get('color')), None)
        if missing:
            flash('Please select size and color for all items before checkout')
            return redirect(url_for('product_detail', pid=missing['product_id']))
        total = sum(item['price'] * item['quantity'] for item in cart)
        return render_template('checkout.html', cart=cart, total=total)

    # POST: create order
    fullname = request.form.get('fullname')
    email = request.form.get('email')
    phone = request.form.get('phone')
    address = request.form.get('address')
    card = request.form.get('card')  # we'll not store full card in prod

    cart = session.get('cart', [])
    if not cart:
        flash('Cart empty')
        return redirect(url_for('products'))

    total = sum(item['price'] * item['quantity'] for item in cart)
    # write order into DB or in-memory store
    app.logger.info('Checkout: USE_DB=%s, user_id=%s, total=%s', USE_DB, session.get('user_id'), total)
    res = execute_db('INSERT INTO orders (user_id, fullname, email, phone, address, total, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)',
                     (session.get('user_id'), fullname, email, phone, address, int(total), datetime.utcnow().isoformat()))
    app.logger.info('Order insert returned: %s', res)
    order_id = res.get('lastrowid')
    for item in cart:
        execute_db('INSERT INTO order_items (order_id, product_id, name, price, size, color, quantity) VALUES (?, ?, ?, ?, ?, ?, ?)',
                   (order_id, item['product_id'], item['name'], item['price'], item.get('size'), item.get('color'), item.get('quantity')))

    # clear cart
    session['cart'] = []
    flash(f'Order placed successfully. Your order number is #{order_id}')
    return redirect(url_for('orders'))

@app.route('/orders')
def orders():
    uid = session.get('user_id')
    if not uid:
        flash('Please login to see your orders')
        return redirect(url_for('login'))
    orders = query_db('SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC', (uid,))
    return render_template('records.html', orders=orders)

@app.route('/order/<int:oid>')
def order_detail(oid):
    order = query_db('SELECT * FROM orders WHERE id = ?', (oid,), one=True)
    if not order:
        return redirect(url_for('orders'))
    items = query_db('SELECT * FROM order_items WHERE order_id = ?', (oid,))
    return render_template('order_detail.html', order=order, items=items)

@app.route('/admin/orders')
def admin_orders():
    user = session.get('user_id') and query_db('SELECT is_admin FROM users WHERE id = ?', (session['user_id'],), one=True)
    if not user or user['is_admin'] != 1:
        flash('Admin access required')
        return redirect(url_for('login'))
    orders = query_db('SELECT * FROM orders ORDER BY created_at DESC')
    return render_template('admin_orders.html', orders=orders)

@app.route('/admin/order/<int:oid>/update', methods=['POST'])
def admin_update_order(oid):
    user = session.get('user_id') and query_db('SELECT is_admin FROM users WHERE id = ?', (session['user_id'],), one=True)
    if not user or user['is_admin'] != 1:
        return { 'ok': False, 'message': 'forbidden' }, 403
    status = request.form.get('status')
    execute_db('UPDATE orders SET status = ? WHERE id = ?', (status, oid))
    return redirect(url_for('admin_orders'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    username = request.form.get('username')
    password = request.form.get('password')
    user = query_db('SELECT * FROM users WHERE username = ?', (username,), one=True)
    if not user or not check_password_hash(user['password'], password):
        flash('Invalid credentials')
        return redirect(url_for('login'))
    session['user_id'] = user['id']
    flash('Logged in')
    return redirect(url_for('home'))

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html')
    username = request.form.get('username')
    password = request.form.get('password')
    hashed = generate_password_hash(password)
    try:
        execute_db('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed))
    except sqlite3.IntegrityError:
        flash('Username already taken')
        return redirect(url_for('register'))
    flash('Registration successful. Please login.')
    return redirect(url_for('login'))

@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out')
    return redirect(url_for('home'))

if __name__ == '__main__':
    app.run(debug=True)