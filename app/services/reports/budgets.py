from calendar import monthrange
from datetime import date, datetime, timedelta
from sqlalchemy import extract, func
from app import db
from app.models.budget import Budget
from app.models.transaction import Transaction

# The choices offered on the page, in order. Custom uses the months picked on the page.
RANGES = [
    ('ytd', 'This year'),
    ('3', 'Last 3 months'),
    ('6', 'Last 6 months'),
    ('12', 'Last 12 months'),
    ('last_year', 'Last year'),
    ('custom', 'Pick months'),
]
DEFAULT_RANGE = 'ytd'


def add_months(month, count):
    """Return the first day of the month `count` months after (or before, if negative) `month`."""
    index = month.year * 12 + month.month - 1 + count
    return date(index // 12, index % 12 + 1, 1)


def month_end(month):
    """Return the last day of the month that `month` falls in."""
    return month.replace(day=monthrange(month.year, month.month)[1])


def parse_month(text):
    """Turn "2026-03" into date(2026, 3, 1), or return None if it isn't a month."""
    try:
        return datetime.strptime(text or '', '%Y-%m').date()
    except ValueError:
        return None


def get_range(range_key, today, start_text=None, end_text=None):
    """
    Return (first month, last month) as first-of-month dates, or None for an unknown or invalid choice.

    "Last N months" means the N months that have finished, so the current month is left out.
    "This year" runs from January through the current month.
    """
    this_month = today.replace(day=1)
    if range_key == 'ytd':
        return this_month.replace(month=1), this_month
    if range_key in ('3', '6', '12'):
        return add_months(this_month, -int(range_key)), add_months(this_month, -1)
    if range_key == 'last_year':
        return date(today.year - 1, 1, 1), date(today.year - 1, 12, 1)
    if range_key == 'custom':
        first, last = parse_month(start_text), parse_month(end_text)
        if first and last and first <= last:
            return first, last
    return None


def as_datetime(day):
    return datetime.combine(day, datetime.min.time())


def get_monthly_spending(user_ids, category_ids, first_month, last_month):
    """
    Return {(category_id, year, month): amount spent} for the given months.

    Spending is positive and refunds are subtracted. Like the dashboard's budget card, everything
    in a budget's categories counts, transfers included.
    """
    if not category_ids:
        return {}
    year = extract('year', Transaction.timestamp)
    month = extract('month', Transaction.timestamp)
    rows = db.session.query(Transaction.category_id, year, month, func.sum(Transaction.amount)).filter(
        Transaction.user_id.in_(user_ids),
        Transaction.category_id.in_(category_ids),
        Transaction.timestamp >= as_datetime(first_month),
        Transaction.timestamp < as_datetime(add_months(last_month, 1))
    ).group_by(Transaction.category_id, year, month).all()
    return {(category_id, int(y), int(m)): -(total or 0) for category_id, y, m, total in rows}


def get_period_spending(user_ids, category_ids, start, end):
    """Return the amount spent in the given categories from `start` through `end`, both included."""
    if not category_ids:
        return 0
    total = db.session.query(func.sum(Transaction.amount)).filter(
        Transaction.user_id.in_(user_ids),
        Transaction.category_id.in_(category_ids),
        Transaction.timestamp >= as_datetime(start),
        Transaction.timestamp < as_datetime(end + timedelta(days=1))
    ).scalar()
    return -(total or 0)


def build_row(label, start, end, limit, spent, finished):
    spent = round(spent, 2)
    return {
        'label': label,
        'start': start,
        'end': end,
        'limit': limit,
        'spent': spent,
        'left': round(limit - spent, 2),
        'under': spent <= limit,
        'finished': finished,
    }


def summarize(rows):
    """Add up the rows. Months still in progress count toward the totals but not toward months under budget."""
    finished = [row for row in rows if row['finished']]
    spent = round(sum(row['spent'] for row in rows), 2)
    limit = round(sum(row['limit'] for row in rows), 2)
    return {
        'spent': spent,
        'limit': limit,
        'left': round(limit - spent, 2),
        'average': round(sum(row['spent'] for row in finished) / len(finished), 2) if finished else None,
        'finished_count': len(finished),
        'under_count': sum(1 for row in finished if row['under']),
    }


def budget_history(user_ids, first_month, last_month, today=None):
    """
    Show how each budget did, month by month, from `first_month` through `last_month`.

    Monthly budgets get one row per month. A budget with its own start and end dates gets one row
    for its whole period, and only if that period overlaps the months asked for.
    """
    today = today or date.today()
    budgets = Budget.query.filter(Budget.user_id.in_(user_ids)).order_by(Budget.name).all()
    category_ids = {c.id for b in budgets if b.repeats_monthly for c in b.categories}
    spending = get_monthly_spending(user_ids, category_ids, first_month, last_month)

    months = []
    month = first_month
    while month <= last_month:
        months.append(month)
        month = add_months(month, 1)

    results = []
    for budget in budgets:
        ids = [c.id for c in budget.categories]
        if budget.repeats_monthly:
            rows = [
                build_row(
                    month.strftime('%b %Y'), month, month_end(month), budget.amount,
                    sum(spending.get((i, month.year, month.month), 0) for i in ids),
                    finished=month_end(month) < today
                )
                for month in months
            ]
        elif budget.start_date <= month_end(last_month) and budget.end_date >= first_month:
            rows = [build_row(
                f'{budget.start_date} to {budget.end_date}', budget.start_date, budget.end_date, budget.amount,
                get_period_spending(user_ids, ids, budget.start_date, budget.end_date),
                finished=budget.end_date < today
            )]
        else:
            continue
        results.append({
            'id': budget.id,
            'name': budget.name,
            'amount': budget.amount,
            'repeats_monthly': budget.repeats_monthly,
            'category_ids': ids,
            'categories': ', '.join(sorted(c.name for c in budget.categories)),
            'rows': rows,
            'summary': summarize(rows),
        })
    return results
