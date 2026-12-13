import datetime
import re

import pytest

from app import db
from app.models.account import Account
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
