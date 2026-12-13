# Recurring Transactions System

**Status:** 📋 Planned
**Created:** 2025-12-30
**Author:** FRacker Team

## Overview

The Recurring Transactions system helps users track expected recurring payments (subscriptions, bills, rent, etc.) and detect missing or duplicate charges. It integrates seamlessly with the existing transaction import workflow, allowing users to mark transactions as recurring during CSV import.

### Goals

- Track expected recurring transactions (subscriptions, bills, rent, utilities, etc.)
- Detect missing recurring payments when importing new transactions
- Identify duplicate recurring charges (e.g., charged twice for the same subscription)
- Provide at-a-glance dashboard visibility of recurring payment status
- Enable users to build their recurring transaction list organically during imports
- Support subscription auditing to identify wasteful spending

## Proposed Architecture

### Database Models

#### RecurringTransaction Model

```python
class RecurringTransaction(db.Model):
    __tablename__ = 'recurring_transactions'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(128), nullable=False)  # e.g., "Netflix Subscription"
    description_pattern = db.Column(db.String(255), nullable=False)  # Pattern to match in transaction descriptions
    expected_amount = db.Column(db.Numeric(10, 2), nullable=False)  # Expected charge amount
    amount_tolerance = db.Column(db.Numeric(10, 2), default=0.00)  # Allow variance (e.g., ±$5 for utilities)
    frequency = db.Column(db.Enum('monthly', 'quarterly', 'annual', name='frequency_enum'), default='monthly')
    expected_day = db.Column(db.Integer, nullable=True)  # Day of month (1-31), null = any day
    category_id = db.Column(db.Integer, db.ForeignKey('category.id'), nullable=False)
    account_id = db.Column(db.Integer, db.ForeignKey('accounts.id'), nullable=True)  # Optional: specific account
    family_id = db.Column(db.Integer, db.ForeignKey('family.id'), nullable=False)
    is_active = db.Column(db.Boolean, default=True)  # Can pause/deactivate without deleting
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    category = db.relationship('Category', backref='recurring_transactions')
    account = db.relationship('Account', backref='recurring_transactions')
    family = db.relationship('Family', backref='recurring_transactions')
```

**Key Features:**
- `description_pattern`: Flexible pattern matching (e.g., "NETFLIX" matches "NETFLIX.COM *4H8DS")
- `amount_tolerance`: Handle variable bills (e.g., utilities can vary ±10%)
- `frequency`: Support monthly, quarterly, and annual recurring transactions
- `expected_day`: Optional day-of-month expectation
- `is_active`: Temporarily disable without deletion (e.g., canceled subscription but keeping history)

### User Workflows

#### 1. Mark as Recurring During Import

**Import Preview Enhancement:**

Add a new column "Mark as Recurring" to the import preview table:

```
| Date | Description | Amount | Category | Duplicate? | Force Import | Transfer | Recurring |
|------|-------------|--------|----------|------------|--------------|----------|-----------|
| 12/5 | NETFLIX.COM | $15.99 | Entertainment | No | [ ] | [ ] | [✓] |
```

**Logic:**
- User checks "Mark as Recurring" checkbox
- On import confirmation, system creates `RecurringTransaction` record
- Subsequent imports auto-check the "Recurring" box if transaction matches pattern

#### 2. Auto-Detection During Import

When processing CSV import, check each transaction against existing recurring rules:

```python
def check_recurring_match(transaction, recurring_rules):
    """Check if transaction matches any recurring transaction pattern."""
    for rule in recurring_rules:
        if rule.description_pattern.lower() in transaction.description.lower():
            amount_diff = abs(transaction.amount - rule.expected_amount)
            if amount_diff <= rule.amount_tolerance:
                return rule
    return None
```

If match found:
- Pre-check "Mark as Recurring" checkbox
- Show badge: "Matches: Netflix Subscription"

#### 3. Mark Existing Transaction as Recurring

**Edit Transaction Page Enhancement:**

Add a checkbox to the edit transaction form (similar to "Mark as Transfer"):

```html
<div class="mb-3 form-check">
  <input type="checkbox" class="form-check-input" id="mark_recurring" name="mark_recurring">
  <label class="form-check-label" for="mark_recurring">Create Recurring Rule from This</label>
</div>
```

**Logic:**
- User edits an existing transaction
- Checks "Create Recurring Rule from This"
- On form submission, system creates `RecurringTransaction` with defaults:
  - **Name**: Extracted from description (first 50 chars)
  - **Pattern**: Full transaction description
  - **Amount**: Transaction amount
  - **Tolerance**: $1.00 (default)
  - **Frequency**: Monthly (default)
  - **Category**: Same as transaction
  - **Account**: Same as transaction

**User Flow:**
1. User sees recurring charge in their transactions
2. Clicks edit on the transaction
3. Checks "Create Recurring Rule from This"
4. Saves transaction
5. Flash message: "Transaction updated and recurring rule created"
6. User can then go to Recurring Transactions page to fine-tune the rule

This provides an easy path to build recurring rules from historical data without manual entry.

#### 4. Dashboard Card: Recurring Expenses

New dashboard card showing current period status:

```
Recurring Expenses (December 2025)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
✓ Rent                    $1,500.00  (Paid Dec 1)
✓ Netflix                 $15.99     (Paid Dec 5)
⚠ Spotify Premium         $9.99      (Expected Dec 10 - MISSING)
✓ Electric (Xcel Energy)  $127.43    (Paid Dec 15, avg: $120)
⚠ Planet Fitness          $45.00     (Paid Dec 3 & Dec 18 - DUPLICATE!)

Monthly Total: $1,698.41
```

**Status Indicators:**
- ✓ Green: Paid as expected
- ⚠ Yellow: Missing or duplicate
- ⏸ Gray: Not due yet this period

#### 5. Recurring Transactions Management Page

New route: `/recurring-transactions`

**Features:**
- View all recurring transactions
- Add/edit/delete recurring rules manually
- Toggle active/inactive status
- View payment history for each recurring item
- Bulk actions (activate all, deactivate all)

**Table Columns:**
- Name
- Description Pattern
- Amount (± tolerance)
- Frequency
- Category
- Account
- Status (Active/Inactive)
- Actions (Edit, Delete, View History)

### Detection Logic

#### Missing Payments

At month-end or when viewing dashboard, check for missing recurring payments:

```python
def find_missing_recurring(family_id, period_start, period_end):
    """Find recurring transactions that were expected but not found."""
    recurring_rules = RecurringTransaction.query.filter_by(
        family_id=family_id,
        is_active=True
    ).all()

    missing = []
    for rule in recurring_rules:
        # Check if transaction exists in period matching pattern and amount
        transactions = Transaction.query.filter(
            Transaction.family_id == family_id,
            Transaction.timestamp >= period_start,
            Transaction.timestamp <= period_end,
            Transaction.description.like(f"%{rule.description_pattern}%")
        ).all()

        # Check amount tolerance
        found = any(
            abs(tx.amount - rule.expected_amount) <= rule.amount_tolerance
            for tx in transactions
        )

        if not found:
            missing.append(rule)

    return missing
```

#### Duplicate Payments

Similar logic, but flag if 2+ transactions match the same recurring rule in the same period:

```python
def find_duplicate_recurring(family_id, period_start, period_end):
    """Find recurring transactions that appear more than once."""
    recurring_rules = RecurringTransaction.query.filter_by(
        family_id=family_id,
        is_active=True
    ).all()

    duplicates = []
    for rule in recurring_rules:
        transactions = Transaction.query.filter(
            Transaction.family_id == family_id,
            Transaction.timestamp >= period_start,
            Transaction.timestamp <= period_end,
            Transaction.description.like(f"%{rule.description_pattern}%")
        ).all()

        matching = [
            tx for tx in transactions
            if abs(tx.amount - rule.expected_amount) <= rule.amount_tolerance
        ]

        if len(matching) > 1:
            duplicates.append((rule, matching))

    return duplicates
```

### Integration Points

#### 1. Import Preview Template

Update `app/templates/transactions/import_preview.html`:
- Add "Mark as Recurring" column
- Add checkbox for each transaction
- Show badge if transaction matches existing recurring rule

#### 2. Import Service

Update `app/services/transactions/import_transaction.py`:
- Add `is_recurring` field to transaction data
- Process "Mark as Recurring" checkbox on import confirmation
- Create `RecurringTransaction` records when checked

#### 3. Edit Transaction Page

Update `app/templates/transactions/edit_transaction.html`:
- Add "Create Recurring Rule from This" checkbox (similar to "Mark as Transfer")

Update `app/routes/transactions.py` (edit_transaction route):
- Process `mark_recurring` checkbox on form submission
- Create `RecurringTransaction` with sensible defaults from transaction data
- Flash confirmation message

#### 4. Dashboard

Update `app/routes/dashboard.py`:
- Add `recurring_status` to dashboard context
- Calculate missing/duplicate recurring transactions

Update `app/templates/dashboard.html`:
- Add new "Recurring Expenses" card
- Display recurring transaction status

#### 4. New Routes

Create `app/routes/recurring_transactions.py`:
- `GET /recurring-transactions` - List all recurring transactions
- `GET /recurring-transactions/add` - Add new recurring transaction
- `POST /recurring-transactions` - Create recurring transaction
- `GET /recurring-transactions/<id>/edit` - Edit form
- `POST /recurring-transactions/<id>/edit` - Update recurring transaction
- `POST /recurring-transactions/<id>/delete` - Delete recurring transaction
- `POST /recurring-transactions/<id>/toggle` - Toggle active/inactive status

#### 5. Navigation

Update `app/templates/base.html`:
- Add "Recurring" menu item under Transactions section

### Database Migration

Create migration for `recurring_transactions` table:

```bash
flask db revision -m "Add recurring transactions table"
```

Migration will include:
- Create `recurring_transactions` table
- Create `frequency_enum` enum type
- Add indexes on `family_id` and `is_active`

### Future Enhancements (Phase 2+)

#### Auto-Detection from History

Button: "Detect Recurring Transactions"
- Analyze transaction history (last 6-12 months)
- Find patterns: same description, similar amount, regular intervals
- Suggest recurring transactions for user to approve

#### Smart Categorization

Leverage existing transaction data:
- If "NETFLIX" has always been categorized as "Entertainment", suggest that category
- If user changes category, ask: "Update recurring rule too?"

#### Anomaly Detection

Flag unusual occurrences:
- "Your electric bill is usually ~$120, this month it's $450!"
- "Spotify charged you $12.99 instead of the usual $9.99"

#### AI Integration (Phase 3)

- Use LLM to normalize description patterns (e.g., "AMZN MKTP US" → "Amazon")
- Intelligent categorization of new subscriptions
- Natural language queries: "Show me all my subscriptions under $20/month"

## Testing Strategy

### Unit Tests

- `test_recurring_transaction_model.py` - Model validation
- `test_recurring_detection.py` - Missing/duplicate detection logic
- `test_recurring_import.py` - Import workflow integration

### Integration Tests

- Import CSV with recurring transactions
- Verify recurring rules created
- Verify dashboard shows correct status
- Test missing payment detection
- Test duplicate payment detection

### Test Data

Seed recurring transactions for testing:
- Monthly: Netflix ($15.99), Spotify ($9.99), Rent ($1,500)
- Quarterly: Car Insurance ($450)
- Annual: Amazon Prime ($139)

## Open Questions

1. **Frequency handling**: Should we support bi-weekly, semi-monthly for paychecks?
2. **Grace period**: How many days past expected date before flagging as "missing"?
3. **Pattern matching**: Exact substring match or support regex patterns?
4. **Amount tolerance**: Default tolerance percentage (e.g., 5% for all, or custom per-transaction)?
5. **Historical tracking**: Should we track payment history (last_paid_date, payment_count)?

## Success Metrics

- Users can mark transactions as recurring during import
- Dashboard shows accurate recurring transaction status
- Users discover forgotten subscriptions (cancellation opportunities)
- Duplicate charges are caught and flagged
- System reduces manual tracking of bills/subscriptions

## Timeline

**Phase 1: Core Implementation** (Estimated: 1-2 weeks)
1. Database model and migration
2. Import preview checkbox integration
3. Management page (CRUD operations)
4. Basic detection logic (missing/duplicate)
5. Dashboard card
6. Unit tests

**Phase 2: Auto-Detection** (Future)
- Pattern detection from historical data
- User suggestions/approvals

**Phase 3: AI Integration** (Future)
- LLM-based pattern normalization
- Smart categorization
- Natural language queries
