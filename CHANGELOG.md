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
- `docker_pi/`: run on a Raspberry Pi with a database on another machine, such as a NAS.
- `REGISTRATION_ENABLED` setting to turn off sign-up once everyone has an account.
- `SESSION_COOKIE_SECURE` setting so logins work over plain HTTP on a home network.
- Vehicles and other assets on the dashboard net worth card.

### Fixed
- Dashboard income and expense lists now show the largest categories, biggest first.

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