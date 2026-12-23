from App import get_db
from werkzeug.security import generate_password_hash
from getpass import getpass

username = input("Enter student username: ")
new_password = getpass("Enter new password: ")

connection = get_db()

user = connection.execute(
    "SELECT id, role FROM users WHERE username = ?",
    (username,)
).fetchone()

if not user:
    print("Username not found.")
elif user["role"] != "student":
    print("This username is not a student account.")
else:
    hashed_password = generate_password_hash(new_password)

    connection.execute(
        "UPDATE users SET password = ? WHERE username = ?",
        (hashed_password, username)
    )

    connection.commit()
    print("Student password updated successfully!")

connection.close()