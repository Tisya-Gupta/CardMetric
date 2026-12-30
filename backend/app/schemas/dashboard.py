from app.schemas.base import Response
from app.schemas.purchases import ScenarioSummary
from app.schemas.transactions import TransactionSummary


class ToCheck(Response):
    count: int
    items: list[TransactionSummary]


class DashboardResponse(Response):
    cards_held: int
    cards_without_rules: int
    recent_comparisons: list[ScenarioSummary]
    recent_purchases: list[TransactionSummary]
    to_check: ToCheck
