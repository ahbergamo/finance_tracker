import os
import pytest
import sqlalchemy as sa
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from flask_migrate import downgrade, upgrade
from app import create_app, db

MIGRATIONS = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'migrations')
VERSION_1_1_0 = '615f3ee0a9d2'


@pytest.fixture
def empty_db(tmp_path):
    """An app whose database has no tables yet."""
    app = create_app({"SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path}/test.db", "TESTING": True})
    with app.app_context():
        yield
        db.session.remove()
        db.engine.dispose()


def run(sql):
    with db.engine.begin() as connection:
        result = connection.execute(sa.text(sql))
        return result.fetchall() if result.returns_rows else None


def schema_differences():
    with db.engine.connect() as connection:
        return compare_metadata(MigrationContext.configure(connection), db.metadata)


def test_new_database_matches_the_models(empty_db):
    upgrade(directory=MIGRATIONS)
    assert schema_differences() == []


def test_upgrade_from_1_1_0_keeps_data_and_sets_account_types(empty_db):
    expected = {
        'My Bank': ('checking', None),
        'US Bank Savings': ('savings', None),
        'Discover Credit': ('credit_card', None),
        'Store Card': ('credit_card', None),  # recognized by positive_expense
        '401k Account': ('retirement', 'traditional_401k'),
        'Traditional IRA': ('retirement', 'traditional_ira'),
        'Roth IRA': ('retirement', 'roth_ira'),
        '403b Account': ('retirement', '403b'),
    }
    upgrade(directory=MIGRATIONS, revision=VERSION_1_1_0)
    run("INSERT INTO family (id, name) VALUES (1, 'Test')")
    run("INSERT INTO user (id, username, email, password_hash, family_id) VALUES (1, 'u', 'u@example.com', 'x', 1)")
    run("INSERT INTO category (id, name, family_id) VALUES (1, 'Food', 1)")
    for number, name in enumerate(expected, start=1):
        run("INSERT INTO account_types (id, name, category_field, date_field, amount_field, description_field, family_id, positive_expense) "
            f"VALUES ({number}, '{name}', 'Category', 'Date', 'Amount', 'Description', 1, {int(name in ('Discover Credit', 'Store Card'))})")
        run("INSERT INTO \"transaction\" (amount, description, timestamp, user_id, category_id, account_id, is_transfer) "
            f"VALUES (-{number}, 'Test', '2025-01-01 00:00:00', 1, 1, {number}, 0)")

    upgrade(directory=MIGRATIONS)

    assert schema_differences() == []
    rows = run("SELECT name, account_type, retirement_type, initial_balance, date_field FROM accounts")
    assert {row[0]: (row[1], row[2]) for row in rows} == expected
    assert {(row[3], row[4]) for row in rows} == {(0, 'Date')}
    joined = run('SELECT a.name, t.amount FROM "transaction" t JOIN accounts a ON a.id = t.account_id ORDER BY a.id')
    assert [tuple(row) for row in joined] == [(name, -number) for number, name in enumerate(expected, start=1)]

    downgrade(directory=MIGRATIONS, revision=VERSION_1_1_0)
    assert run("SELECT COUNT(*) FROM account_types")[0][0] == len(expected)
    assert run('SELECT COUNT(*) FROM "transaction"')[0][0] == len(expected)
