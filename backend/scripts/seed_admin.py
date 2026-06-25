from app.database import SessionLocal
from app.services.auth import ensure_demo_admin


def main() -> None:
    db = SessionLocal()
    try:
        user = ensure_demo_admin(db)
        print(f"demo admin ready: {user.username}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
