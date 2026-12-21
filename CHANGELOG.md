# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Upgrading from 1.1.0
Back up your database, then run `flask db upgrade`. Existing accounts get a type based on their name and
settings (checking, savings, credit card or retirement). Check them under Admin → Accounts, and change any that are wrong.

### Added
- Account types for retirement, brokerage, real estate, vehicles, other assets and loans, with balance history.
- Net worth report, pension support, and dashboard cards for net worth and retirement.
- Compare Years report: spending and income by category for two years, over the same dates.
- Budgets report: how each budget did month by month, for this year, the last 3, 6 or 12 months, last year or chosen months.
- `docker_pi/`: run on a Raspberry Pi with a database on another machine, such as a NAS.
- `REGISTRATION_ENABLED` setting to turn off sign-up once everyone has an account.
- `SESSION_COOKIE_SECURE` setting so logins work over plain HTTP on a home network.
- Vehicles and other assets on the dashboard net worth card.
- Budgets on the dashboard link to the transactions they count.
- Budgets without dates repeat every month. The dashboard and Budgets page show which period each budget covers.
- Home screen icon and name for iPhone and iPad.
- Loading screen when FRacker is opened, shown while the dashboard loads.
- Request times in the Raspberry Pi access log.

### Changed
- Bootstrap, Bootstrap Icons, Chart.js and SortableJS are served by the app instead of outside CDNs, so pages
  load entirely from your own network. Chart.js is pinned to 4.6.3 and loaded once per page. Font Awesome was
  replaced with Bootstrap Icons.

### Fixed
- Dashboard income and expense lists now show the largest categories, biggest first.
- A budget without dates no longer hides every budget on the dashboard.
- Icons on the Transactions page (Import, Add, Download) were missing.
- The top bar looked blurred under the status bar when opened from an iPhone home screen. It now stays pinned to the top of the page.
- Dashboard cards could not be moved on a phone. The drag handle is now a bigger target and dragging it no longer scrolls the page.
- Net worth card: net worth now leads on its own line so full amounts fit on a phone, and every line is green for what you own and red for what you owe (debts show without a minus sign).
- The category filter on the Monthly Spending report listed income and unused categories. It now lists only categories
  with spending, in alphabetical order.
- Import rules now always run oldest first, so when two rules match, the newer one decides the category.

---

## [1.1.0] - 2025-07-11

### Fixed
- (29) Category filter on Transaction page now only shows categories that belong to the family of the user logged in.

---

## [1.0.5] - 2025-03-28
### Added
- Initial release of Flask app.
- User authentication and registration.
- Dashboard with income/expense visualization.
- Transaction import and categorization.
- Budget tracking and report generation.