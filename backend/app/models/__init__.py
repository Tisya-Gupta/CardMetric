"""Importing this package registers every table with the metadata used by migrations."""

from app.models.advice import (
    CardRecommendation,
    SpendProfile,
)
from app.models.base import Base
from app.models.identity import (
    AccountToken,
    AdminUser,
    AuditLog,
    AuthSession,
    User,
    UserConsent,
    UserFact,
)
from app.models.knowledge import (
    CardFeeRow,
    CardIssuer,
    CardProduct,
    CardRuleVersion,
    ExtractionCandidate,
    RedemptionOptionRow,
    RewardCapRow,
    RewardConditionRow,
    RewardRuleRow,
    RuleSetRow,
    RuleTestCaseRow,
    RuleVersionVerification,
    SourceCitation,
    SourceDocument,
    TaxRate,
    UnmodelledTermRow,
    UserCard,
)
from app.models.merchants import (
    Merchant,
    MerchantAlias,
    MerchantMccEvidence,
    SpendCategory,
)
from app.models.offers import (
    MerchantOffer,
    OfferCompatibility,
)
from app.models.purchases import (
    CalculationTrace,
    PurchaseOption,
    PurchaseScenario,
    RewardValuationRecord,
)
from app.models.receipts import (
    Receipt,
)
from app.models.transactions import (
    ActualReward,
    RewardPrediction,
    RewardReconciliation,
    Transaction,
    TransactionAdjustment,
)

__all__ = [
    "AccountToken",
    "ActualReward",
    "AdminUser",
    "AuditLog",
    "AuthSession",
    "Base",
    "CalculationTrace",
    "CardFeeRow",
    "CardIssuer",
    "CardProduct",
    "CardRecommendation",
    "CardRuleVersion",
    "ExtractionCandidate",
    "Merchant",
    "MerchantAlias",
    "MerchantMccEvidence",
    "MerchantOffer",
    "OfferCompatibility",
    "PurchaseOption",
    "PurchaseScenario",
    "Receipt",
    "RedemptionOptionRow",
    "RewardCapRow",
    "RewardConditionRow",
    "RewardPrediction",
    "RewardReconciliation",
    "RewardRuleRow",
    "RewardValuationRecord",
    "RuleSetRow",
    "RuleTestCaseRow",
    "RuleVersionVerification",
    "SourceCitation",
    "SourceDocument",
    "SpendCategory",
    "SpendProfile",
    "TaxRate",
    "Transaction",
    "TransactionAdjustment",
    "UnmodelledTermRow",
    "User",
    "UserCard",
    "UserConsent",
    "UserFact",
]
