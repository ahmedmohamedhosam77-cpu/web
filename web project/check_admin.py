# check_admin.py
import sqlite3

conn = sqlite3.connect("database.db")
cursor = conn.cursor()

# عرض جميع المستخدمين
users = cursor.execute("SELECT id, email, is_admin FROM users").fetchall()
print("المستخدمين الموجودين:")
for user in users:
    print(f"ID: {user[0]}, Email: {user[1]}, is_admin: {user[2]}")

# إذا لم يوجد أدمن، قم بإنشائه
admin_exists = cursor.execute("SELECT * FROM users WHERE is_admin = 1").fetchone()
if not admin_exists:
    from werkzeug.security import generate_password_hash
    cursor.execute("INSERT INTO users (email, password, is_admin) VALUES (?, ?, ?)",
                   ("admin@store.com", generate_password_hash("admin123"), 1))
    conn.commit()
    print("\n✅ تم إنشاء حساب أدمن جديد: admin@store.com / admin123")
else:
    print(f"\n✅ حساب الأدمن موجود: {admin_exists[1]}")

conn.close()