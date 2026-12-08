import getpass

from app.database import SessionLocal
from app.models import User
from app.utils.security import hash_password

email = input("Email: ").strip().lower()
name = input("Full name: ").strip()
role = input("Role (doctor/admin) [doctor]: ").strip() or "doctor"
password = getpass.getpass("Password: ")
if len(password.encode("utf-8")) > 72:
    raise SystemExit("Password must be 72 bytes or fewer")

db = SessionLocal()
try:
    if db.query(User).filter(User.email == email).first():
        raise SystemExit("A user with this email already exists")
    db.add(User(email=email, full_name=name, role=role,
                hashed_password=hash_password(password), is_active=True))
    db.commit()
    print("User created.")
finally:
    db.close()