import datetime
import html
import re

import pytest

from app import db
from app.models.account import Account
from app.models.budget import Budget
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from tests.routes.utils import login


def test_dashboard_view(client):
    """
    Test that the dashboard loads and displays expected elements.
    """
    # Log in as a seeded user ("user1" with password "test123")
    login(client, "user1", "test123")

    response = client.get("/dashboard")
    assert response.status_code == 200
    # Check for some text that should appear on the dashboard.
    # For example, if your template renders "FRacker" in the navbar or header.
    assert b"FRacker" in response.data
    # Optionally, check for financial data labels
    assert b"Total Income" in response.data or b"Income" in response.data


def test_set_chart_slices(client):
    """
    Test that updating chart slice settings via POST to /set_chart_slices
    updates the session and redirects back to the dashboard with a flash message.
    """
    # Log in as a seeded user.
    login(client, "user1", "test123")

    # Send a POST request with a new income chart slice setting.
    data = {"top_n_income": "5"}
    response = client.post("/set_chart_slices", data=data, follow_redirects=True)

    assert response.status_code == 200
    # Check that the success flash message is present.
    assert b"Income chart slice settings updated." in response.data


def test_dashboard_includes_net_worth_card(client):
    """
    Test that the dashboard includes the Net Worth Summary card.
    """
    login(client, "user1", "test123")

    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"Net Worth Summary" in response.data
    assert b"Assets" in response.data
    assert b"Liabilities" in response.data


def test_dashboard_includes_retirement_card(client):
    """
    Test that the dashboard includes the Retirement Accounts card.
    """
    login(client, "user1", "test123")

    response = client.get("/dashboard")
    assert response.status_code == 200
    assert b"Retirement Accounts" in response.data


@pytest.mark.parametrize("card_id, sign", [("card-incomeCategoriesList", 1), ("card-expenseCategoriesList", -1)])
def test_dashboard_category_lists_show_largest_first(client, card_id, sign):
    """
    Test that the income and expense lists hold the largest categories, biggest at the top,
    even when the largest were created last and there are more categories than the list shows.
    """
    user = User.query.filter_by(username="user1").first()
    account = Account.query.filter_by(family_id=user.family_id).first()
    for i in range(1, 13):
        category = Category(name=f"Sorted{i:02d}", family_id=user.family_id)
        db.session.add(category)
        db.session.flush()
        db.session.add(Transaction(amount=sign * i * 100000, description="sort test", timestamp=datetime.datetime.now(),
                                   user_id=user.id, category_id=category.id, account_id=account.id))
    db.session.commit()
    login(client, "user1", "test123")

    html = client.get("/dashboard").get_data(as_text=True)
    card = html.split(f'id="{card_id}"')[1].split('class="dashboard-card"')[0]

    assert re.findall(r"Sorted\d\d", card) == [f"Sorted{i:02d}" for i in range(12, 2, -1)]


def test_dashboard_budget_links_to_its_transactions(client):
    """
    Test that each budget links to its own categories and dates, and that the linked page shows only those.
    """
    user = User.query.filter_by(username="user1").one()
    account = Account.query.filter_by(family_id=user.family_id).first()
    food, gas, other = (Category(name=name, family_id=user.family_id) for name in ("Test Food", "Test Gas", "Test Other"))
    db.session.add_all([food, gas, other])
    today = datetime.date.today()
    month = {"start_date": datetime.date(2024, 2, 1), "end_date": datetime.date(2024, 2, 29)}
    db.session.add_all([
        Budget(name="One", amount=100, user_id=user.id, categories=[food], **month),
        Budget(name="Two", amount=100, user_id=user.id, categories=[food, gas], **month),
        Budget(name="Monthly", amount=100, user_id=user.id, categories=[food]),
        Budget(name="No categories", amount=100, user_id=user.id, **month),
    ])
    for category, day, description in ((food, (2024, 2, 29), "Food in month"), (gas, (2024, 2, 1), "Gas in month"),
                                       (other, (2024, 2, 1), "Other in month"), (food, (2024, 3, 1), "Food next month"),
                                       (food, (today.year, today.month, 1), "Food this month")):
        db.session.add(Transaction(amount=-10, description=description, timestamp=datetime.datetime(*day),
                                   user_id=user.id, category=category, account_id=account.id))
    db.session.commit()
    login(client, "user1", "test123")

    page = client.get("/dashboard").get_data(as_text=True)
    card = page.split('id="card-budgetActual"')[1].split('id="card-recentTransactions"')[0]
    links = {name: html.unescape(link) for link, name in re.findall(r'<a href="([^"]+)" class="list-group-item.*?<strong>(.*?)</strong>', card, re.S)}

    def shown(name):
        linked_page = client.get(links[name]).get_data(as_text=True)
        return {text for text in ("Food in month", "Gas in month", "Other in month", "Food next month", "Food this month") if text in linked_page}

    assert shown("One") == {"Food in month"}
    assert shown("Two") == {"Food in month", "Gas in month"}
    assert shown("Monthly") == {"Food this month"}
    assert links["No categories"] == "/budgets"


def test_pages_have_a_home_screen_icon(client):
    """
    Test that the iPhone home screen icon is linked and can be loaded without logging in.
    """
    page = client.get("/login").get_data(as_text=True)
    icon = client.get(re.search(r'rel="apple-touch-icon" href="([^"]+)"', page).group(1))
    assert icon.status_code == 200
    assert icon.mimetype == "image/png"


def test_net_worth_card_leads_with_net_worth_and_colors_what_is_owed(client, app):
    """Net worth comes first. Owned amounts are green, owed amounts red, and debts show without a minus sign."""
    with app.app_context():
        card = Account.query.filter_by(name="Chase Prime Credit").first()
        card.initial_balance = -2500
        db.session.add(Account(name="House Loan", account_type="loan", initial_balance=150000,
                               family_id=card.family_id))
        db.session.commit()
    login(client, "user1", "test123")

    page = client.get("/dashboard").get_data(as_text=True)
    section = page[page.index('id="card-netWorth"'):page.index('id="card-retirement"')]
    lines = {label: (cls, value) for label, cls, value in
             re.findall(r'<span>([^<]+)</span>\s*<span class="([^"]*)">([^<]+)</span>', section)}

    assert lines["Credit Cards"] == ("text-danger", "$2,500")
    assert lines["Loans"] == ("text-danger", "$150,000")
    assert lines["Retirement"] == ("text-success", "$50,000")
    assert lines["Checking"] == ("", "$0")  # a zero balance has no colour
    assert "$-" not in section
    assert section.index("Net Worth</h6>") < section.index("Assets</h6>")
    # 50,000 + 25,000 owned, 2,500 + 150,000 owed
    assert re.search(r'text-danger">\s*-\$77,500\s*</div>', section)
