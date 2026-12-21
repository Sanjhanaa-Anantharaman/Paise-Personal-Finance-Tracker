import hashlib
import os
from datetime import date

from sqlalchemy import select

from app.core.config import settings
from app.core.security import hash_password
from app.db.base import SessionLocal
from app.models.account import AccountModel
from app.models.budget import BudgetModel
from app.models.category import CategoryModel
from app.models.transaction import TransactionModel
from app.models.user import UserModel
from app.schemas.user import UserCreate


def month_start(months_ago: int) -> date:
    today = date.today()
    month_index = today.year * 12 + today.month - 1 - months_ago
    return date(month_index // 12, month_index % 12 + 1, 1)


def seed_demo() -> None:
    email = settings.demo_account_email
    password = os.environ.get("DEMO_ACCOUNT_PASSWORD")
    if not email or not password:
        raise SystemExit(
            "Set DEMO_ACCOUNT_EMAIL and DEMO_ACCOUNT_PASSWORD before seeding."
        )
    credentials = UserCreate(email=email, password=password)

    with SessionLocal.begin() as db:
        existing = db.scalar(
            select(UserModel).where(UserModel.email == credentials.email)
        )
        if existing is not None:
            raise RuntimeError(
                "The demo account already exists; refusing to change its data."
            )

        user = UserModel(
            email=credentials.email,
            password_hashed=hash_password(credentials.password),
        )
        db.add(user)
        db.flush()

        account = AccountModel(
            user_id=user.id,
            name="Demo Everyday Account",
            bank_name="Sample Bank",
        )
        db.add(account)
        db.flush()

        category_names = (
            "Income",
            "Housing & Utilities",
            "Groceries",
            "Food & Dining",
            "Transport",
            "Entertainment",
            "Shopping",
            "Healthcare",
        )
        categories = {
            name: CategoryModel(user_id=user.id, name=name) for name in category_names
        }
        db.add_all(categories.values())
        db.flush()

        recurring_items = (
            ("Sample Salary", "Income", 30_000_000, 1),
            ("Demo Apartment Rent", "Housing & Utilities", -12_500_000, 2),
            ("Demo Metro Pass", "Transport", -75_000, 14),
            ("StreamBox Sample Subscription", "Entertainment", -15_900, 17),
        )
        monthly_items = (
            ("Sample Market Groceries", "Groceries", -340_000, 8),
            ("Demo Cafe", "Food & Dining", -140_000, 12),
            ("Sample Electricity", "Housing & Utilities", -175_000, 20),
            ("Demo Retail", "Shopping", -200_000, 24),
        )
        for months_ago in range(4):
            first_day = month_start(months_ago)
            month_items = list(recurring_items) + list(monthly_items)
            if months_ago == 0:
                month_items.extend(
                    (
                        ("Sample Market Groceries", "Groceries", -140_000, 10),
                        ("Demo Cafe", "Food & Dining", -125_000, 15),
                        ("Demo Retail", "Shopping", -295_000, 26),
                        ("Sample Pharmacy", "Healthcare", -120_000, 27),
                    )
                )
            for description, category, amount, day in month_items:
                booked_date = first_day.replace(day=day)
                fingerprint = f"demo|{booked_date.isoformat()}|{description}|{amount}"
                db.add(
                    TransactionModel(
                        account_id=account.id,
                        booked_date=booked_date,
                        amount_paise=amount,
                        description_raw=description,
                        merchant_clean=description,
                        predicted_category=category,
                        corrected_category=None,
                        confidence=1.0,
                        needs_review=False,
                        category_id=categories[category].id,
                        category_source="demo",
                        balance_paise=None,
                        dedupe_hash=hashlib.sha256(fingerprint.encode()).hexdigest(),
                    )
                )

        budgets = (
            ("Groceries", 600_000),
            ("Food & Dining", 200_000),
            ("Housing & Utilities", 15_000_000),
            ("Transport", 200_000),
            ("Entertainment", 200_000),
            ("Shopping", 400_000),
            ("Healthcare", 300_000),
        )
        db.add_all(
            BudgetModel(user_id=user.id, category=category, monthly_limit=limit)
            for category, limit in budgets
        )

    print(f"Seeded read-only demo account {credentials.email!s}.")


if __name__ == "__main__":
    seed_demo()
