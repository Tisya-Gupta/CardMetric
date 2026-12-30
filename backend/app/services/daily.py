"""Work that depends on the calendar. Run once a day with `python -m app.cli.daily`."""

import logging
from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.timeutil import utc_now
from app.integrations.mailer import send_mail
from app.models import Transaction, User
from app.services import accounts, receipts, verification
from app.services.recorded_usage import current_prediction

logger = logging.getLogger(__name__)
REMIND_AFTER = timedelta(days=2)


def _waiting(db: Session, today: date) -> list[Transaction]:
    """Purchases whose rewards should have arrived before today and are not settled."""
    rows = db.scalars(
        select(Transaction)
        .where(Transaction.transaction_date < today)
        .order_by(Transaction.id)
        .options(
            selectinload(Transaction.predictions),
            selectinload(Transaction.reconciliations),
            selectinload(Transaction.actual_rewards),
        )
    ).unique()
    return [
        row
        for row in rows
        if row.reconciliations[-1].status == "AWAITING_REWARDS"
        and (prediction := current_prediction(row))
        and prediction.expected_post_by < today
    ]


def recheck_ended_waits(db: Session, today: date) -> int:
    """A bonus that was still allowed to arrive did not. Check those purchases again."""
    rows = [row for row in _waiting(db, today) if row.actual_rewards]
    for row in rows:
        verification.check(db, row, today)
    db.commit()
    return len(rows)


def send_reminders(db: Session, today: date) -> int:
    """One email per person who agreed to it, and one mention per purchase. No amounts, no card names."""
    due: dict[User, list[Transaction]] = defaultdict(list)
    for row in _waiting(db, today):
        prediction = current_prediction(row)
        if row.actual_rewards or row.reminded_at or prediction is None:
            continue
        user = db.get(User, row.user_id)
        if user and prediction.expected_post_by + REMIND_AFTER <= today:
            due[user].append(row)
    sent = 0
    for user, rows in due.items():
        if not accounts.current_consents(db, user.id).get("REWARD_REMINDERS"):
            continue
        lines = [f"- {r.merchant_name}, {r.transaction_date.day} {r.transaction_date:%B %Y}" for r in rows]
        body = (
            f"Hello {user.display_name},\n\nThe rewards for these purchases should have arrived by now:\n\n"
            + "\n".join(lines)
            + f"\n\nEnter what you received: {get_settings().public_web_url}/reward-verification\n\n"
            "You can switch these reminders off under Settings."
        )
        if send_mail(user.email, "Did your card rewards arrive?", body):
            for row in rows:
                row.reminded_at = utc_now()
            db.commit()
            sent += 1
    return sent


def remove_old_receipts(db: Session, today: date) -> int:
    """Receipts nobody confirmed are deleted, and so are files without a record."""
    return receipts.remove_expired(db, today)
