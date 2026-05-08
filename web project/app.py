from flask import Flask, render_template, request, redirect, session, url_for, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps

app = Flask(__name__)
app.secret_key = "your_secret_key_2024"

# ========== دوال مساعدة ==========
def get_db():
    conn = sqlite3.connect("database.db")
    conn.row_factory = sqlite3.Row
    return conn

# إضافة عدد السلة لجميع الصفحات
@app.context_processor
def inject_cart_count():
    if 'user_id' in session:
        conn = get_db()
        cart_count = conn.execute(
            "SELECT COALESCE(SUM(quantity), 0) as count FROM cart WHERE user_id = ?",
            (session['user_id'],)
        ).fetchone()['count']
        conn.close()
        return dict(cart_count=cart_count)
    return dict(cart_count=0)

# ديكوراتور تسجيل الدخول
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('الرجاء تسجيل الدخول أولاً', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

# ديكوراتور صلاحيات الأدمن
def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get('is_admin') != 1:
            flash('غير مصرح لك بالدخول', 'danger')
            return redirect(url_for('home'))
        return f(*args, **kwargs)
    return decorated

# ========== الصفحات الرئيسية ==========
@app.route('/')
def home():
    conn = get_db()
    products = conn.execute('SELECT * FROM products ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('home.html', products=products)

# ========== التسجيل ==========
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # التحقق من البريد
        if '@' not in email or '.' not in email:
            flash('البريد الإلكتروني غير صحيح', 'danger')
            return render_template('register.html')
        
        # التحقق من كلمة المرور
        if password != confirm_password:
            flash('كلمة المرور غير متطابقة', 'danger')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('كلمة المرور يجب أن تكون 6 أحرف على الأقل', 'danger')
            return render_template('register.html')
        
        conn = get_db()
        
        # التحقق من عدد المستخدمين (أول مستخدم يصبح أدمن)
        user_count = conn.execute('SELECT COUNT(*) as count FROM users').fetchone()['count']
        is_admin = 1 if user_count == 0 else 0
        
        hashed_password = generate_password_hash(password)
        
        try:
            conn.execute(
                'INSERT INTO users (email, password, is_admin) VALUES (?, ?, ?)',
                (email, hashed_password, is_admin)
            )
            conn.commit()
            
            if is_admin:
                flash('🎉 تهانينا! أنت أول مستخدم وتم منحك صلاحية الأدمن', 'success')
            else:
                flash('تم إنشاء الحساب بنجاح! يمكنك تسجيل الدخول الآن', 'success')
            
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('البريد الإلكتروني مسجل بالفعل', 'danger')
        finally:
            conn.close()
    
    return render_template('register.html')

# ========== تسجيل الدخول ==========
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email'].strip().lower()
        password = request.form['password']
        
        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE email = ?', (email,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['user_email'] = user['email']
            session['is_admin'] = user['is_admin']
            
            flash(f'مرحباً بك {user["email"]}!', 'success')
            
            if user['is_admin'] == 1:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('home'))
        else:
            flash('البريد الإلكتروني أو كلمة المرور غير صحيحة', 'danger')
    
    return render_template('login.html')

# ========== تسجيل الخروج ==========
@app.route('/logout')
def logout():
    session.clear()
    flash('تم تسجيل الخروج بنجاح', 'info')
    return redirect(url_for('home'))

# ========== إدارة المنتجات ==========
@app.route('/add', methods=['GET', 'POST'])
@login_required
@admin_required
def add_product():
    if request.method == 'POST':
        name = request.form['name']
        price = request.form['price']
        image = request.form['image']
        description = request.form.get('description', '')
        
        conn = get_db()
        conn.execute(
            'INSERT INTO products (name, price, image, description) VALUES (?, ?, ?, ?)',
            (name, price, image, description)
        )
        conn.commit()
        conn.close()
        
        flash('✅ تم إضافة المنتج بنجاح', 'success')
        return redirect(url_for('home'))
    
    return render_template('add.html')

@app.route('/edit/<int:id>', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_product(id):
    conn = get_db()
    
    if request.method == 'POST':
        name = request.form['name']
        price = request.form['price']
        image = request.form['image']
        description = request.form.get('description', '')
        
        conn.execute(
            'UPDATE products SET name=?, price=?, image=?, description=? WHERE id=?',
            (name, price, image, description, id)
        )
        conn.commit()
        conn.close()
        
        flash('✅ تم تحديث المنتج بنجاح', 'success')
        return redirect(url_for('home'))
    
    product = conn.execute('SELECT * FROM products WHERE id=?', (id,)).fetchone()
    conn.close()
    return render_template('edit.html', product=product)

@app.route('/delete/<int:id>', methods=['POST'])
@login_required
@admin_required
def delete_product(id):
    conn = get_db()
    conn.execute('DELETE FROM products WHERE id=?', (id,))
    conn.commit()
    conn.close()
    
    flash('✅ تم حذف المنتج بنجاح', 'success')
    return redirect(url_for('home'))

# ========== سلة التسوق ==========
@app.route('/add-to-cart/<int:product_id>', methods=['POST'])
@login_required
def add_to_cart(product_id):
    user_id = session['user_id']
    quantity = int(request.form.get('quantity', 1))
    
    conn = get_db()
    
    # التحقق إذا كان المنتج موجود بالفعل في السلة
    existing = conn.execute(
        'SELECT * FROM cart WHERE user_id=? AND product_id=?',
        (user_id, product_id)
    ).fetchone()
    
    if existing:
        conn.execute(
            'UPDATE cart SET quantity = quantity + ? WHERE user_id=? AND product_id=?',
            (quantity, user_id, product_id)
        )
    else:
        conn.execute(
            'INSERT INTO cart (user_id, product_id, quantity) VALUES (?, ?, ?)',
            (user_id, product_id, quantity)
        )
    
    conn.commit()
    conn.close()
    
    flash('🛒 تم إضافة المنتج إلى السلة', 'success')
    return redirect(url_for('home'))

@app.route('/cart')
@login_required
def view_cart():
    user_id = session['user_id']
    
    conn = get_db()
    cart_items = conn.execute('''
        SELECT c.*, p.name, p.price, p.image 
        FROM cart c 
        JOIN products p ON c.product_id = p.id 
        WHERE c.user_id = ?
    ''', (user_id,)).fetchall()
    
    total = sum(item['price'] * item['quantity'] for item in cart_items)
    conn.close()
    
    return render_template('cart.html', cart_items=cart_items, total=total)

@app.route('/update-cart/<int:cart_id>', methods=['POST'])
@login_required
def update_cart(cart_id):
    quantity = int(request.form['quantity'])
    
    if quantity <= 0:
        return redirect(url_for('remove_from_cart', cart_id=cart_id))
    
    conn = get_db()
    conn.execute(
        'UPDATE cart SET quantity=? WHERE id=? AND user_id=?',
        (quantity, cart_id, session['user_id'])
    )
    conn.commit()
    conn.close()
    
    flash('تم تحديث الكمية', 'success')
    return redirect(url_for('view_cart'))

@app.route('/remove-from-cart/<int:cart_id>')
@login_required
def remove_from_cart(cart_id):
    conn = get_db()
    conn.execute(
        'DELETE FROM cart WHERE id=? AND user_id=?',
        (cart_id, session['user_id'])
    )
    conn.commit()
    conn.close()
    
    flash('تم إزالة المنتج من السلة', 'info')
    return redirect(url_for('view_cart'))

# ========== الطلبات ==========
@app.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    user_id = session['user_id']
    
    conn = get_db()
    cart_items = conn.execute('''
        SELECT c.*, p.name, p.price 
        FROM cart c 
        JOIN products p ON c.product_id = p.id 
        WHERE c.user_id = ?
    ''', (user_id,)).fetchall()
    
    if not cart_items:
        flash('سلة التسوق فارغة', 'warning')
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        total = sum(item['price'] * item['quantity'] for item in cart_items)
        
        # إنشاء طلب جديد
        cursor = conn.execute(
            'INSERT INTO orders (user_id, total_amount, status) VALUES (?, ?, "completed")',
            (user_id, total)
        )
        order_id = cursor.lastrowid
        
        # إضافة تفاصيل الطلب
        for item in cart_items:
            conn.execute('''
                INSERT INTO order_items (order_id, product_id, product_name, price, quantity)
                VALUES (?, ?, ?, ?, ?)
            ''', (order_id, item['product_id'], item['name'], item['price'], item['quantity']))
        
        # تفريغ السلة
        conn.execute('DELETE FROM cart WHERE user_id=?', (user_id,))
        conn.commit()
        conn.close()
        
        flash('✅ تم إتمام الطلب بنجاح! شكراً لتسوقك معنا', 'success')
        return redirect(url_for('my_orders'))
    
    total = sum(item['price'] * item['quantity'] for item in cart_items)
    conn.close()
    
    return render_template('checkout.html', cart_items=cart_items, total=total)

@app.route('/my-orders')
@login_required
def my_orders():
    user_id = session['user_id']
    
    conn = get_db()
    orders = conn.execute('''
        SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC
    ''', (user_id,)).fetchall()
    
    orders_data = []
    for order in orders:
        items = conn.execute(
            'SELECT * FROM order_items WHERE order_id=?', (order['id'],)
        ).fetchall()
        orders_data.append({'order': order, 'items': items})
    
    conn.close()
    return render_template('my_orders.html', orders_data=orders_data)

# ========== لوحة تحكم الأدمن ==========
@app.route('/admin')
@login_required
@admin_required
def admin_dashboard():
    conn = get_db()
    
    # إحصائيات
    total_users = conn.execute('SELECT COUNT(*) as count FROM users WHERE is_admin=0').fetchone()['count']
    total_products = conn.execute('SELECT COUNT(*) as count FROM products').fetchone()['count']
    total_orders = conn.execute('SELECT COUNT(*) as count FROM orders').fetchone()['count']
    total_revenue = conn.execute('SELECT SUM(total_amount) as total FROM orders').fetchone()['total'] or 0
    
    # آخر الطلبات
    recent_orders = conn.execute('''
        SELECT o.*, u.email 
        FROM orders o 
        JOIN users u ON o.user_id = u.id 
        ORDER BY o.created_at DESC 
        LIMIT 10
    ''').fetchall()
    
    conn.close()
    
    return render_template('admin/dashboard.html',
                          total_users=total_users,
                          total_products=total_products,
                          total_orders=total_orders,
                          total_revenue=total_revenue,
                          recent_orders=recent_orders)

@app.route('/admin/orders')
@login_required
@admin_required
def admin_orders():
    conn = get_db()
    orders = conn.execute('''
        SELECT o.*, u.email 
        FROM orders o 
        JOIN users u ON o.user_id = u.id 
        ORDER BY o.created_at DESC
    ''').fetchall()
    
    orders_data = []
    for order in orders:
        items = conn.execute(
            'SELECT * FROM order_items WHERE order_id=?', (order['id'],)
        ).fetchall()
        orders_data.append({'order': order, 'items': items})
    
    conn.close()
    return render_template('admin/orders.html', orders_data=orders_data)

@app.route('/admin/update-order-status/<int:order_id>', methods=['POST'])
@login_required
@admin_required
def update_order_status(order_id):
    status = request.form['status']
    
    conn = get_db()
    conn.execute('UPDATE orders SET status=? WHERE id=?', (status, order_id))
    conn.commit()
    conn.close()
    
    flash('تم تحديث حالة الطلب', 'success')
    return redirect(url_for('admin_orders'))

@app.route('/admin/users')
@login_required
@admin_required
def admin_users():
    conn = get_db()
    users = conn.execute('SELECT * FROM users ORDER BY created_at DESC').fetchall()
    conn.close()
    return render_template('admin/users.html', users=users)

if __name__ == '__main__':
    app.run(debug=True)