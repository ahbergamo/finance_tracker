import calendar
from datetime import date, datetime, timedelta
from sqlalchemy import and_, case, extract, func, or_
from app import db
from app.models.category import Category
from app.models.transaction import Transaction


def get_available_years(user_ids):
    """
    Return the years that have transactions, newest first.
    """
    year = extract('year', Transaction.timestamp)
    rows = db.session.query(year).filter(Transaction.user_id.in_(user_ids)).distinct().all()
    return sorted((int(row[0]) for row in rows), reverse=True)


def get_cutoff(user_ids, later_year, today):
    """
    Return the (month, day) to compare up to so both years cover the same dates.

    For the current year this is the date of its newest transaction rather than today, because
    imports may lag behind and the missing days would make the current year look cheaper.
    """
    if later_year != today.year:
        return 12, 31
    newest = db.session.query(func.max(Transaction.timestamp)).filter(
        Transaction.user_id.in_(user_ids),
        Transaction.timestamp >= datetime(later_year, 1, 1),
        Transaction.timestamp < datetime(later_year + 1, 1, 1)
    ).scalar()
    newest_date = min(newest.date(), today) if newest else today
    return newest_date.month, newest_date.day


def get_period(year, month, day):
    """
    Return the (start, end) dates from January 1 to the given day, moving Feb 29 to Feb 28 if needed.
    """
    return date(year, 1, 1), date(year, month, min(day, calendar.monthrange(year, month)[1]))


def build_row(name, first, second, category_id=None):
    """
    Build one comparison row. The percentage is None when there is no positive amount to compare with.
    """
    first, second = round(first, 2), round(second, 2)
    change = round(second - first, 2)
    return {
        'category_id': category_id,
        'name': name,
        'first': first,
        'second': second,
        'change': change,
        'percent': round(change / first * 100) if first > 0 else None
    }


def compare_years(user_ids, first_year, second_year, same_dates=True, today=None):
    """
    Compare category totals between two years, with the biggest changes first.

    Refunds are netted against spending and transfers are left out. A category counts as income
    when it brought in more than it cost across both periods, otherwise as spending.
    """
    today = today or date.today()
    month, day = get_cutoff(user_ids, max(first_year, second_year), today) if same_dates else (12, 31)
    periods = [get_period(year, month, day) for year in (first_year, second_year)]
    in_period = [
        and_(
            Transaction.timestamp >= datetime.combine(start, datetime.min.time()),
            Transaction.timestamp < datetime.combine(end + timedelta(days=1), datetime.min.time())
        )
        for start, end in periods
    ]
    results = (
        db.session.query(
            Category.id,
            Category.name,
            func.sum(case((in_period[0], Transaction.amount), else_=0)),
            func.sum(case((in_period[1], Transaction.amount), else_=0))
        )
        .join(Transaction, Transaction.category_id == Category.id)
        .filter(
            Transaction.user_id.in_(user_ids),
            Transaction.is_transfer.is_(False),
            or_(*in_period)
        )
        .group_by(Category.id, Category.name)
        .all()
    )

    spending, income = [], []
    for category_id, name, first, second in results:
        if first + second > 0:
            income.append(build_row(name, first, second, category_id))
        else:
            # "or 0.0" keeps a negated zero from displaying as -0.00
            spending.append(build_row(name, -first or 0.0, -second or 0.0, category_id))

    comparison = {'periods': periods}
    for key, rows in (('spending', spending), ('income', income)):
        rows.sort(key=lambda row: abs(row['change']), reverse=True)
        comparison[key] = rows
        comparison[f'{key}_total'] = build_row('Total', sum(r['first'] for r in rows), sum(r['second'] for r in rows))
    return comparison
