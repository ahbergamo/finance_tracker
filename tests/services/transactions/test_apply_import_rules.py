from datetime import datetime

import pytest
from flask_login import login_user

from app import db
from app.models.account import Account
from app.models.category import Category
from app.models.import_rule import ImportRule
from app.models.user import User
from app.services.transactions.import_transaction import apply_import_rules


@pytest.fixture
def card(app):
    """A logged-in family member and an account with no rules of its own yet."""
    with app.test_request_context():
        user = User.query.filter_by(username="user1").one()
        login_user(user)
        account = Account(name="Rule Order Card", category_field="Category", date_field="Date",
                          amount_field="Amount", description_field="Description",
                          family_id=user.family_id, account_type="credit_card")
        db.session.add(account)
        db.session.commit()
        yield account


def add_rule(account, field, pattern, category_name, is_transfer=False):
    category = Category.query.filter_by(name=category_name, family_id=account.family_id).first()
    if not category:
        category = Category(name=category_name, family_id=account.family_id)
        db.session.add(category)
        db.session.flush()
    db.session.add(ImportRule(account_type=account.name, field_to_match=field, match_pattern=pattern,
                              override_category_id=category.id, is_transfer=is_transfer,
                              family_id=account.family_id))
    db.session.commit()


def run(account, *rows):
    day = datetime(2026, 1, 5)
    data = [(day, description, amount, category) for description, amount, category in rows]
    return [(row["category_field"], row["is_transfer"]) for row in apply_import_rules(data, account)]


def test_newer_rule_decides_when_two_rules_match(card):
    add_rule(card, "Description", "VENMO", "Zelle Payments")
    add_rule(card, "Description", "CASHOUT", "Misc Income")

    assert run(card, ("VENMO   CASHOUT", 120.0, "MISC_CREDIT"),
               ("VENMO   PAYMENT", -40.0, "MISC_DEBIT")) == [("Misc Income", False), ("Zelle Payments", False)]


def test_category_rule_sees_the_category_an_earlier_rule_picked(card):
    """A card payment and a refund share the bank's category; only the refund should follow the category rule."""
    add_rule(card, "Description", "INTERNET PAYMENT", "Credit Card Payment", is_transfer=True)
    add_rule(card, "Category", "Payments and Credits", "Shopping")

    results = run(card, ("INTERNET PAYMENT - THANK YOU", 500.0, "Payments and Credits"),
                  ("AMAZON.COM REFUND", 24.0, "Payments and Credits"))
    assert results == [("Credit Card Payment", True), ("Shopping", False)]
