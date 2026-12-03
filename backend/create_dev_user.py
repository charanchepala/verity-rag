
from app.database import SessionLocal
from app.models import User

db = SessionLocal()

try:
    email = "dev@verityrag.local"

    user = db.query(User).filter_by(email=email).first()

    if user:
        print("Development user already exists.")
        print("User ID:", user.id)

    else:
        user = User(
            email=email,
            hashed_password="DISABLED_DEV_ACCOUNT_NO_LOGIN"
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        print("Development user created.")
        print("User ID:", user.id)

except Exception:
    db.rollback()
    raise

finally:
    db.close()
