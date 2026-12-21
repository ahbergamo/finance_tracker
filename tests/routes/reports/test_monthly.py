from tests.routes.utils import login


def test_monthly_spending_report(client):
    """
    Test that the monthly spending report loads correctly when a date range is provided.
    Instead of using a 'year' filter, we pass specific start_date and end_date parameters.
    """
    # Log in as the seeded user.
    login(client, "user1", "test123")

    # Use a specific date range for the report.
    params = "start_date=2022-01-01&end_date=2022-12-31"
    response = client.get(f"/reports/monthly?{params}", follow_redirects=True)
    assert response.status_code == 200

    # Check for the expected page title.
    assert b"Monthly Spending Report" in response.data

    # Verify that a canvas element exists (indicating that the chart is rendered).
    assert b"<canvas" in response.data


def test_category_filter_lists_only_spending_categories_in_order(client, app):
    """Income, transfer-only and empty categories stay out of the filter; the rest are alphabetical."""
    from datetime import datetime
    from app import db
    from app.models.account import Account
    from app.models.category import Category
    from app.models.transaction import Transaction
    from app.models.user import User
    with app.app_context():
        user = User.query.filter_by(username='user1').first()
        account = Account.query.filter_by(family_id=user.family_id).first()
        names = ['Zoo Trips', 'Apples', 'Paycheck Test', 'Moving Money', 'Never Used']
        cats = {n: Category(name=n, family_id=user.family_id) for n in names}
        db.session.add_all(cats.values())
        db.session.flush()
        for name, amount, transfer in (('Zoo Trips', -20, False), ('Apples', -5, False),
                                       ('Paycheck Test', 1000, False), ('Moving Money', -300, True)):
            db.session.add(Transaction(user_id=user.id, category_id=cats[name].id, account_id=account.id,
                                       amount=amount, description=name, timestamp=datetime(2024, 5, 1),
                                       is_transfer=transfer))
        db.session.commit()
    login(client, 'user1', 'test123')

    page = client.get('/reports/monthly').get_data(as_text=True)
    select = page[page.index('id="category_id"'):page.index('</select>', page.index('id="category_id"'))]

    assert 'Apples' in select and 'Zoo Trips' in select
    assert select.index('Apples') < select.index('Zoo Trips')
    for name in ('Paycheck Test', 'Moving Money', 'Never Used'):
        assert name not in select
