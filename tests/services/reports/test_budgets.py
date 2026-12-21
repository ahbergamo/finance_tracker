from datetime import date, datetime
import pytest
from app import db
from app.models.account import Account
from app.models.budget import Budget
from app.models.category import Category
from app.models.family import Family
from app.models.transaction import Transaction
from app.models.user import User
from app.services.reports.budgets import add_months, budget_history, get_range


@pytest.fixture
def family(app):
    """Return helpers that add categories, budgets and transactions for the seeded family."""
    user1 = User.query.filter_by(username='user1').first()
    user2 = User.query.filter_by(username='user2').first()
    account = Account.query.filter_by(family_id=user1.family_id).first()

    class Helpers:
        user_ids = [user1.id, user2.id]

        @staticmethod
        def category(name, family_id=user1.family_id):
            category = Category(name=name, family_id=family_id)
            db.session.add(category)
            db.session.commit()
            return category

        @staticmethod
        def budget(name, amount, categories, start_date=None, end_date=None, user=user1):
            budget = Budget(name=name, amount=amount, user_id=user.id, start_date=start_date, end_date=end_date)
            budget.categories = categories
            db.session.add(budget)
            db.session.commit()
            return budget

        @staticmethod
        def spend(when, amount, category, user=user1):
            db.session.add(Transaction(
                user_id=user.id, category_id=category.id, account_id=account.id,
                amount=amount, description='Test', timestamp=when
            ))
            db.session.commit()

    return Helpers


def test_add_months_crosses_years():
    assert add_months(date(2026, 11, 1), 3) == date(2027, 2, 1)
    assert add_months(date(2026, 2, 1), -3) == date(2025, 11, 1)


@pytest.mark.parametrize('key, expected', [
    ('ytd', (date(2026, 1, 1), date(2026, 3, 1))),
    ('3', (date(2025, 12, 1), date(2026, 2, 1))),  # finished months only
    ('6', (date(2025, 9, 1), date(2026, 2, 1))),
    ('12', (date(2025, 3, 1), date(2026, 2, 1))),
    ('last_year', (date(2025, 1, 1), date(2025, 12, 1))),
    ('unknown', None),
])
def test_get_range(key, expected):
    assert get_range(key, date(2026, 3, 15)) == expected


def test_get_range_custom():
    today = date(2026, 3, 15)
    assert get_range('custom', today, '2025-06', '2025-08') == (date(2025, 6, 1), date(2025, 8, 1))
    assert get_range('custom', today, '2025-08', '2025-06') is None
    assert get_range('custom', today, 'June', '2025-08') is None
    assert get_range('custom', today) is None


def test_monthly_budget_gets_a_row_per_month(family):
    groceries = family.category('Test Groceries')
    family.budget('Grocery Store', 500, [groceries])
    family.spend(datetime(2026, 1, 1), -300, groceries)
    family.spend(datetime(2026, 1, 31, 18, 45), -150, groceries)  # last day of the month, with a time
    family.spend(datetime(2026, 2, 10), -700, groceries)
    family.spend(datetime(2026, 2, 12), 40, groceries)  # refund
    family.spend(datetime(2026, 3, 3), -200, groceries, user=User.query.filter_by(username='user2').first())
    family.spend(datetime(2026, 4, 1), -999, groceries)  # after the range

    result = budget_history(family.user_ids, date(2026, 1, 1), date(2026, 3, 1), today=date(2026, 3, 15))

    assert len(result) == 1
    rows = result[0]['rows']
    assert [row['label'] for row in rows] == ['Jan 2026', 'Feb 2026', 'Mar 2026']
    assert [row['spent'] for row in rows] == [450, 660, 200]
    assert [row['left'] for row in rows] == [50, -160, 300]
    assert [row['under'] for row in rows] == [True, False, True]
    assert [row['finished'] for row in rows] == [True, True, False]
    assert (rows[1]['start'], rows[1]['end']) == (date(2026, 2, 1), date(2026, 2, 28))
    assert result[0]['summary'] == {
        'spent': 1310, 'limit': 1500, 'left': 190,
        'average': 555,  # finished months only
        'finished_count': 2, 'under_count': 1,
    }


def test_budget_with_several_categories_adds_them_up(family):
    food = family.category('Test Food')
    coffee = family.category('Test Coffee')
    other = family.category('Test Other')
    family.budget('Eating Out', 300, [food, coffee])
    family.spend(datetime(2026, 1, 5), -100, food)
    family.spend(datetime(2026, 1, 6), -25, coffee)
    family.spend(datetime(2026, 1, 7), -500, other)

    result = budget_history(family.user_ids, date(2026, 1, 1), date(2026, 1, 1), today=date(2026, 3, 15))

    assert result[0]['rows'][0]['spent'] == 125
    assert result[0]['categories'] == 'Test Coffee, Test Food'


def test_dated_budget_shows_its_own_period_when_it_overlaps(family):
    trips = family.category('Test Travel')
    family.budget('Summer Trip', 2000, [trips], date(2025, 6, 1), date(2025, 8, 31))
    family.spend(datetime(2025, 5, 31), -999, trips)  # before the budget
    family.spend(datetime(2025, 6, 10), -800, trips)
    family.spend(datetime(2025, 8, 31), -400, trips)

    overlapping = budget_history(family.user_ids, date(2025, 8, 1), date(2025, 10, 1), today=date(2026, 3, 15))
    outside = budget_history(family.user_ids, date(2025, 9, 1), date(2025, 10, 1), today=date(2026, 3, 15))

    assert len(overlapping) == 1
    assert overlapping[0]['repeats_monthly'] is False
    (row,) = overlapping[0]['rows']
    assert (row['label'], row['spent'], row['left'], row['finished']) == ('2025-06-01 to 2025-08-31', 1200, 800, True)
    assert outside == []


def test_only_the_familys_budgets_and_spending_count(family):
    groceries = family.category('Test Groceries')
    family.budget('Grocery Store', 500, [groceries])
    family.spend(datetime(2026, 1, 5), -100, groceries)

    other_family = Family(name='Other Family')
    db.session.add(other_family)
    db.session.commit()
    outsider = User(username='outsider', email='outsider@example.com', family_id=other_family.id)
    outsider.set_password('test123')
    db.session.add(outsider)
    db.session.commit()
    family.budget('Their Budget', 100, [family.category('Theirs', other_family.id)], user=outsider)
    family.spend(datetime(2026, 1, 6), -50, groceries, user=outsider)

    result = budget_history(family.user_ids, date(2026, 1, 1), date(2026, 1, 1), today=date(2026, 3, 15))

    assert [budget['name'] for budget in result] == ['Grocery Store']
    assert result[0]['rows'][0]['spent'] == 100


def test_budget_without_categories(family):
    family.budget('Empty', 100, [])

    result = budget_history(family.user_ids, date(2026, 1, 1), date(2026, 1, 1), today=date(2026, 3, 15))

    assert result[0]['rows'][0]['spent'] == 0
    assert result[0]['categories'] == ''
