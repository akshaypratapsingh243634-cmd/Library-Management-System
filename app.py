from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from functools import wraps
import sqlite3
from datetime import datetime, date
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(
    __name__,
    template_folder="templates",
    static_folder="static"
)

app.secret_key = "change-this-to-a-random-secret-key"

DATABASE = "library.db"


# ============================================================
# DATABASE CONNECTION
# ============================================================
def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session or session.get("role") != "admin":
            return jsonify({"error": "Admin access required"}), 403

        return f(*args, **kwargs)

    return decorated_function


# ============================================================
# CREATE DATABASE TABLES
# ============================================================

def init_db():

    connection = get_db()
    cursor = connection.cursor()

    # Books table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS books (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            author TEXT NOT NULL,
            category TEXT NOT NULL,
            isbn TEXT UNIQUE NOT NULL,
            quantity INTEGER NOT NULL,
            available INTEGER NOT NULL
        )
    """)

    # Students table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            phone TEXT NOT NULL,
            department TEXT NOT NULL
        )
    """)
    # Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        role TEXT NOT NULL,
        student_id INTEGER,
        FOREIGN KEY (student_id) REFERENCES students(id)
    )
    """)

    # Transactions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            book_id INTEGER NOT NULL,
            issue_date TEXT NOT NULL,
            due_date TEXT NOT NULL,
            return_date TEXT,
            fine INTEGER DEFAULT 0,
            status TEXT NOT NULL,
            FOREIGN KEY (student_id) REFERENCES students(id),
            FOREIGN KEY (book_id) REFERENCES books(id)
        )
    """)

    connection.commit()
    connection.close()


# ============================================================
# HOME PAGE
# ============================================================

@app.route("/")
def home():
    return render_template("index.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        connection = get_db()

        user = connection.execute(
            "SELECT * FROM users WHERE username = ?",
            (username,)
        ).fetchone()

        connection.close()

        if user and check_password_hash(user["password"], password):

         session["user_id"] = user["id"]
         session["username"] = user["username"]
         session["role"] = user["role"]

        if user["role"] == "admin":
         return redirect(url_for("admin_dashboard"))

        elif user["role"] == "student":
         session["student_id"] = user["student_id"]
         return redirect(url_for("student_dashboard"))

        else:
         return "Invalid user role"

    return render_template("login.html")

@app.route("/admin")
def admin_dashboard():

    if "user_id" not in session or session.get("role") != "admin":
        return redirect(url_for("login"))

    connection = get_db()

    total_books = connection.execute(
        "SELECT COUNT(*) FROM books"
    ).fetchone()[0]

    total_students = connection.execute(
        "SELECT COUNT(*) FROM students"
    ).fetchone()[0]

    issued_books = connection.execute(
        "SELECT COUNT(*) FROM transactions WHERE status = 'Issued'"
    ).fetchone()[0]

    returned_books = connection.execute(
        "SELECT COUNT(*) FROM transactions WHERE status = 'Returned'"
    ).fetchone()[0]

    connection.close()

    return render_template(
        "admin_dashboard.html",
        total_books=total_books,
        total_students=total_students,
        issued_books=issued_books,
        returned_books=returned_books
    )
@app.route("/manage-students")
@admin_required
def manage_students():

    connection = get_db()

    students = connection.execute("""
        SELECT *
        FROM students
        ORDER BY name
    """).fetchall()

    connection.close()

    return render_template(
        "manage_students.html",
        students=students
    )
@app.route("/issue-book")
@admin_required
def issue_book_page():

    connection = get_db()

    students = connection.execute("""
        SELECT *
        FROM students
        ORDER BY name
    """).fetchall()

    books = connection.execute("""
        SELECT *
        FROM books
        WHERE available > 0
        ORDER BY title
    """).fetchall()

    connection.close()

    return render_template(
        "issue_book.html",
        students=students,
        books=books
    )
# ============================================================
# RETURN BOOK PAGE
# ============================================================

@app.route("/return-book")
@admin_required
def return_book_page():

    connection = get_db()

    transactions = connection.execute("""
        SELECT
            transactions.id,
            students.name AS student_name,
            books.title AS book_title,
            transactions.issue_date,
            transactions.due_date
        FROM transactions
        JOIN students
            ON transactions.student_id = students.id
        JOIN books
            ON transactions.book_id = books.id
        WHERE transactions.status = 'Issued'
        ORDER BY transactions.id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "return_book.html",
        transactions=transactions
    )
# ============================================================
# OVERDUE BOOKS PAGE
# ============================================================

@app.route("/overdue")
@admin_required
def overdue_books():

    connection = get_db()

    transactions = connection.execute("""
        SELECT
            transactions.id,
            students.name AS student_name,
            books.title AS book_title,
            transactions.issue_date,
            transactions.due_date
        FROM transactions
        JOIN students
            ON transactions.student_id = students.id
        JOIN books
            ON transactions.book_id = books.id
        WHERE transactions.status = 'Issued'
    """).fetchall()

    connection.close()

    overdue_transactions = []

    today = date.today()

    for transaction in transactions:

        due_date = datetime.strptime(
            transaction["due_date"],
            "%Y-%m-%d"
        ).date()

        overdue_days = (today - due_date).days

        if overdue_days > 0:

            item = dict(transaction)

            item["overdue_days"] = overdue_days
            item["fine"] = overdue_days * 5

            overdue_transactions.append(item)

    return render_template(
        "overdue.html",
        transactions=overdue_transactions
    )   

@app.route("/student")
def student_dashboard():
    if "user_id" not in session or session.get("role") != "student":
        return redirect(url_for("login"))

    student_id = session.get("student_id")

    connection = get_db()

    student = connection.execute(
        "SELECT * FROM students WHERE id = ?",
        (student_id,)
    ).fetchone()

    issued_books = connection.execute("""
        SELECT
            transactions.id,
            books.title,
            books.author,
            transactions.issue_date,
            transactions.due_date,
            transactions.status
        FROM transactions
        JOIN books
            ON transactions.book_id = books.id
        WHERE transactions.student_id = ?
        AND transactions.status = 'Issued'
        ORDER BY transactions.id DESC
    """, (student_id,)).fetchall()

    history = connection.execute("""
        SELECT
            transactions.id,
            books.title,
            books.author,
            transactions.issue_date,
            transactions.due_date,
            transactions.return_date,
            transactions.fine,
            transactions.status
        FROM transactions
        JOIN books
            ON transactions.book_id = books.id
        WHERE transactions.student_id = ?
        AND transactions.status = 'Returned'
        ORDER BY transactions.id DESC
    """, (student_id,)).fetchall()

    # Get all library books
    books = connection.execute("""
        SELECT *
        FROM books
        ORDER BY title
    """).fetchall()

    # Close database AFTER all queries
    connection.close()

    if not student:
        return "Student record not found."

    return render_template(
        "student_dashboard.html",
        student=student,
        books=books,
        issued_books=issued_books,
        history=history
    )
@app.route("/profile")
def student_profile():

    if "user_id" not in session or session.get("role") != "student":
        return redirect(url_for("login"))

    student_id = session.get("student_id")

    connection = get_db()

    student = connection.execute(
        "SELECT * FROM students WHERE id = ?",
        (student_id,)
    ).fetchone()

    user = connection.execute(
        "SELECT username, role FROM users WHERE id = ?",
        (session["user_id"],)
    ).fetchone()

    connection.close()

    if not student:
        return "Student record not found."

    return render_template(
        "student_profile.html",
        student=student,
        user=user
    )
@app.route("/book/<int:book_id>")
def student_book_details(book_id):

    if "user_id" not in session or session.get("role") != "student":
        return redirect(url_for("login"))

    connection = get_db()

    book = connection.execute(
        "SELECT * FROM books WHERE id = ?",
        (book_id,)
    ).fetchone()

    connection.close()

    if not book:
        return "Book not found."

    return render_template(
        "book_details.html",
        book=book
    )

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


# ============================================================
# GET BOOKS
# ============================================================

@app.route("/api/books", methods=["GET"])
def get_books():

    connection = get_db()

    books = connection.execute(
        "SELECT * FROM books ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return jsonify([dict(book) for book in books])


# ============================================================
# ADD BOOK
# ============================================================

@app.route("/api/books", methods=["POST"])
@admin_required
def add_book():

    data = request.json

    title = data.get("title")
    author = data.get("author")
    category = data.get("category")
    isbn = data.get("isbn")
    quantity = data.get("quantity")

    if not title or not author or not category or not isbn or not quantity:
        return jsonify({
            "success": False,
            "message": "All fields are required."
        }), 400

    try:

        quantity = int(quantity)

        if quantity <= 0:
            return jsonify({
                "success": False,
                "message": "Quantity must be greater than zero."
            }), 400

        connection = get_db()

        connection.execute("""
            INSERT INTO books
            (title, author, category, isbn, quantity, available)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            title,
            author,
            category,
            isbn,
            quantity,
            quantity
        ))

        connection.commit()
        connection.close()

        return jsonify({
            "success": True,
            "message": "Book added successfully."
        })

    except sqlite3.IntegrityError:

        return jsonify({
            "success": False,
            "message": "ISBN already exists."
        }), 400
    
# ============================================================
# DELETE BOOK
# ============================================================

@app.route("/api/books/<int:book_id>", methods=["DELETE"])
@admin_required
def delete_book(book_id):

    connection = get_db()

    active_transaction = connection.execute("""
        SELECT id
        FROM transactions
        WHERE book_id = ?
        AND status = 'Issued'
    """, (book_id,)).fetchone()

    if active_transaction:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Book is currently issued."
        }), 400

    connection.execute(
        "DELETE FROM books WHERE id = ?",
        (book_id,)
    )

    connection.commit()
    connection.close()

    return jsonify({
        "success": True,
        "message": "Book deleted successfully."
    })


# ============================================================
# GET STUDENTS
# ============================================================

@app.route("/api/students", methods=["GET"])
@admin_required
def get_students():

    connection = get_db()

    students = connection.execute(
        "SELECT * FROM students ORDER BY id DESC"
    ).fetchall()

    connection.close()

    return jsonify([dict(student) for student in students])


# ============================================================
# ADD STUDENT
# ============================================================

@app.route("/api/students", methods=["POST"])
@admin_required
def add_student():

    data = request.json

    name = data.get("name")
    email = data.get("email")
    phone = data.get("phone")
    department = data.get("department")

    if not name or not email or not phone or not department:

        return jsonify({
            "success": False,
            "message": "All fields are required."
        }), 400

    connection = get_db()

    connection.execute("""
        INSERT INTO students
        (name, email, phone, department)
        VALUES (?, ?, ?, ?)
    """, (
        name,
        email,
        phone,
        department
    ))

    connection.commit()
    connection.close()

    return jsonify({
        "success": True,
        "message": "Student added successfully."
    })


# ============================================================
# DELETE STUDENT
# ============================================================

@app.route("/api/students/<int:student_id>", methods=["DELETE"])
@admin_required
def delete_student(student_id):

    connection = get_db()

    active_transaction = connection.execute("""
        SELECT id
        FROM transactions
        WHERE student_id = ?
        AND status = 'Issued'
    """, (student_id,)).fetchone()

    if active_transaction:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Student has an issued book."
        }), 400

    connection.execute(
        "DELETE FROM students WHERE id = ?",
        (student_id,)
    )

    connection.commit()
    connection.close()

    return jsonify({
        "success": True,
        "message": "Student deleted successfully."
    })


# ============================================================
# GET TRANSACTIONS
# ============================================================

@app.route("/api/transactions", methods=["GET"])
@admin_required
def get_transactions():

    connection = get_db()

    transactions = connection.execute("""
        SELECT
            transactions.id,
            transactions.student_id,
            transactions.book_id,
            transactions.issue_date,
            transactions.due_date,
            transactions.return_date,
            transactions.fine,
            transactions.status,

            students.name AS student_name,
            books.title AS book_title

        FROM transactions

        JOIN students
        ON transactions.student_id = students.id

        JOIN books
        ON transactions.book_id = books.id

        ORDER BY transactions.id DESC
    """).fetchall()

    connection.close()

    result = []

    for transaction in transactions:

        item = dict(transaction)

        # Calculate live fine for currently issued books
        if item["status"] == "Issued":

            due_date = datetime.strptime(
                item["due_date"],
                "%Y-%m-%d"
            ).date()

            today = date.today()

            overdue_days = (
                today - due_date
            ).days

            if overdue_days > 0:
                item["fine"] = overdue_days * 5
            else:
                item["fine"] = 0

        result.append(item)

    return jsonify(result)


# ============================================================
# ISSUE BOOK
# ============================================================

@app.route("/api/issue", methods=["POST"])
@admin_required
def issue_book():

    data = request.json

    student_id = data.get("student_id")
    book_id = data.get("book_id")
    due_date = data.get("due_date")

    if not student_id or not book_id or not due_date:

        return jsonify({
            "success": False,
            "message": "All fields are required."
        }), 400

    connection = get_db()

    # Check student
    student = connection.execute(
        "SELECT * FROM students WHERE id = ?",
        (student_id,)
    ).fetchone()

    if not student:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Student not found."
        }), 404

    # Check book
    book = connection.execute(
        "SELECT * FROM books WHERE id = ?",
        (book_id,)
    ).fetchone()

    if not book:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Book not found."
        }), 404

    # Check availability
    if book["available"] <= 0:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Book is not available."
        }), 400

    # Check if student already has same book
    existing = connection.execute("""
        SELECT id
        FROM transactions
        WHERE student_id = ?
        AND book_id = ?
        AND status = 'Issued'
    """, (
        student_id,
        book_id
    )).fetchone()

    if existing:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Student already has this book."
        }), 400

    # Current date
    issue_date = date.today().isoformat()

    # Create transaction
    connection.execute("""
        INSERT INTO transactions
        (
            student_id,
            book_id,
            issue_date,
            due_date,
            fine,
            status
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        student_id,
        book_id,
        issue_date,
        due_date,
        0,
        "Issued"
    ))

    # Decrease available quantity
    connection.execute("""
        UPDATE books
        SET available = available - 1
        WHERE id = ?
    """, (book_id,))

    connection.commit()
    connection.close()

    return jsonify({
        "success": True,
        "message": "Book issued successfully."
    })


# ============================================================
# RETURN BOOK
# ============================================================

@app.route("/api/return/<int:transaction_id>", methods=["POST"])
@admin_required
def return_book(transaction_id):

    connection = get_db()

    transaction = connection.execute("""
        SELECT *
        FROM transactions
        WHERE id = ?
        AND status = 'Issued'
    """, (transaction_id,)).fetchone()

    if not transaction:

        connection.close()

        return jsonify({
            "success": False,
            "message": "Transaction not found."
        }), 404

    due_date = datetime.strptime(
        transaction["due_date"],
        "%Y-%m-%d"
    ).date()

    today = date.today()

    overdue_days = (
        today - due_date
    ).days

    if overdue_days < 0:
        overdue_days = 0

    fine = overdue_days * 5

    # Update transaction
    connection.execute("""
        UPDATE transactions

        SET
            return_date = ?,
            fine = ?,
            status = 'Returned'

        WHERE id = ?
    """, (
        today.isoformat(),
        fine,
        transaction_id
    ))

    # Increase book availability
    connection.execute("""
        UPDATE books
        SET available = available + 1
        WHERE id = ?
    """, (
        transaction["book_id"],
    ))

    connection.commit()
    connection.close()

    return jsonify({
        "success": True,
        "message": f"Book returned successfully. Fine: ₹{fine}",
        "fine": fine
    })


# ============================================================
# DASHBOARD STATISTICS
# ============================================================

@app.route("/api/dashboard", methods=["GET"])
@admin_required
def dashboard():

    connection = get_db()

    total_books = connection.execute("""
        SELECT COALESCE(SUM(quantity), 0)
        FROM books
    """).fetchone()[0]

    available_books = connection.execute("""
        SELECT COALESCE(SUM(available), 0)
        FROM books
    """).fetchone()[0]

    total_students = connection.execute("""
        SELECT COUNT(*)
        FROM students
    """).fetchone()[0]

    issued_books = connection.execute("""
        SELECT COUNT(*)
        FROM transactions
        WHERE status = 'Issued'
    """).fetchone()[0]

    connection.close()

    return jsonify({
        "total_books": total_books,
        "available_books": available_books,
        "total_students": total_students,
        "issued_books": issued_books
    })


# ============================================================
# START APPLICATION
# ============================================================
init_db()
if __name__ == "__main__":

    init_db()

    print("--------------------------------------")
    print(" Library Management System")
    print("--------------------------------------")
    print("Server running at:")
    print("http://127.0.0.1:5000")
    print("--------------------------------------")

    app.run(debug=True)