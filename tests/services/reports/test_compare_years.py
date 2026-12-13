from datetime import date, datetime
import pytest
from app import db
from app.models.account import Account
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.services.reports.compare_years import compare_years, get_available_years, get_period


@pytest.fixture
def add_transaction(app):
    """Return a function that adds a transaction for a seeded user, creating the category if needed."""
    def _add(when, amount, category_name, username='user1', is_transfer=False):
        user = User.query.filter_by(username=username).first()
        category = Category.query.filter_by(name=category_name, family_id=user.family_id).first()
        if not category:
            category = Category(name=category_name, family_id=user.family_id)
            db.session.add(category)
            db.session.flush()
        account = Account.query.filter_by(family_id=user.family_id).first()
        db.session.add(Transaction(
            user_id=user.id, category_id=category.id, account_id=account.id, amount=amount,
            description='Test', timestamp=when, is_transfer=is_transfer
        ))
        db.session.commit()
    return _add


def user_ids(*usernames):
    return [user.id for user in User.query.filter(User.username.in_(usernames))]


def rows_by_name(rows):
    return {row['name']: row for row in rows}


def test_same_dates_stop_at_newest_transaction_of_current_year(add_transaction):
    add_transaction(datetime(2023, 3, 10), -100, 'Test Food')
    add_transaction(datetime(2023, 6, 15, 18, 30), -50, 'Test Food')  # last included day, with a time
    add_transaction(datetime(2023, 6, 16), -999, 'Test Food')  # past the cutoff
    add_transaction(datetime(2024, 6, 15), -300, 'Test Food')

    result = compare_years(user_ids('user1'), 2023, 2024, today=date(2024, 7, 20))

    assert result['periods'] == [(date(2023, 1, 1), date(2023, 6, 15)), (date(2024, 1, 1), date(2024, 6, 15))]
    food = rows_by_name(result['spending'])['Test Food']
    assert (food['first'], food['second'], food['change'], food['percent']) == (150, 300, 150, 100)


def test_full_years_ignore_the_cutoff(add_transaction):
    add_transaction(datetime(2023, 12, 31, 23, 0), -100, 'Test Food')
    add_transaction(datetime(2024, 6, 15), -50, 'Test Food')

    result = compare_years(user_ids('user1'), 2023, 2024, same_dates=False, today=date(2024, 7, 20))

    assert result['spending_total']['first'] == 100
    assert result['spending_total']['percent'] == -50


def test_past_years_compare_in_full(add_transaction):
    add_transaction(datetime(2022, 12, 30), -10, 'Test Food')
    add_transaction(datetime(2023, 2, 1), -20, 'Test Food')

    result = compare_years(user_ids('user1'), 2022, 2023, today=date(2024, 7, 20))

    assert result['periods'][1] == (date(2023, 1, 1), date(2023, 12, 31))
    assert result['spending_total']['first'] == 10


def test_refunds_transfers_income_and_order(add_transaction):
    add_transaction(datetime(2022, 2, 1), -100, 'Test Small')
    add_transaction(datetime(2023, 2, 1), -110, 'Test Small')
    add_transaction(datetime(2022, 2, 1), -500, 'Test Big')
    add_transaction(datetime(2023, 2, 1), -200, 'Test Big')
    add_transaction(datetime(2023, 2, 5), 50, 'Test Big')  # refund
    add_transaction(datetime(2023, 2, 1), -40, 'Test New')
    add_transaction(datetime(2022, 2, 1), 1000, 'Test Pay')
    add_transaction(datetime(2023, 2, 1), 1500, 'Test Pay')
    add_transaction(datetime(2023, 2, 1), -9999, 'Test Moved', is_transfer=True)

    result = compare_years(user_ids('user1'), 2022, 2023, today=date(2024, 7, 20))

    assert [row['name'] for row in result['spending']] == ['Test Big', 'Test New', 'Test Small']
    assert [row['name'] for row in result['income']] == ['Test Pay']
    spending = rows_by_name(result['spending'])
    assert spending['Test Big']['second'] == 150
    assert spending['Test New']['percent'] is None
    assert str(spending['Test New']['first']) == '0.0'
    assert result['spending_total']['first'] == 600
    assert result['spending_total']['second'] == 300
    assert result['income_total']['change'] == 500


def test_only_the_given_users_are_counted(add_transaction):
    add_transaction(datetime(2022, 2, 1), -10, 'Test Food')
    add_transaction(datetime(2023, 2, 1), -10, 'Test Food', username='user2')
    other = User(username='outsider', email='outsider@example.com',
                 family_id=User.query.filter(~User.username.in_(['user1', 'user2'])).first().family_id)
    other.set_password('test123')
    db.session.add(other)
    db.session.commit()
    add_transaction(datetime(2021, 2, 1), -5000, 'Test Food', username='outsider')
    add_transaction(datetime(2023, 2, 1), -5000, 'Test Food', username='outsider')

    family = user_ids('user1', 'user2')

    assert get_available_years(family) == [2023, 2022]
    assert compare_years(family, 2022, 2023, today=date(2024, 7, 20))['spending_total']['second'] == 10


def test_leap_day_cutoff_uses_feb_28_in_other_years():
    assert get_period(2024, 2, 29)[1] == date(2024, 2, 29)
    assert get_period(2023, 2, 29)[1] == date(2023, 2, 28)
