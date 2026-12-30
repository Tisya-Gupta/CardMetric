"""Daily work: checks purchases whose waiting time ended, sends wanted reminders, deletes old receipts."""

from app.core.db import get_session_factory
from app.core.timeutil import today_ist
from app.services import daily


def main() -> None:
    with get_session_factory()() as db:
        checked = daily.recheck_ended_waits(db, today_ist())
        reminded = daily.send_reminders(db, today_ist())
        removed = daily.remove_old_receipts(db, today_ist())
    print(f"Checked {checked} purchases again, sent {reminded} reminders, deleted {removed} old receipts")


if __name__ == "__main__":
    main()
