from enum import Enum
from typing import Dict, List, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field


class ParseStatus(str, Enum):
    PENDING = "pending"
    CLASSIFYING = "classifying"
    EXTRACTING = "extracting"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class OwnershipStatus(str, Enum):
    SELF = "self"
    THIRD_PARTY = "third_party"
    UNVERIFIED = "unverified"


class IdentityProfileSchema(BaseModel):
    """User identity profile for document ownership verification."""
    fullName: Optional[str] = None
    nameVariants: List[str] = Field(default_factory=list)
    pan: Optional[str] = None  # encrypted
    profileSource: Optional[str] = None  # "explicit" | "auto_learned" | "both"
    lastUpdatedAt: Optional[datetime] = None


class VaultCollectionSchema(BaseModel):
    id: Optional[str] = None
    name: str
    icon: str = "📁"
    color: str = "#6B7280"
    documentCount: int = 0
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)


class VaultFolderSchema(BaseModel):
    id: Optional[str] = None
    name: str
    parentFolderId: Optional[str] = None
    documentCount: int = 0
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)


class StructuredDataSchema(BaseModel):
    type: str
    # Flexible container for other fields extracted by the AI
    model_config = {"extra": "allow"}


class VaultDocumentSchema(BaseModel):
    id: Optional[str] = None
    fileName: str
    fileType: str
    fileSize: int
    storageUrl: str
    downloadUrl: Optional[str] = None

    # Auto-classification
    documentType: Optional[str] = None
    documentTypeConfidence: Optional[float] = None
    collectionId: Optional[str] = None
    folderId: Optional[str] = None
    autoClassified: bool = False
    tags: List[str] = Field(default_factory=list)

    # Deduplication
    fileHash: Optional[str] = None  # SHA-256 of raw file bytes

    # AI Parsing
    parseStatus: ParseStatus = ParseStatus.PENDING
    parsedAt: Optional[datetime] = None
    extractedText: Optional[str] = None
    summary: Optional[str] = None
    structuredData: Optional[Dict[str, Any]] = None
    extractionConfidence: Optional[Dict[str, float]] = None  # per-field confidence 0.0–1.0
    parserEngine: Optional[str] = None
    parserMetadata: Optional[Dict[str, Any]] = None
    embeddingId: Optional[str] = None

    # Financial year (auto-extracted, e.g. "2024-25")
    financialYear: Optional[str] = None

    # Cross-document intelligence
    relatedDocuments: List[Dict[str, str]] = Field(default_factory=list)
    # Each entry: {"docId": "...", "relationship": "validates|series|related", "type": "form_16"}

    # Ownership verification
    ownershipStatus: Optional[str] = None  # "self" | "third_party" | "unverified"
    ownershipConfidence: Optional[float] = None
    detectedOwnerName: Optional[str] = None  # encrypted
    ownershipVerifiedAt: Optional[datetime] = None

    # Rejection / review
    rejectionReason: Optional[str] = None

    isPrivate: bool = True
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)
    createdBy: str


class VaultCacheSchema(BaseModel):
    query: str
    result: Dict[str, Any]
    sourceDocIds: List[str] = Field(default_factory=list)
    ttl: datetime
    hitCount: int = 0
    createdAt: datetime = Field(default_factory=datetime.utcnow)


# --- Insights Models ---

class NetWorthBreakdown(BaseModel):
    mutualFunds: float = 0.0
    stocks: float = 0.0
    bankBalances: float = 0.0
    fixedDeposits: float = 0.0
    otherAssets: float = 0.0
    totalAssets: float = 0.0
    totalLiabilities: float = 0.0
    netWorth: float = 0.0

class InsuranceSummary(BaseModel):
    totalLifeCover: float = 0.0
    totalHealthCover: float = 0.0
    annualPremium: float = 0.0
    policyCount: int = 0
    policies: List[Dict[str, Any]] = Field(default_factory=list)

class TaxReadiness(BaseModel):
    score: int = 0  # 0-100
    uploadedDocTypes: List[str] = Field(default_factory=list)
    missingDocTypes: List[str] = Field(default_factory=list)
    totalIncome: float = 0.0
    totalTds: float = 0.0

class MonthlyCashflow(BaseModel):
    hasData: bool = False
    totalCredits: float = 0.0
    totalDebits: float = 0.0
    savingsRate: float = 0.0
    period: str = ""

class VaultInsightsResponse(BaseModel):
    netWorth: NetWorthBreakdown = Field(default_factory=NetWorthBreakdown)
    insurance: InsuranceSummary = Field(default_factory=InsuranceSummary)
    taxReadiness: TaxReadiness = Field(default_factory=TaxReadiness)
    cashflow: MonthlyCashflow = Field(default_factory=MonthlyCashflow)
    documentBreakdown: Dict[str, int] = Field(default_factory=dict)
    totalDocuments: int = 0


# --- Portfolio Valuation (Detailed View) Models ---

class AssetCategory(BaseModel):
    """A single asset bucket in the portfolio valuation detail view."""
    key: str                 # "mutual_funds" | "stocks" | "bank_balances" | "fixed_deposits" | "epf_nps" | "other"
    label: str               # "Mutual Funds"
    value: float = 0.0
    docCount: int = 0
    sourceLabel: str = ""    # "from CAMS stmt" | "3 bank stmts"

class LiabilityItem(BaseModel):
    """A single liability line item (one loan or one credit card)."""
    key: str                 # "home_loan" | "personal_loan" | "credit_card"
    label: str               # "Home Loan" | "Credit Card"
    value: float = 0.0
    provider: Optional[str] = None      # "SBI" | "HDFC"
    sourceLabel: str = ""               # "from sanction letter" | "from CC statement"
    docId: Optional[str] = None

class InsurancePolicyLite(BaseModel):
    """A single insurance policy with expiry status for the detail view."""
    type: str                           # "life" | "health"
    label: str                          # "Life Cover" | "Health Cover"
    provider: Optional[str] = None      # "LIC" | "HDFC Ergo"
    sumAssured: float = 0.0
    expiryDate: Optional[str] = None    # ISO YYYY-MM-DD
    status: str = "active"              # "active" | "expiring_soon" | "expired" | "unknown"
    docId: Optional[str] = None

class InsuranceTotals(BaseModel):
    """Insurance totals plus per-policy details with expiry status."""
    lifeCover: float = 0.0
    healthCover: float = 0.0
    policyCount: int = 0
    policies: List[InsurancePolicyLite] = Field(default_factory=list)

class PortfolioValuation(BaseModel):
    """Simplified portfolio valuation for the 'View Detailed Report' screen."""
    netWorth: float = 0.0
    totalAssets: float = 0.0
    totalLiabilities: float = 0.0
    assetCategories: List[AssetCategory] = Field(default_factory=list)
    liabilities: List[LiabilityItem] = Field(default_factory=list)
    insurance: InsuranceTotals = Field(default_factory=InsuranceTotals)
    totalDocuments: int = 0


# --- Alert Models ---

class VaultAlertSchema(BaseModel):
    type: str  # insurance_expiry, tax_deadline, missing_document, stale_data, loan_emi_due
    severity: str = "info"  # info, warning, critical
    title: str
    message: str
    relatedDocId: Optional[str] = None
    actionLabel: Optional[str] = None


# --- Export Models ---

class VaultExportRequest(BaseModel):
    exportType: str  # financial_summary, document_collection, custom
    documentIds: Optional[List[str]] = None
    sections: Optional[List[str]] = None  # net_worth, insurance, tax, cashflow


# --- Reminder Models ---

class ReminderStatus(str, Enum):
    PENDING = "pending"
    SNOOZED = "snoozed"
    COMPLETED = "completed"
    DISMISSED = "dismissed"


class ReminderSchema(BaseModel):
    id: Optional[str] = None
    type: str = "document_upload"
    title: str
    message: str
    documentType: Optional[str] = None
    dueAt: datetime
    status: ReminderStatus = ReminderStatus.PENDING
    snoozedUntil: Optional[datetime] = None
    createdAt: datetime = Field(default_factory=datetime.utcnow)
    updatedAt: datetime = Field(default_factory=datetime.utcnow)
    createdBy: str = ""


# --- Share Card Models ---

class ShareCardType(str, Enum):
    TAX_READINESS = "tax_readiness"
    NET_WORTH = "net_worth"
    FINANCIAL_HEALTH = "financial_health"


class CardTypeConfig(BaseModel):
    """Configuration for a shareable card type."""
    title: str
    query_type: str
    service_key: str
    service_method: str
    public_fields: List[str]
    og_title_template: str
    og_description_template: str
    template: str


class ShareDocument(BaseModel):
    """Firestore document for a shareable insight card."""
    card_type: ShareCardType
    public_snapshot: Dict[str, Any] = Field(default_factory=dict)
    detail_snapshot: Dict[str, Any] = Field(default_factory=dict)
    pin_hash: str
    user_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
    expires_at: datetime = Field(default_factory=datetime.utcnow)
    view_count: int = 0
    pin_attempts: Dict[str, Any] = Field(default_factory=dict)


class CreateShareRequest(BaseModel):
    """Request to create a shareable card."""
    card_type: ShareCardType
    pin: str = Field(..., min_length=4, max_length=6, pattern=r"^\d{4,6}$")


class CreateShareResponse(BaseModel):
    """Response after creating a shareable card."""
    share_id: str
    share_url: str


class VerifyPinRequest(BaseModel):
    """Request to verify a share card PIN."""
    pin: str = Field(..., min_length=4, max_length=6)


class VerifyPinResponse(BaseModel):
    """Response after PIN verification."""
    status: str  # "ok" | "error" | "rate_limited"
    message: Optional[str] = None
    detail_data: Optional[Dict[str, Any]] = None


class ShareListItem(BaseModel):
    """A share card in the user's list (stripped of sensitive data)."""
    share_id: str
    card_type: ShareCardType
    public_snapshot: Dict[str, Any] = Field(default_factory=dict)
    created_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    view_count: int = 0
    source: str = "chat"
