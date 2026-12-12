
from app import query
from werkzeug.security import generate_password_hash

accounts = [
    ("Administrator", "admin", "admin123", "admin"),
    ("Lab Staff", "staff", "staff123", "staff"),
]

for name, username, password, role in accounts:
    existing = query(
        "SELECT id FROM users WHERE username=%s",
        (username,),
        "one"
    )

    if existing:
        query(
            """UPDATE users
               SET name=%s, password_hash=%s, role=%s, active=TRUE
               WHERE username=%s""",
            (name, generate_password_hash(password), role, username)
        )
        print(f"Updated account: {username}")
    else:
        query(
            """INSERT INTO users
               (name, username, password_hash, role, active)
               VALUES (%s,%s,%s,%s,TRUE)""",
            (name, username, generate_password_hash(password), role)
        )
        print(f"Created account: {username}")

print("Demo account setup complete.")
