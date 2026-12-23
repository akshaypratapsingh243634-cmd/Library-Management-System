from App import get_db, init_db
from werkzeug.security import generate_password_hash

init_db()

username = input("Enter admin username: ")
password = input("Enter admin password: ")

connection = get_db()

existing_admin = connection.execute(
    "SELECT id FROM users WHERE username = ?",
    (username,)
).fetchone()

if existing_admin:
    print("This username already exists.")
else:
    hashed_password = generate_password_hash(password)

    connection.execute(
        """
        INSERT INTO users (username, password, role)
        VALUES (?, ?, ?)
        """,
        (username, hashed_password, "admin")
    )

    connection.commit()
    print("Admin account created successfully!")

connection.close()