from app.db.database import engine, Base
from app.db import models  # noqa — registers all models
from passlib.context import CryptContext
from sqlalchemy.orm import Session
from app.db.models import User, UserRole
import uuid

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def create_tables():
    """Create all tables in PostgreSQL."""
    print("[TrustNet] Creating database tables...")
    Base.metadata.create_all(bind=engine)
    print("[TrustNet] Tables created ✓")


def seed_default_users():
    """Create default users for each role."""
    db = Session(engine)

    default_users = [
        {
            "email":     "admin@trustnet.com",
            "full_name": "System Admin",
            "password":  "Admin@123",
            "role":      UserRole.system_admin,
            "branch":    "HQ"
        },
        {
            "email":     "officer@trustnet.com",
            "full_name": "Bank Officer",
            "password":  "Officer@123",
            "role":      UserRole.bank_officer,
            "branch":    "Mumbai Main Branch"
        },
        {
            "email":     "analyst@trustnet.com",
            "full_name": "Fraud Analyst",
            "password":  "Analyst@123",
            "role":      UserRole.fraud_analyst,
            "branch":    "HQ"
        },
        {
            "email":     "auditor@trustnet.com",
            "full_name": "Auditor",
            "password":  "Auditor@123",
            "role":      UserRole.auditor,
            "branch":    "HQ"
        }
    ]

    for u in default_users:
        existing = db.query(User).filter(User.email == u["email"]).first()
        if not existing:
            user = User(
                id=str(uuid.uuid4()),
                email=u["email"],
                full_name=u["full_name"],
                hashed_password=pwd_context.hash(u["password"]),
                role=u["role"],
                branch=u["branch"]
            )
            db.add(user)
            print(f"[TrustNet] Created user: {u['email']} ({u['role']})")

    db.commit()
    db.close()
    print("[TrustNet] Default users seeded ✓")


if __name__ == "__main__":
    create_tables()
    seed_default_users()