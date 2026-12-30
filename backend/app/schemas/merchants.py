from app.schemas.base import Response


class MerchantResponse(Response):
    slug: str
    name: str
    channel: str
    default_category: str
    is_demo: bool


class CategoryResponse(Response):
    key: str
    label: str
    portfolio_group: str
    txn_type: str
