"""Daily work: checks purchases whose waiting time ended and sends reminders to people who asked for them."""

from app.core.db import get_session_factory
from app.core.timeutil import today_ist
from app.services import daily


def main() -> None:
    with get_session_factory()() as db:
        checked = daily.recheck_ended_waits(db, today_ist())
        reminded = daily.send_reminders(db, today_ist())
    print(f"Checked {checked} purchases again and sent {reminded} reminders")


if __name__ == "__main__":
    main()
