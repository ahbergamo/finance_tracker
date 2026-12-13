from flask import flash, render_template, request
from flask_login import login_required, current_user
from app.routes.reports import report_bp
from app.services.reports.annual import get_family_user_ids
from app.services.reports.compare_years import compare_years, get_available_years


@report_bp.route('/reports/compare-years', methods=['GET'])
@login_required
def compare_years_report():
    """
    Compare spending and income by category between two years.
    """
    user_ids = get_family_user_ids(current_user)
    years = get_available_years(user_ids)
    comparison = first_year = second_year = None
    same_dates = request.args.get('period', 'same') != 'full'

    if len(years) >= 2:
        first_year = request.args.get('first_year', type=int)
        second_year = request.args.get('second_year', type=int)
        if first_year not in years or second_year not in years or first_year == second_year:
            if first_year is not None or second_year is not None:
                flash("Pick two different years that have transactions.", "warning")
            second_year, first_year = years[:2]
        comparison = compare_years(user_ids, first_year, second_year, same_dates)

    return render_template(
        'reports/compare_years.html',
        years=years,
        first_year=first_year,
        second_year=second_year,
        same_dates=same_dates,
        comparison=comparison
    )
