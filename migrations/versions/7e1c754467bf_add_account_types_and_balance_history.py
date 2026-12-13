"""add account types and balance history

Renames account_types to accounts, adds the account type, retirement and balance fields, and
creates account_balance_history.

Revision ID: 7e1c754467bf
Revises: 615f3ee0a9d2
Create Date: 2025-12-23 23:59:43.667298

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7e1c754467bf'
down_revision = '615f3ee0a9d2'
branch_labels = None
depends_on = None

CSV_FIELDS = {'category_field': 64, 'date_field': 64, 'amount_field': 64, 'description_field': 128}

# The account names that version 1.1.0 treated as retirement accounts
RETIREMENT_TYPES = {
    '401k Account': 'traditional_401k',
    'Traditional IRA': 'traditional_ira',
    'Roth IRA': 'roth_ira',
    '403b Account': '403b',
}


def set_account_types():
    """Existing accounts start as checking. Work out the others from what 1.1.0 stored."""
    accounts = sa.table(
        'accounts',
        sa.column('name', sa.String),
        sa.column('positive_expense', sa.Boolean),
        sa.column('account_type', sa.String),
        sa.column('retirement_type', sa.String),
    )
    name = sa.func.lower(accounts.c.name)
    op.execute(accounts.update().where(name.like('%saving%')).values(account_type='savings'))
    op.execute(
        accounts.update()
        .where(sa.or_(name.like('%credit%'), accounts.c.positive_expense.is_(True)))
        .values(account_type='credit_card')
    )
    for account_name, retirement_type in RETIREMENT_TYPES.items():
        op.execute(
            accounts.update()
            .where(accounts.c.name == account_name)
            .values(account_type='retirement', retirement_type=retirement_type)
        )


def upgrade():
    # The foreign key from transaction follows the rename
    op.rename_table('account_types', 'accounts')

    with op.batch_alter_table('accounts', schema=None) as batch_op:
        for field, length in CSV_FIELDS.items():
            batch_op.alter_column(field, existing_type=sa.String(length=length), nullable=True)
        batch_op.add_column(sa.Column('account_type', sa.Enum('checking', 'savings', 'credit_card', 'retirement', 'brokerage', 'real_estate', 'vehicle', 'other_asset', 'loan', name='account_type_enum'), nullable=False, server_default='checking'))
        batch_op.add_column(sa.Column('retirement_type', sa.Enum('traditional_401k', 'roth_401k', 'traditional_ira', 'roth_ira', 'sep_ira', '403b', 'pension', name='retirement_type_enum'), nullable=True))
        batch_op.add_column(sa.Column('initial_balance', sa.Numeric(precision=15, scale=2), nullable=False, server_default='0'))
        batch_op.add_column(sa.Column('pension_monthly_benefit', sa.Numeric(precision=10, scale=2), nullable=True))
        batch_op.add_column(sa.Column('pension_start_date', sa.Date(), nullable=True))
        batch_op.drop_constraint('_accounttype_family_uc', type_='unique')
        batch_op.create_unique_constraint('_account_family_uc', ['name', 'family_id'])

    set_account_types()

    # The defaults were only needed to fill existing rows
    with op.batch_alter_table('accounts', schema=None) as batch_op:
        batch_op.alter_column('account_type', existing_type=sa.Enum('checking', 'savings', 'credit_card', 'retirement', 'brokerage', 'real_estate', 'vehicle', 'other_asset', 'loan', name='account_type_enum'), existing_nullable=False, server_default=None)
        batch_op.alter_column('initial_balance', existing_type=sa.Numeric(precision=15, scale=2), existing_nullable=False, server_default=None)

    op.create_table('account_balance_history',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('account_id', sa.Integer(), nullable=False),
    sa.Column('balance', sa.Numeric(precision=15, scale=2), nullable=False),
    sa.Column('as_of_date', sa.Date(), nullable=False),
    sa.Column('notes', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['account_id'], ['accounts.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('account_id', 'as_of_date', name='unique_account_date')
    )
    with op.batch_alter_table('account_balance_history', schema=None) as batch_op:
        batch_op.create_index('idx_account_date', ['account_id', 'as_of_date'], unique=False)


def downgrade():
    """Balance history and the new account fields are lost."""
    op.drop_table('account_balance_history')

    accounts = sa.table('accounts', *[sa.column(field, sa.String) for field in CSV_FIELDS])
    for field in CSV_FIELDS:
        op.execute(accounts.update().where(accounts.c[field].is_(None)).values({field: ''}))

    with op.batch_alter_table('accounts', schema=None) as batch_op:
        batch_op.drop_constraint('_account_family_uc', type_='unique')
        batch_op.create_unique_constraint('_accounttype_family_uc', ['name', 'family_id'])
        for field in ('pension_start_date', 'pension_monthly_benefit', 'initial_balance', 'retirement_type', 'account_type'):
            batch_op.drop_column(field)
        for field, length in CSV_FIELDS.items():
            batch_op.alter_column(field, existing_type=sa.String(length=length), nullable=False)

    op.rename_table('accounts', 'account_types')
