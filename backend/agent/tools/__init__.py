"""
Clarity Tools — Registry (v11)
==============================
Supervisor-facing tool registry. Core tools registered here are exposed
to the top-level agent. Sub-agent-only tools (chart_screenshot,
probability_engine, education, youtube_search) live in this package but
are imported directly by their sub_agents and intentionally omitted from
CLARITY_TOOLS. Deleted entirely: peer_comparison, data_edge_crud.
"""

# === PRIORITY DATA SOURCE ===
from .moneycontrol import MoneycontrolTool
from .research_report import ResearchReportTool

# === CORE DATA TOOLS ===
from .rag import RAGTool
from .document_retrieval import DocumentRetrieval
from .upload_to_vault import UploadToVault
from .vault_intelligence import VaultIntelligence
from .web_search import WebSearchTool
from .market_data import MarketDataTool
from .news_search import NewsSearchTool

# === INTELLIGENCE TOOLS ===
from .morning_brief import GetMorningBriefTool
from .historical import GetHistoricalContextTool

# === DECISION TOOLS ===
from .setup_detector import SetupDetectorTool
from .risk_calculator import RiskCalculatorTool


# === TOOL REGISTRY ===

CLARITY_TOOLS = [
    MoneycontrolTool(),
    ResearchReportTool(),
    RAGTool,
    DocumentRetrieval,
    UploadToVault,
    VaultIntelligence,
    WebSearchTool(),
    MarketDataTool(),
    GetMorningBriefTool(),
    GetHistoricalContextTool(),
    SetupDetectorTool(),
    RiskCalculatorTool(),
    NewsSearchTool(),
]


# === TOOL ROUTING GUIDE (for prompt + classifier sync) ===

TOOL_ROUTING = {
    "moneycontrol": {
        "keywords": ["price", "quote", "stock", "reliance", "tcs", "infy", "current", "trading at"],
        "tool": "moneycontrol (PRIORITY - try FIRST for Indian stocks)",
        "examples": ["What's RELIANCE price?", "Get TCS quote", "INFY current price?"],
        "note": "🌟 Always try Moneycontrol FIRST for Indian stock quotes - most reliable"
    },
    "combo": {
        "keywords": ["why did", "why is", "why has", "impact of", "effect of"],
        "tool": "moneycontrol + web_search + get_market_data",
        "examples": ["Why did NIFTY fall 500 points?", "Why is market crashing?"]
    },
    "market_data": {
        "keywords": ["nifty", "price", "level", "sensex", "stock", "index", "cmp"],
        "tool": "moneycontrol (try first) → get_market_data",
        "examples": ["What's NIFTY at?", "TCS price?", "Market overview?"]
    },
    "news_search": {
        "keywords": ["news", "latest", "rbi", "earnings", "fii", "dii", "today"],
        "tool": "search_market_news → web_search",
        "examples": ["Latest RBI news?", "FII selling today?", "TCS earnings?"]
    },
    "historical": {
        "keywords": ["last time", "pattern", "historically", "how has"],
        "tool": "get_historical_context",
        "examples": ["Last time RBI hiked?", "Has NIFTY fallen 5% in a day before?"]
    },
    "trade_setup": {
        "keywords": ["should i", "entry", "setup", "buy", "sell", "ce", "pe"],
        "tool": "detect_setup → calculate_risk",
        "examples": ["Should I buy 26000 CE?", "Is this a good entry?"]
    },
    "morning_brief": {
        "keywords": ["morning brief", "overnight", "pre-market", "global cues"],
        "tool": "get_morning_brief",
        "examples": ["Morning brief?", "What happened overnight?", "Pre-market summary?"]
    },

    "knowledge_base": {
        "keywords": ["research", "detailed", "deep dive", "explain in detail"],
        "tool": "search_knowledge_base",
        "examples": ["Detailed analysis of 2008 crash?", "RBI repo rate history?"]
    },
    "document_vault": {
        "keywords": ["my document", "my upload", "statement", "portfolio upload", "my insurance"],
        "tool": "search_user_documents",
        "examples": ["What did I upload?", "Check my CAMS statement", "What is my mutual fund value?"]
    },
    "upload_vault": {
        "keywords": ["upload this", "save this attachment", "add to my vault", "save to vault"],
        "tool": "upload_to_document_vault",
        "examples": ["Can you save this to my vault?", "Add this PDF to my documents."]
    },
    "vault_intelligence": {
        "keywords": ["my net worth", "my insurance", "tax readiness", "my finances", "financial summary", "tds", "deductions", "anomaly", "itr", "calendar", "goals", "family"],
        "tool": "vault_intelligence",
        "examples": ["What's my net worth?", "Am I ready for tax filing?", "Reconcile my TDS", "Show my deduction summary", "Any anomalies in my docs?"]
    },
}

__all__ = ["CLARITY_TOOLS", "TOOL_ROUTING"]

