from datetime import datetime
import pytest
from app import db
from app.models.account import Account
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from tests.routes.utils import login


@pytest.fixture
def two_years(app):
    """Add one spending transaction in 2021 and one in 2022."""
    user = User.query.filter_by(username='user1').first()
    category = Category(name='Test Food', family_id=user.family_id)
    db.session.add(category)
    db.session.flush()
    account = Account.query.filter_by(family_id=user.family_id).first()
    for year, amount in ((2021, -1200), (2022, -1500)):
        db.session.add(Transaction(
            user_id=user.id, category_id=category.id, account_id=account.id, amount=amount,
            description=f'Groceries {year}', timestamp=datetime(year, 12, 31)
        ))
    db.session.commit()
    return category


def test_requires_login(client):
    response = client.get('/reports/compare-years')
    assert response.status_code == 302
    assert '/login' in response.headers['Location']


def test_without_enough_years(client):
    login(client, 'user1', 'test123')
    response = client.get('/reports/compare-years')
    assert response.status_code == 200
    assert b'at least two different years' in response.data


def test_defaults_to_the_two_newest_years(client, two_years):
    login(client, 'user1', 'test123')
    html = client.get('/reports/compare-years').get_data(as_text=True)
    assert '$1,200.00' in html
    assert '$1,500.00' in html
    assert '+$300.00' in html
    assert '+25%' in html


def test_amount_link_shows_the_transactions_behind_it(client, two_years):
    login(client, 'user1', 'test123')
    link = (f'/transactions?category_id={two_years.id}&time_filter=custom'
            '&start_date=2021-01-01&end_date=2021-12-31')
    html = client.get('/reports/compare-years').get_data(as_text=True)
    assert link.replace('&', '&amp;') in html
    html = client.get(link).get_data(as_text=True)
    assert 'Groceries 2021' in html
    assert 'Groceries 2022' not in html


@pytest.mark.parametrize('query', [
    'first_year=2021&second_year=2021',
    'first_year=1999&second_year=2022',
    'first_year=abc&second_year=2022',
])
def test_invalid_years_fall_back_with_a_message(client, two_years, query):
    login(client, 'user1', 'test123')
    response = client.get(f'/reports/compare-years?{query}')
    assert response.status_code == 200
    assert b'Pick two different years' in response.data
    assert b'$1,200.00' in response.data
