from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


def utc_now() -> datetime:
    return datetime.now(UTC)


def ist_date(moment: datetime) -> date:
    """Bank rules use Indian calendar dates, so every instant is converted once, here."""
    return moment.astimezone(IST).date()


def today_ist() -> date:
    return ist_date(utc_now())
