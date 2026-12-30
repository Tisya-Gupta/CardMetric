from app.schemas.base import Response
from app.schemas.purchases import ScenarioSummary


class DashboardResponse(Response):
    cards_held: int
    cards_without_rules: int
    recent_comparisons: list[ScenarioSummary]
