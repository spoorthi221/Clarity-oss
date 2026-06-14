"""
Memory Data Models
==================
Pydantic models for persistent conversation memory and user profiling.

Collections:
- user_memory: User profiles and learned preferences (subcollection of users)
- conversation_sessions: Full conversation logs
- conversation_messages: Individual messages within sessions
- user_actions: Log of all user actions
- memory_embeddings: Vector embeddings for semantic search
"""

from pydantic import BaseModel, Field
from datetime import datetime
from typing import List, Optional, Dict, Any


# ============================================================================
# User Memory Models
# ============================================================================

class UserProfile(BaseModel):
    """Learned user profile from interactions"""
    experience_level: str = "beginner"  # beginner, intermediate, advanced, expert
    preferred_style: str = "detailed"  # detailed, concise, visual
    risk_tolerance: Optional[str] = None  # conservative, moderate, aggressive
    investment_horizon: Optional[str] = None  # short, medium, long
    interests: List[str] = Field(default_factory=list)  # ["sector_analysis", "options", ...]
    language_preference: str = "simple"  # simple, technical
    learning_goals: List[str] = Field(default_factory=list)


class PortfolioContext(BaseModel):
    """User's portfolio context for personalization"""
    has_portfolio: bool = False
    main_holdings: List[str] = Field(default_factory=list, max_items=10)  # Top stocks
    sectors_held: List[str] = Field(default_factory=list)
    last_updated: Optional[datetime] = None


class UserPreferences(BaseModel):
    """User's explicit preferences"""
    sectors_of_interest: List[str] = Field(default_factory=list)
    topics_to_avoid: List[str] = Field(default_factory=list)
    preferred_notification_time: Optional[str] = None  # "09:00"
    briefing_style: str = "comprehensive"  # comprehensive, quick
    memory_enabled: bool = True
    memory_retention_days: int = 90  # How long to keep detailed memories


class InteractionPatterns(BaseModel):
    """Detected interaction patterns"""
    common_questions: List[str] = Field(default_factory=list, max_items=10)
    peak_activity_hours: List[int] = Field(default_factory=list)  # [9, 10, 18, 19]
    favorite_features: List[str] = Field(default_factory=list)
    last_active: Optional[datetime] = None
    total_conversations: int = 0
    total_messages: int = 0
    average_session_duration_minutes: float = 0.0


class RecentContext(BaseModel):
    """Short-term memory (last 7 days)"""
    ongoing_topics: List[str] = Field(default_factory=list)  # "researching IT sector"
    mentioned_stocks: List[str] = Field(default_factory=list, max_items=20)
    mentioned_sectors: List[str] = Field(default_factory=list)
    recent_actions: List[Dict[str, Any]] = Field(default_factory=list, max_items=50)
    pending_questions: List[str] = Field(default_factory=list)  # Things user wanted to learn


class UserInsights(BaseModel):
    """Long-term insights (summarized from history)"""
    key_learnings: List[str] = Field(default_factory=list)
    common_mistakes: List[str] = Field(default_factory=list)
    growth_areas: List[str] = Field(default_factory=list)
    expertise_areas: List[str] = Field(default_factory=list)


class UserFact(BaseModel):
    """A single ChatGPT-style extracted user fact"""
    text: str  # e.g. "works in IT sector", "interested in swing trading"
    category: str = "general"  # personal, investment, preference, goal, general
    created_at: datetime = Field(default_factory=datetime.now)


class UserMemoryDoc(BaseModel):
    """
    Main user memory document (stored in users/{userId}/memory/main)
    Contains all learned information about the user
    """
    user_id: str
    created_at: datetime
    updated_at: datetime

    # Learned profile
    profile: UserProfile = Field(default_factory=UserProfile)

    # Portfolio context
    portfolio: PortfolioContext = Field(default_factory=PortfolioContext)

    # Preferences
    preferences: UserPreferences = Field(default_factory=UserPreferences)

    # Patterns
    patterns: InteractionPatterns = Field(default_factory=InteractionPatterns)

    # Short-term memory
    recent_context: RecentContext = Field(default_factory=RecentContext)

    # Long-term insights
    insights: UserInsights = Field(default_factory=UserInsights)

    # ChatGPT-style extracted facts from conversations
    facts: List[UserFact] = Field(default_factory=list)

    class Config:
        json_schema_extra = {
            "example": {
                "user_id": "user_123",
                "created_at": "2026-02-17T10:00:00",
                "updated_at": "2026-02-17T15:30:00",
                "profile": {
                    "experience_level": "intermediate",
                    "preferred_style": "detailed",
                    "interests": ["sector_analysis", "fii_dii", "options_basics"]
                },
                "recent_context": {
                    "ongoing_topics": ["learning options trading", "researching IT sector"],
                    "mentioned_stocks": ["TCS", "INFOSYS", "RELIANCE"]
                }
            }
        }


# ============================================================================
# Conversation Models
# ============================================================================

class ExtractedEntities(BaseModel):
    """Entities extracted from message content"""
    stocks: List[str] = Field(default_factory=list)
    sectors: List[str] = Field(default_factory=list)
    concepts: List[str] = Field(default_factory=list)
    numbers: List[float] = Field(default_factory=list)


class MessageDoc(BaseModel):
    """Individual message within a conversation"""
    message_id: str
    session_id: str
    user_id: str
    role: str  # "user" or "assistant"
    content: str
    timestamp: datetime

    # Metadata
    extracted_entities: ExtractedEntities = Field(default_factory=ExtractedEntities)
    user_intent: Optional[str] = None  # "seeking_explanation", "portfolio_help", etc.
    sentiment: Optional[str] = None  # "positive", "neutral", "negative", "confused"

    # For assistant messages
    tools_used: List[str] = Field(default_factory=list)
    sources_cited: List[str] = Field(default_factory=list)

    class Config:
        json_schema_extra = {
            "example": {
                "message_id": "msg_abc123",
                "session_id": "session_xyz789",
                "user_id": "user_123",
                "role": "user",
                "content": "What is FII/DII?",
                "timestamp": "2026-02-17T10:15:00",
                "extracted_entities": {
                    "stocks": [],
                    "sectors": [],
                    "concepts": ["FII", "DII", "institutional_flows"]
                },
                "user_intent": "seeking_explanation",
                "sentiment": "curious"
            }
        }


class ConversationSummary(BaseModel):
    """Summary of a conversation session"""
    main_topic: str
    key_points: List[str] = Field(default_factory=list)
    action_items: List[str] = Field(default_factory=list)
    learning_outcomes: List[str] = Field(default_factory=list)
    stocks_discussed: List[str] = Field(default_factory=list)
    sectors_discussed: List[str] = Field(default_factory=list)


class ConversationMetadata(BaseModel):
    """Metadata about the conversation session"""
    platform: str = "web"  # web, mobile
    feature_context: str = "chat"  # chat, community, portfolio, brief
    user_agent: Optional[str] = None
    session_duration_minutes: float = 0.0


class ConversationSessionDoc(BaseModel):
    """
    Full conversation session document
    Stored in conversation_sessions collection
    """
    session_id: str
    user_id: str
    started_at: datetime
    ended_at: Optional[datetime] = None
    is_active: bool = True

    # Messages (can also be stored in separate subcollection)
    message_count: int = 0
    last_message_at: Optional[datetime] = None

    # Summary (generated after session ends)
    summary: Optional[ConversationSummary] = None

    # Metadata
    metadata: ConversationMetadata = Field(default_factory=ConversationMetadata)

    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "session_xyz789",
                "user_id": "user_123",
                "started_at": "2026-02-17T10:00:00",
                "ended_at": "2026-02-17T10:30:00",
                "is_active": False,
                "message_count": 8,
                "summary": {
                    "main_topic": "Understanding FII/DII flows",
                    "key_points": ["Learned what FII/DII are", "How they impact markets"],
                    "learning_outcomes": ["User now understands institutional flows"]
                }
            }
        }


# ============================================================================
# User Actions Models
# ============================================================================

class UserActionDoc(BaseModel):
    """
    Log of user actions
    Stored in user_actions collection
    """
    action_id: str
    user_id: str
    timestamp: datetime

    action_type: str  # "portfolio_add", "question_asked", "search_performed", etc.

    # Action-specific data
    action_data: Dict[str, Any] = Field(default_factory=dict)

    # Context
    context: Dict[str, Any] = Field(default_factory=dict)  # session_id, feature, etc.

    class Config:
        json_schema_extra = {
            "example": {
                "action_id": "action_123",
                "user_id": "user_123",
                "timestamp": "2026-02-17T10:15:00",
                "action_type": "portfolio_add",
                "action_data": {
                    "stock": "TCS",
                    "quantity": 10,
                    "price": 3850.50
                },
                "context": {
                    "session_id": "session_xyz789",
                    "feature": "portfolio"
                }
            }
        }


# ============================================================================
# Memory Embeddings Models
# ============================================================================

class MemoryEmbeddingDoc(BaseModel):
    """
    Vector embedding of conversation memory for semantic search
    Stored in memory_embeddings collection
    """
    embedding_id: str
    user_id: str
    content: str  # Summary of what was discussed
    embedding: List[float] = Field(default_factory=list)  # Vector embedding
    timestamp: datetime
    conversation_id: str
    importance_score: float = 0.5  # 0-1, for prioritization

    # Metadata for filtering
    entities: ExtractedEntities = Field(default_factory=ExtractedEntities)
    topic: Optional[str] = None

    class Config:
        json_schema_extra = {
            "example": {
                "embedding_id": "emb_123",
                "user_id": "user_123",
                "content": "User learned about FII/DII flows and their market impact",
                "embedding": [0.123, -0.456, 0.789],  # Truncated for example
                "timestamp": "2026-02-17T10:30:00",
                "conversation_id": "session_xyz789",
                "importance_score": 0.8,
                "topic": "institutional_flows"
            }
        }


# ============================================================================
# Request/Response Models for API
# ============================================================================

class MemoryContextRequest(BaseModel):
    """Request for getting relevant memory context"""
    user_id: str
    query: str
    max_tokens: int = Field(default=1000, ge=100, le=4000)


class MemoryContextResponse(BaseModel):
    """Response with relevant memory context"""
    context: str
    sources: List[Dict[str, Any]] = Field(default_factory=list)
    tokens_used: int


class UpdateProfileRequest(BaseModel):
    """Request to manually update user profile"""
    experience_level: Optional[str] = None
    preferred_style: Optional[str] = None
    interests: Optional[List[str]] = None
    sectors_of_interest: Optional[List[str]] = None


class ExportMemoryResponse(BaseModel):
    """Response for memory export (GDPR compliance)"""
    user_id: str
    export_date: datetime
    memory_data: Dict[str, Any]
    conversations: List[Dict[str, Any]]
    actions: List[Dict[str, Any]]


class MemoryStatsResponse(BaseModel):
    """Memory statistics for user"""
    total_conversations: int
    total_messages: int
    total_actions: int
    active_since: datetime
    last_active: datetime
    top_interests: List[str]
    experience_level: str
