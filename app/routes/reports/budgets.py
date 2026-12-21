from datetime import date
from flask import flash, render_template, request
from flask_login import login_required, current_user
from app.routes.reports import report_bp
from app.services.reports.annual import get_family_user_ids
from app.services.reports.budgets import DEFAULT_RANGE, RANGES, budget_history, get_range


@report_bp.route('/reports/budgets', methods=['GET'])
@login_required
def budget_report():
    """
    Show how each budget did month by month over a chosen range of months.
    """
    today = date.today()
    range_key = request.args.get('range', DEFAULT_RANGE)
    months = get_range(range_key, today, request.args.get('start'), request.args.get('end'))
    if months is None:
        if range_key == 'custom':
            flash("Pick a starting month that comes before the ending month.", "warning")
        range_key = DEFAULT_RANGE
        months = get_range(range_key, today)
    first_month, last_month = months

    return render_template(
        'reports/budgets.html',
        ranges=RANGES,
        range_key=range_key,
        first_month=first_month,
        last_month=last_month,
        budgets=budget_history(get_family_user_ids(current_user), first_month, last_month, today)
    )
