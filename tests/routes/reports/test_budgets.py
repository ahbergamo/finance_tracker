from datetime import date, datetime
import pytest
from app import db
from app.models.account import Account
from app.models.budget import Budget
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from tests.routes.utils import login


@pytest.fixture
def grocery_budget(app):
    """A $500 monthly grocery budget with $620 spent on the 1st of this month."""
    user = User.query.filter_by(username='user1').first()
    category = Category(name='Test Groceries', family_id=user.family_id)
    db.session.add(category)
    db.session.flush()
    budget = Budget(name='Grocery Store', amount=500, user_id=user.id)
    budget.categories = [category]
    db.session.add(budget)
    account = Account.query.filter_by(family_id=user.family_id).first()
    db.session.add(Transaction(
        user_id=user.id, category_id=category.id, account_id=account.id, amount=-620,
        description='Big shop', timestamp=datetime.combine(date.today().replace(day=1), datetime.min.time())
    ))
    db.session.commit()
    return category


def test_requires_login(client):
    response = client.get('/reports/budgets')
    assert response.status_code == 302
    assert '/login' in response.headers['Location']


def test_listed_in_reports_menu(client):
    login(client, 'user1', 'test123')
    assert 'href="/reports/budgets"' in client.get('/dashboard').get_data(as_text=True)


def test_without_budgets(client):
    login(client, 'user1', 'test123')
    html = client.get('/reports/budgets').get_data(as_text=True)
    assert 'No budgets cover these months' in html


def test_defaults_to_this_year(client, grocery_budget):
    login(client, 'user1', 'test123')
    html = client.get('/reports/budgets').get_data(as_text=True)
    this_month = date.today().strftime('%b %Y')
    assert 'Grocery Store' in html
    assert f'{this_month}</span> <small class="text-muted">(so far)</small>' in html
    assert '$620' in html
    assert '$120 over' in html
    assert f'January {date.today().year}' in html


def test_amount_links_to_its_transactions(client, grocery_budget):
    login(client, 'user1', 'test123')
    first = date.today().replace(day=1)
    html = client.get('/reports/budgets').get_data(as_text=True)
    link = f'/transactions?time_filter=custom&start_date={first}&end_date='
    assert link.replace('&', '&amp;') in html
    assert f'category_id={grocery_budget.id}' in html


def test_last_months_leave_out_the_current_month(client, grocery_budget):
    login(client, 'user1', 'test123')
    html = client.get('/reports/budgets?range=3').get_data(as_text=True)
    assert '(so far)' not in html
    assert '$620' not in html


def test_custom_months(client, grocery_budget):
    login(client, 'user1', 'test123')
    html = client.get('/reports/budgets?range=custom&start=2020-01&end=2020-02').get_data(as_text=True)
    assert 'Jan 2020' in html
    assert 'Feb 2020' in html
    assert 'Mar 2020' not in html


def test_custom_months_in_the_wrong_order(client, grocery_budget):
    login(client, 'user1', 'test123')
    html = client.get('/reports/budgets?range=custom&start=2020-05&end=2020-02').get_data(as_text=True)
    assert 'Pick a starting month that comes before the ending month.' in html
    assert f'January {date.today().year}' in html
