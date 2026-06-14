# Implementation Plan: Persistent Conversation Memory

## Overview

Build a comprehensive conversation memory system that tracks user actions, interactions, and preferences over time, enabling the AI to progressively improve its understanding of each user and provide increasingly personalized responses.

## Goals

1. **Persistent Context**: Remember user conversations across sessions
2. **Progressive Learning**: Build user profiles from interaction patterns
3. **Action Tracking**: Monitor user behaviors (portfolio changes, searches, preferences)
4. **Smart Summarization**: Compress old conversations to save tokens
5. **Context-Aware Responses**: Inject relevant memory into agent prompts
6. **Privacy-First**: User controls what's remembered

## Architecture

```
User Interaction
      ↓
Memory Capture Layer (detects important info)
      ↓
Memory Service (saves to Firestore)
      ↓
Memory Retrieval (context injection)
      ↓
Agent with Enhanced Context
      ↓
Personalized Response
```

## Data Model

### 1. User Memory Document (`users/{userId}/memory/main`)

```typescript
{
  user_id: string,
  created_at: datetime,
  updated_at: datetime,

  // User Profile (learned over time)
  profile: {
    experience_level: "beginner" | "intermediate" | "advanced" | "expert",
    preferred_style: "detailed" | "concise" | "visual",
    risk_tolerance: "conservative" | "moderate" | "aggressive",
    investment_horizon: "short" | "medium" | "long",
    interests: ["sector_focus", "technical_analysis", "fundamentals"],
    language_preference: "simple" | "technical",
    learning_goals: string[],
  },

  // Portfolio Context
  portfolio: {
    has_portfolio: boolean,
    main_holdings: string[],  // Top 5 stocks
    sectors_held: string[],
    last_updated: datetime,
  },

  // Preferences
  preferences: {
    sectors_of_interest: string[],
    topics_to_avoid: string[],
    preferred_notification_time: string,
    briefing_style: "comprehensive" | "quick",
  },

  // Interaction Patterns
  patterns: {
    common_questions: string[],
    peak_activity_hours: number[],
    favorite_features: string[],
    last_active: datetime,
    total_conversations: number,
    total_messages: number,
  },

  // Short-term Memory (last 7 days)
  recent_context: {
    ongoing_topics: string[],  // "researching IT sector", "learning options"
    mentioned_stocks: string[],
    recent_actions: {
      action: string,
      timestamp: datetime,
      context: string,
    }[],
    pending_questions: string[],  // Things user wanted to learn
  },

  // Long-term Insights (summarized)
  insights: {
    key_learnings: string[],
    common_mistakes: string[],
    growth_areas: string[],
    expertise_areas: string[],
  },
}
```

### 2. Conversation Sessions (`users/{userId}/conversations/{sessionId}`)

```typescript
{
  session_id: string,
  user_id: string,
  started_at: datetime,
  ended_at: datetime,

  messages: {
    message_id: string,
    role: "user" | "assistant",
    content: string,
    timestamp: datetime,

    // Metadata
    extracted_entities: {
      stocks: string[],
      sectors: string[],
      concepts: string[],
      numbers: number[],
    },

    user_intent: string,  // "seeking_explanation", "portfolio_help", "market_query"
    sentiment: "positive" | "neutral" | "negative" | "confused",

    // If assistant message
    tools_used: string[],
    sources_cited: string[],
  }[],

  // Session Summary
  summary: {
    main_topic: string,
    key_points: string[],
    action_items: string[],
    learning_outcomes: string[],
  },

  // Session Metadata
  metadata: {
    platform: "web" | "mobile",
    feature_context: "chat" | "community" | "portfolio" | "brief",
  },
}
```

### 3. User Actions Log (`users/{userId}/actions/{actionId}`)

```typescript
{
  action_id: string,
  user_id: string,
  timestamp: datetime,

  action_type: "portfolio_add" | "portfolio_remove" | "question_asked" |
               "discussion_created" | "search_performed" | "brief_read" |
               "stock_researched" | "setting_changed",

  action_data: {
    // Varies by action_type
    stock?: string,
    sector?: string,
    query?: string,
    result?: string,
  },

  context: {
    session_id: string,
    feature: string,
    previous_action?: string,
  },
}
```

### 4. Memory Embeddings (for semantic search)

```typescript
{
  embedding_id: string,
  user_id: string,
  content: string,  // Short summary of what was discussed
  embedding: number[],  // Vector embedding
  timestamp: datetime,
  conversation_id: string,
  importance_score: number,  // 0-1, for prioritization
}
```

## Implementation Plan

### Phase 1: Core Memory Infrastructure

#### Step 1.1: Update Firebase Collections

**File:** `backend/firebase_admin_setup.py`

```python
class Collections:
    # ... existing collections ...

    # Memory Collections
    USER_MEMORY = "user_memory"  # users/{userId}/memory/main
    CONVERSATION_SESSIONS = "conversation_sessions"
    USER_ACTIONS = "user_actions"
    MEMORY_EMBEDDINGS = "memory_embeddings"
```

#### Step 1.2: Create Memory Models

**File:** `backend/models/memory.py`

Define Pydantic models for:
- `UserMemoryDoc`
- `ConversationSessionDoc`
- `UserActionDoc`
- `MemoryEmbeddingDoc`

#### Step 1.3: Create Memory Service

**File:** `backend/services/memory_service.py`

```python
class MemoryService:
    async def get_user_memory(self, user_id: str) -> UserMemoryDoc
    async def update_user_memory(self, user_id: str, updates: dict)
    async def save_conversation_message(self, user_id: str, message: dict)
    async def log_user_action(self, user_id: str, action: dict)
    async def get_relevant_context(self, user_id: str, query: str) -> str
    async def summarize_conversation(self, session_id: str) -> dict
```

### Phase 2: Memory Capture

#### Step 2.1: Chat Integration

**File:** `backend/routes/chat.py` (modify existing)

```python
# After each user message
await memory_service.save_conversation_message(
    user_id=user_id,
    message={
        "role": "user",
        "content": message,
        "timestamp": datetime.now(),
    }
)

# After agent response
await memory_service.save_conversation_message(
    user_id=user_id,
    message={
        "role": "assistant",
        "content": response,
        "tools_used": tools_used,
        "timestamp": datetime.now(),
    }
)
```

#### Step 2.2: Entity Extraction

**File:** `backend/services/entity_extractor.py`

```python
class EntityExtractor:
    def extract_entities(self, text: str) -> dict:
        """Extract stocks, sectors, concepts from text"""
        return {
            "stocks": self._extract_stocks(text),
            "sectors": self._extract_sectors(text),
            "concepts": self._extract_concepts(text),
        }
```

#### Step 2.3: Action Logging Middleware

**File:** `backend/middleware/action_logger.py`

```python
@app.middleware("http")
async def log_user_actions(request: Request, call_next):
    """Log significant user actions"""
    response = await call_next(request)

    if request.method == "POST":
        await detect_and_log_action(request)

    return response
```

### Phase 3: Context Injection

#### Step 3.1: Memory Retrieval for Agent

**File:** `backend/agent/react_agent.py` (modify existing)

```python
async def chat(self, message: str, user_id: str = None):
    # Get user memory
    if user_id:
        memory_context = await memory_service.get_relevant_context(
            user_id=user_id,
            query=message
        )

        # Inject into system prompt
        enhanced_system_prompt = f"""
        {base_system_prompt}

        === USER MEMORY ===
        {memory_context}
        === END USER MEMORY ===

        Use this context to personalize your response.
        """
```

#### Step 3.2: Smart Context Selection

**File:** `backend/services/context_selector.py`

```python
class ContextSelector:
    async def select_relevant_context(
        self,
        user_id: str,
        query: str,
        max_tokens: int = 1000
    ) -> str:
        """
        Select most relevant memory context without exceeding token budget

        Priority:
        1. Recent context (last 7 days)
        2. Semantically similar past conversations
        3. User preferences and profile
        4. Portfolio context (if relevant)
        """
```

### Phase 4: Progressive Learning

#### Step 4.1: Profile Builder

**File:** `backend/services/profile_builder.py`

```python
class ProfileBuilder:
    async def update_user_profile(self, user_id: str):
        """
        Analyze user interactions to update profile

        - Detect experience level from question complexity
        - Identify sectors of interest from searches
        - Determine preferred response style
        - Track learning progress
        """

    async def detect_experience_level(self, conversations: list) -> str:
        """Beginner, Intermediate, Advanced, Expert"""

    async def identify_interests(self, actions: list) -> list:
        """Extract topics user cares about"""

    async def analyze_patterns(self, sessions: list) -> dict:
        """Find usage patterns"""
```

#### Step 4.2: Scheduled Profile Updates

**File:** `backend/tasks/update_profiles.py`

```python
# Background task (runs daily)
async def update_all_user_profiles():
    """Update user profiles based on recent activity"""
    users = get_active_users()

    for user in users:
        await profile_builder.update_user_profile(user.id)
```

### Phase 5: Memory Summarization

#### Step 5.1: Conversation Summarizer

**File:** `backend/services/conversation_summarizer.py`

```python
class ConversationSummarizer:
    async def summarize_conversation(self, session_id: str) -> dict:
        """
        Use Claude to summarize conversation

        Returns:
        - Main topic
        - Key points discussed
        - Action items
        - Learning outcomes
        - Important entities mentioned
        """

    async def compress_old_memories(self, user_id: str):
        """
        Compress conversations older than 30 days
        Keep only summaries, discard full messages
        """
```

#### Step 5.2: Smart Token Management

**File:** `backend/services/token_manager.py`

```python
class TokenManager:
    def calculate_token_count(self, text: str) -> int:
        """Estimate token count"""

    def fit_context_to_budget(
        self,
        contexts: list,
        max_tokens: int
    ) -> list:
        """Select contexts that fit within token budget"""
```

### Phase 6: User Controls

#### Step 6.1: Memory Management API

**File:** `backend/routes/memory.py`

```python
@router.get("/memory/profile")
async def get_user_profile(user_id: str):
    """Get user's learned profile"""

@router.put("/memory/profile")
async def update_user_profile(user_id: str, updates: dict):
    """Manually update profile"""

@router.delete("/memory/conversations")
async def clear_conversations(user_id: str, before_date: str):
    """Delete old conversations"""

@router.get("/memory/export")
async def export_memory(user_id: str):
    """Export all user memory (GDPR compliance)"""

@router.post("/memory/preferences")
async def set_memory_preferences(user_id: str, prefs: dict):
    """Control what gets remembered"""
```

#### Step 6.2: Frontend Memory Settings

**File:** `frontend/app/settings/memory/page.tsx`

```tsx
// Memory Settings Page
- View learned profile
- Edit preferences
- Clear conversation history
- Export data
- Toggle memory features
```

### Phase 7: Advanced Features

#### Step 7.1: Semantic Search

**File:** `backend/services/semantic_memory.py`

```python
class SemanticMemory:
    async def embed_memory(self, content: str) -> list:
        """Create embedding for memory"""

    async def search_similar_memories(
        self,
        query: str,
        user_id: str,
        top_k: int = 5
    ) -> list:
        """Find semantically similar past conversations"""
```

#### Step 7.2: Proactive Suggestions

**File:** `backend/services/suggestion_engine.py`

```python
class SuggestionEngine:
    async def generate_suggestions(self, user_id: str) -> list:
        """
        Based on user memory, suggest:
        - Topics to learn next
        - Stocks to research
        - Questions they might have
        - Portfolio adjustments to consider
        """
```

#### Step 7.3: Memory-Based Notifications

**File:** `backend/services/memory_notifications.py`

```python
class MemoryNotifications:
    async def check_for_relevant_updates(self, user_id: str):
        """
        If user asked about a stock last week,
        notify if there's breaking news about it
        """
```

## Implementation Checklist

### Backend - Core Infrastructure
- [ ] Update `firebase_admin_setup.py` with memory collections
- [ ] Create `models/memory.py` with all data models
- [ ] Create `services/memory_service.py` with core CRUD operations
- [ ] Create `services/entity_extractor.py` for extracting entities
- [ ] Create `services/context_selector.py` for smart context selection

### Backend - Memory Capture
- [ ] Update `routes/chat.py` to save conversation messages
- [ ] Create `middleware/action_logger.py` for automatic action logging
- [ ] Integrate entity extraction into message saving
- [ ] Add action logging to portfolio, community, search routes

### Backend - Context Injection
- [ ] Update `agent/react_agent.py` to inject memory context
- [ ] Implement token budget management
- [ ] Create context prioritization logic

### Backend - Progressive Learning
- [ ] Create `services/profile_builder.py`
- [ ] Implement experience level detection
- [ ] Implement interest identification
- [ ] Create scheduled task for profile updates

### Backend - Summarization
- [ ] Create `services/conversation_summarizer.py`
- [ ] Implement Claude-based summarization
- [ ] Create memory compression for old conversations
- [ ] Schedule daily/weekly compression tasks

### Backend - API & Controls
- [ ] Create `routes/memory.py` with all memory endpoints
- [ ] Implement export functionality (GDPR)
- [ ] Implement clear/delete functionality
- [ ] Add memory preferences endpoint

### Frontend - Settings
- [ ] Create `app/settings/memory/page.tsx`
- [ ] Show learned user profile
- [ ] Allow editing preferences
- [ ] Add export/clear buttons
- [ ] Add memory toggle controls

### Frontend - Display
- [ ] Show "Clarity remembers" indicator in chat
- [ ] Display relevant past context when useful
- [ ] Show learning progress
- [ ] Add memory insights dashboard

### Advanced Features
- [ ] Implement semantic search with embeddings
- [ ] Create suggestion engine
- [ ] Add proactive notifications based on memory
- [ ] Create memory analytics dashboard

## Example User Flows

### Flow 1: First-Time User
```
Day 1:
- User: "What is FII/DII?"
- Memory: Learns user is beginner, interested in institutional flows
- Profile: experience_level = "beginner"

Day 3:
- User: "How do I read sector rotation?"
- Memory: User is learning fundamentals, prefers educational content
- Profile: preferred_style = "detailed", interests += ["sector_analysis"]

Day 7:
- User: "Should I buy IT stocks?"
- Agent (context-aware): "I remember you've been learning about FII/DII
  flows and sector rotation. Let me explain IT sector dynamics in
  that context..."
```

### Flow 2: Returning User
```
Last conversation (2 weeks ago):
- User: "I'm researching TCS and Infosys"

Today:
- User opens chat
- Agent (proactive): "Welcome back! I noticed TCS announced Q3 results
  yesterday with a 12% YoY revenue growth. Would you like me to
  explain what this means for your research?"
```

### Flow 3: Portfolio Context
```
Action logged: User added RELIANCE, TCS, HDFCBANK to portfolio

Next day:
- User: "What happened in the market today?"
- Agent (personalized): "Let me focus on your holdings. RELIANCE was
  up 2.1% on oil price strength. TCS fell 0.8% despite strong IT
  sector performance. HDFCBANK gained 1.5% on RBI rate cut expectations..."
```

## Privacy & Ethics

### What We Track
✅ Conversation topics and patterns
✅ Learning progress and interests
✅ Portfolio context (stocks held)
✅ Feature usage patterns
✅ Preferences and settings

### What We DON'T Track
❌ Personal financial details (income, net worth)
❌ Specific investment amounts
❌ Real trades or transactions
❌ Identity beyond user_id
❌ Location beyond timezone

### User Controls
- ✅ View everything we've learned
- ✅ Edit learned profile manually
- ✅ Clear conversation history
- ✅ Export all data (GDPR)
- ✅ Turn off memory features
- ✅ Set memory retention period

## Success Metrics

### Technical
- Memory retrieval latency < 100ms
- Context injection adds < 500 tokens on average
- Profile accuracy > 85% (user validation)
- Zero memory leaks between users

### User Experience
- Users report responses feel "personalized"
- Reduced repeated questions
- Faster learning curve for beginners
- Increased engagement (return visits)

## Rollout Plan

### Week 1: Core Infrastructure
- Implement data models
- Set up Firestore collections
- Build basic memory service

### Week 2: Memory Capture
- Integrate chat logging
- Add entity extraction
- Implement action logging

### Week 3: Context Injection
- Update agent with memory context
- Implement context selection
- Test personalization

### Week 4: Progressive Learning
- Build profile builder
- Implement summarization
- Schedule background tasks

### Week 5: User Controls
- Build memory API
- Create settings UI
- Add export/clear functionality

### Week 6: Polish & Testing
- Advanced features
- Performance optimization
- User testing
- Launch

## Estimated Effort

- **Backend**: 40 hours
- **Frontend**: 16 hours
- **Testing**: 12 hours
- **Documentation**: 4 hours
- **Total**: ~72 hours (2 weeks full-time)

---

Ready to implement? Let's start with Phase 1: Core Memory Infrastructure! 🚀
