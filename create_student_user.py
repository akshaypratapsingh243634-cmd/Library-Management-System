from App import get_db, init_db
from werkzeug.security import generate_password_hash
from getpass import getpass

init_db()

connection = get_db()

students = connection.execute(
    "SELECT id, name, email FROM students ORDER BY id"
).fetchall()

if not students:
    print("No students found in the database.")
    connection.close()
    exit()

print("\nAvailable Students:")
print("-------------------")

for student in students:
    print(
        f"ID: {student['id']} | "
        f"Name: {student['name']} | "
        f"Email: {student['email']}"
    )

student_id = input("\nEnter the Student ID: ")
username = input("Enter username for this student: ")
password = getpass("Enter password: ")

student = connection.execute(
    "SELECT id FROM students WHERE id = ?",
    (student_id,)
).fetchone()

if not student:
    print("Student ID not found.")
else:
    existing_user = connection.execute(
        "SELECT id FROM users WHERE username = ?",
        (username,)
    ).fetchone()

    if existing_user:
        print("This username already exists.")
    else:
        hashed_password = generate_password_hash(password)

        connection.execute(
            """
            INSERT INTO users
            (username, password, role, student_id)
            VALUES (?, ?, ?, ?)
            """,
            (username, hashed_password, "student", student_id)
        )

        connection.commit()

        print("\nStudent account created successfully!")

connection.close()