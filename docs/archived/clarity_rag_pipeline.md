# Clarity AI - RAG Pipeline Architecture (Part 2)
## Sections 9-12: Today Pipeline, Safety, Infrastructure, Monitoring

---

## 9. Today-Aware Pipeline (Continued)

### 9.1 Market Snapshot Service (Continued)

```python
class MarketSnapshotService:
    """Fetch real-time market data for today queries"""
    
    def __init__(self, config: SnapshotConfig):
        self.nse_api = NSEApiClient(config.nse_config)
        self.cache = RedisCache(config.redis_url)
        self.cache_ttl = 300  # 5 minutes
    
    async def get_snapshot(self) -> MarketSnapshot:
        """
        Get current market snapshot
        
        Returns:
            MarketSnapshot with latest data
        """
        # Check cache first
        cached = await self.cache.get("market_snapshot")
        if cached:
            return MarketSnapshot(**cached)
        
        # Fetch fresh data
        nifty_data = await self.nse_api.get_index("NIFTY 50")
        sensex_data = await self._fetch_sensex()
        sector_data = await self.nse_api.get_sector_indices()
        fii_dii_data = await self._fetch_fii_dii()
        
        snapshot = MarketSnapshot(
            date=datetime.now(timezone('Asia/Kolkata')),
            status=self._determine_market_status(),
            nifty_value=nifty_data['last'],
            nifty_change=nifty_data['pChange'],
            sensex_value=sensex_data['last'],
            sensex_change=sensex_data['pChange'],
            top_gainer=self._find_top_gainer(sector_data),
            top_gainer_change=sector_data[self._find_top_gainer(sector_data)]['pChange'],
            top_loser=self._find_top_loser(sector_data),
            top_loser_change=sector_data[self._find_top_loser(sector_data)]['pChange'],
            fii_flow=fii_dii_data.get('fii', 0),
            dii_flow=fii_dii_data.get('dii', 0),
            vix=await self.nse_api.get_vix(),
            volume_vs_avg=await self._calculate_volume_ratio()
        )
        
        # Cache the snapshot
        await self.cache.set(
            "market_snapshot", 
            snapshot.__dict__, 
            ttl=self.cache_ttl
        )
        
        return snapshot
    
    def _determine_market_status(self) -> str:
        """Determine if market is open, closed, or pre-open"""
        now = datetime.now(timezone('Asia/Kolkata'))
        
        # Check if weekend
        if now.weekday() >= 5:
            return "CLOSED"
        
        # Check time
        market_open = now.replace(hour=9, minute=15, second=0)
        market_close = now.replace(hour=15, minute=30, second=0)
        pre_open_start = now.replace(hour=9, minute=0, second=0)
        
        if pre_open_start <= now < market_open:
            return "PRE_OPEN"
        elif market_open <= now <= market_close:
            return "OPEN"
        else:
            return "CLOSED"
```

### 9.2 Event Retrieval Service

```python
class EventRetrievalService:
    """Retrieve relevant events for today's market movement"""
    
    def __init__(self, config: EventConfig):
        self.vector_store = ClarityVectorStore(config.vector_config)
        self.news_api = NewsApiClient(config.news_api_key)
        self.lookback_hours = 48
    
    async def get_recent_events(self) -> List[Dict]:
        """
        Get events from last 24-48 hours that could explain today's move
        
        Returns:
            List of recent events with metadata
        """
        cutoff_time = datetime.utcnow() - timedelta(hours=self.lookback_hours)
        
        # Get from vector store (already ingested)
        stored_events = self.vector_store.query(
            query_embedding=None,  # Time-based query
            top_k=20,
            filters={
                "date": {"$gte": cutoff_time.isoformat()}
            },
            namespaces=["recent_events"]
        )
        
        # Get fresh news (not yet ingested)
        fresh_news = await self._fetch_fresh_news()
        
        # Combine and deduplicate
        all_events = self._deduplicate(stored_events + fresh_news)
        
        # Categorize by type
        categorized = self._categorize_events(all_events)
        
        return categorized
    
    def _categorize_events(self, events: List[Dict]) -> List[Dict]:
        """
        Categorize events by type for relevance filtering
        
        Categories:
        - RBI/Government policy
        - Corporate earnings
        - Global overnight cues
        - Sector-specific news
        - Corporate actions
        """
        for event in events:
            content = event.get('content', '').lower()
            
            if any(kw in content for kw in ['rbi', 'monetary policy', 'repo rate', 'sebi']):
                event['category'] = 'POLICY'
            elif any(kw in content for kw in ['earnings', 'quarter', 'profit', 'revenue', 'q1', 'q2', 'q3', 'q4']):
                event['category'] = 'EARNINGS'
            elif any(kw in content for kw in ['us markets', 'dow', 'nasdaq', 'fed', 'global', 'overnight']):
                event['category'] = 'GLOBAL'
            elif any(kw in content for kw in ['it sector', 'banking', 'pharma', 'auto', 'fmcg', 'metal']):
                event['category'] = 'SECTOR'
            else:
                event['category'] = 'OTHER'
        
        return events
```

### 9.3 Relevance Filter

```python
class RelevanceFilter:
    """
    Filter events to identify those plausibly explaining today's move
    
    Critical: If no clear trigger exists, the system must say so
    """
    
    def __init__(self, config: FilterConfig):
        self.llm_client = LLMClient(config.llm_config)
        self.min_confidence = 0.6
    
    async def filter_relevant_events(
        self,
        market_snapshot: MarketSnapshot,
        events: List[Dict]
    ) -> FilterResult:
        """
        Filter events that plausibly explain today's move
        
        Args:
            market_snapshot: Today's market data
            events: List of recent events
            
        Returns:
            FilterResult with relevant events and confidence
        """
        # Quick check: Is there anything to explain?
        if abs(market_snapshot.nifty_change) < 0.3:
            # Sideways day - likely no single trigger
            return FilterResult(
                relevant_events=[],
                confidence=0.0,
                is_sideways=True,
                explanation="Market moved within normal range (±0.3%)"
            )
        
        # Score each event for relevance
        scored_events = []
        for event in events:
            score = await self._score_relevance(event, market_snapshot)
            if score >= self.min_confidence:
                scored_events.append({
                    **event,
                    'relevance_score': score
                })
        
        # Sort by relevance
        scored_events.sort(key=lambda x: x['relevance_score'], reverse=True)
        
        # Take top 2-3 most relevant
        top_events = scored_events[:3]
        
        # Calculate overall confidence
        if not top_events:
            overall_confidence = 0.3  # No clear trigger
        else:
            overall_confidence = top_events[0]['relevance_score']
        
        return FilterResult(
            relevant_events=top_events,
            confidence=overall_confidence,
            is_sideways=False,
            explanation=None
        )
    
    async def _score_relevance(
        self, 
        event: Dict, 
        snapshot: MarketSnapshot
    ) -> float:
        """
        Score how likely an event explains today's move
        
        Factors:
        - Timing (closer to market open = higher)
        - Category match (policy for broad moves, earnings for single stock)
        - Sector alignment (IT news for IT-led moves)
        - Magnitude match (big news for big moves)
        """
        score = 0.5  # Base score
        
        # Timing factor
        event_time = datetime.fromisoformat(event['metadata']['date'])
        hours_ago = (datetime.utcnow() - event_time).total_seconds() / 3600
        if hours_ago < 6:
            score += 0.2
        elif hours_ago < 12:
            score += 0.1
        
        # Category alignment
        if event['category'] == 'POLICY' and abs(snapshot.nifty_change) > 1.0:
            score += 0.2
        elif event['category'] == 'GLOBAL' and snapshot.nifty_change < -0.5:
            score += 0.15
        
        # Sector alignment
        if event['category'] == 'SECTOR':
            event_sector = self._extract_sector(event)
            if event_sector == snapshot.top_loser and snapshot.nifty_change < 0:
                score += 0.25
            elif event_sector == snapshot.top_gainer and snapshot.nifty_change > 0:
                score += 0.25
        
        return min(score, 1.0)
```

### 9.4 Today Pipeline Orchestrator

```python
class TodayAwarePipeline:
    """
    Complete pipeline for handling "today" queries
    
    Flow:
    1. Get market snapshot
    2. Retrieve recent events
    3. Filter for relevance
    4. Find historical parallels
    5. Assemble context
    6. Generate response with mini-template
    """
    
    def __init__(self, config: TodayPipelineConfig):
        self.snapshot_service = MarketSnapshotService(config.snapshot_config)
        self.event_service = EventRetrievalService(config.event_config)
        self.relevance_filter = RelevanceFilter(config.filter_config)
        self.historical_finder = HistoricalParallelFinder(config.historical_config)
        self.context_assembler = ContextAssembler(config.assembler_config)
        self.llm_client = LLMClient(config.llm_config)
    
    async def process(self, query: str) -> Response:
        """
        Process a today query through the full pipeline
        
        Args:
            query: User's question about today's market
            
        Returns:
            Response with mini-template format
        """
        # Step 1: Get market snapshot
        snapshot = await self.snapshot_service.get_snapshot()
        
        # Step 2: Retrieve recent events
        events = await self.event_service.get_recent_events()
        
        # Step 3: Filter for relevance
        filter_result = await self.relevance_filter.filter_relevant_events(
            snapshot, events
        )
        
        # Step 4: Handle sideways/boring day
        if filter_result.is_sideways:
            return self._generate_sideways_response(snapshot)
        
        # Step 5: Find historical parallels
        historical = await self.historical_finder.find_parallels(
            snapshot=snapshot,
            events=filter_result.relevant_events
        )
        
        # Step 6: Assemble context
        context = self.context_assembler.assemble_today(
            market_snapshot=snapshot,
            event_chunks=filter_result.relevant_events,
            historical_parallels=historical
        )
        
        # Step 7: Generate response
        response = await self.llm_client.generate(
            query=query,
            context=context,
            template="TODAY_MINI"
        )
        
        # Step 8: Check confidence and adjust if needed
        if filter_result.confidence < 0.5:
            response = self._add_uncertainty_emphasis(response)
        
        return Response(
            answer=response.text,
            sources=self._extract_sources(filter_result, historical),
            template_used="TEMPLATE_C_MINI",
            confidence=filter_result.confidence,
            market_snapshot=snapshot
        )
    
    def _generate_sideways_response(self, snapshot: MarketSnapshot) -> Response:
        """Generate response for boring/sideways day"""
        
        text = f"""**What Happened Today**

Nifty 50 closed nearly unchanged today, at {snapshot.nifty_value:,.0f} ({snapshot.nifty_change:+.2f}%). No sector moved more than 0.5% in either direction. Trading volume was {self._describe_volume(snapshot.volume_vs_avg)}.

**Likely Reasons**

There isn't a single clear reason today. Markets were mostly flat, with small moves driven by routine activity. No major news, policy announcements, or earnings releases coincided with today's session.

**What History Suggests**

Flat days are normal. On average, Indian markets see 15-20 sessions per quarter where Nifty moves less than 0.3%. These often occur before scheduled events when traders prefer to wait rather than take positions.

**So What Does This Mean**

Not every day has a story. Sometimes markets simply consolidate while participants wait for new information.

**What We Still Don't Know**

- Whether tomorrow's session will bring the catalyst traders appear to be waiting for
- Whether the low movement reflects genuine indecision or simply reduced participation"""
        
        return Response(
            answer=text,
            sources=[],
            template_used="SIDEWAYS_RESPONSE",
            confidence=0.9,
            market_snapshot=snapshot
        )
```

---

## 10. Safety & Compliance Layer

### 10.1 Language Filter

```python
class LanguageFilter:
    """
    Filter AI responses to ensure compliance with Clarity's language rules
    
    Prohibited: Buy, Sell, Hold, Target, Will, Guaranteed, etc.
    Required: Uncertainty acknowledgment, sources, India-first
    """
    
    def __init__(self):
        self.prohibited_patterns = [
            # Advisory language
            (r'\b(buy|sell|hold)\b', 'ADVISORY'),
            (r'\btarget\s*(price)?\b', 'ADVISORY'),
            (r'\bstop.?loss\b', 'ADVISORY'),
            (r'\b(you should|you must|i recommend)\b', 'ADVISORY'),
            
            # Certainty language
            (r'\bwill\s+(definitely|certainly|surely)\b', 'CERTAINTY'),
            (r'\bguarantee[ds]?\b', 'CERTAINTY'),
            (r'\bdefinitely\b', 'CERTAINTY'),
            (r'\bcertainly\b', 'CERTAINTY'),
            
            # Trading signals
            (r'\bbreakout\b', 'TRADING_SIGNAL'),
            (r'\bbreakdown\b', 'TRADING_SIGNAL'),
            (r'\breversal\b', 'TRADING_SIGNAL'),
            
            # Fear amplification
            (r'\b(massive|huge|devastating|catastrophic)\b', 'FEAR_AMPLIFICATION'),
            (r'\bonce in a lifetime\b', 'FEAR_AMPLIFICATION'),
            (r'\bnever before seen\b', 'FEAR_AMPLIFICATION'),
        ]
        
        self.required_patterns = [
            (r'(we (still )?(don\'t|do not) know|what we still don\'t know|uncertainty)', 'UNCERTAINTY'),
            (r'(source|based on|according to)', 'SOURCING'),
        ]
    
    def check_response(self, response: str) -> FilterResult:
        """
        Check response for compliance
        
        Args:
            response: Generated response text
            
        Returns:
            FilterResult with violations and requirements met
        """
        response_lower = response.lower()
        
        violations = []
        for pattern, category in self.prohibited_patterns:
            if re.search(pattern, response_lower, re.IGNORECASE):
                violations.append({
                    'pattern': pattern,
                    'category': category,
                    'severity': 'HIGH' if category == 'ADVISORY' else 'MEDIUM'
                })
        
        requirements_met = []
        requirements_missing = []
        for pattern, requirement in self.required_patterns:
            if re.search(pattern, response_lower, re.IGNORECASE):
                requirements_met.append(requirement)
            else:
                requirements_missing.append(requirement)
        
        return FilterResult(
            is_compliant=len(violations) == 0 and 'UNCERTAINTY' in requirements_met,
            violations=violations,
            requirements_met=requirements_met,
            requirements_missing=requirements_missing
        )
    
    def sanitize_response(self, response: str) -> str:
        """
        Attempt to sanitize non-compliant response
        
        Note: In production, non-compliant responses should be regenerated,
        not sanitized. This is a fallback.
        """
        sanitized = response
        
        replacements = {
            r'\bwill definitely\b': 'historically has',
            r'\bguaranteed\b': 'possible',
            r'\bmassive\b': 'significant',
            r'\bdevastating\b': 'substantial',
            r'\bcatastrophic\b': 'severe',
        }
        
        for pattern, replacement in replacements.items():
            sanitized = re.sub(pattern, replacement, sanitized, flags=re.IGNORECASE)
        
        return sanitized
```

### 10.2 Confidence Threshold Manager

```python
class ConfidenceThresholdManager:
    """
    Manage confidence thresholds for retrieval and response generation
    
    Key principle: If retrieval confidence < threshold, refuse to speculate
    """
    
    def __init__(self, config: ThresholdConfig):
        self.thresholds = {
            'retrieval_min': 0.6,      # Minimum retrieval score to use chunk
            'response_min': 0.5,       # Minimum to generate response
            'high_confidence': 0.8,    # Threshold for confident response
            'escalation': 0.4          # Below this, escalate to human review
        }
    
    def should_generate_response(
        self,
        retrieval_scores: List[float],
        query_type: QueryType
    ) -> Tuple[bool, str]:
        """
        Determine if we should generate a response
        
        Args:
            retrieval_scores: Scores from retrieval
            query_type: Type of query
            
        Returns:
            Tuple of (should_generate, reason)
        """
        if not retrieval_scores:
            return False, "NO_RETRIEVAL"
        
        best_score = max(retrieval_scores)
        avg_score = sum(retrieval_scores) / len(retrieval_scores)
        
        if best_score < self.thresholds['retrieval_min']:
            return False, "LOW_RETRIEVAL_CONFIDENCE"
        
        if avg_score < self.thresholds['response_min']:
            return False, "LOW_AVERAGE_CONFIDENCE"
        
        return True, "OK"
    
    def get_escalation_script(self, reason: str) -> str:
        """Get appropriate escalation script for low confidence"""
        
        scripts = {
            "NO_RETRIEVAL": """I do not have enough information in my knowledge base to answer this question accurately.

Would you like me to:
1. Explain how similar situations have historically played out in Indian markets?
2. Clarify what specific aspect you're interested in so I can search more effectively?""",
            
            "LOW_RETRIEVAL_CONFIDENCE": """I do not have enough current data to explain this fully.

Would you like me to show how similar situations played out historically in Indian markets instead? That might give you useful context while we wait for more information.""",
            
            "LOW_AVERAGE_CONFIDENCE": """The available information on this topic is limited in my knowledge base.

I can share what I do have, but I want to be upfront that my confidence in the explanation is lower than usual. Would you like me to proceed with that caveat, or would you prefer I focus on a related topic where I have stronger information?"""
        }
        
        return scripts.get(reason, scripts["LOW_RETRIEVAL_CONFIDENCE"])
```

### 10.3 Audit Logger

```python
import json
from datetime import datetime
from typing import Optional, Dict, Any

class AuditLogger:
    """
    Log all queries, retrievals, and responses for compliance audit
    
    Required for regulatory compliance and system improvement
    """
    
    def __init__(self, config: AuditConfig):
        self.firestore = FirestoreClient(config.firestore_project)
        self.collection = "audit_logs"
    
    async def log_interaction(
        self,
        interaction_id: str,
        user_id: str,
        query: str,
        query_classification: QueryClassification,
        retrieval_results: List[Dict],
        response: Response,
        filter_result: Optional[FilterResult] = None
    ) -> None:
        """
        Log complete interaction for audit
        
        Args:
            interaction_id: Unique ID for this interaction
            user_id: User identifier (anonymized)
            query: Original user query
            query_classification: How query was classified
            retrieval_results: What was retrieved
            response: Generated response
            filter_result: Language filter results
        """
        log_entry = {
            "interaction_id": interaction_id,
            "timestamp": datetime.utcnow().isoformat(),
            "user_id_hash": self._hash_user_id(user_id),
            
            "query": {
                "text": query,
                "classification": query_classification.query_type.value,
                "classification_confidence": query_classification.confidence,
                "was_refusal": query_classification.requires_refusal
            },
            
            "retrieval": {
                "chunks_retrieved": len(retrieval_results),
                "top_score": retrieval_results[0]['score'] if retrieval_results else None,
                "sources_used": [r['metadata']['source_type'] for r in retrieval_results[:5]],
                "time_range": self._calculate_time_range(retrieval_results)
            },
            
            "response": {
                "template_used": response.template_used,
                "confidence": response.confidence,
                "length_chars": len(response.answer),
                "is_refusal": response.is_refusal if hasattr(response, 'is_refusal') else False
            },
            
            "compliance": {
                "passed_filter": filter_result.is_compliant if filter_result else None,
                "violations": filter_result.violations if filter_result else [],
                "uncertainty_acknowledged": 'UNCERTAINTY' in (filter_result.requirements_met if filter_result else [])
            }
        }
        
        await self.firestore.add(self.collection, log_entry)
    
    async def log_refusal(
        self,
        interaction_id: str,
        user_id: str,
        query: str,
        refusal_reason: str
    ) -> None:
        """Log when a query is refused"""
        
        log_entry = {
            "interaction_id": interaction_id,
            "timestamp": datetime.utcnow().isoformat(),
            "user_id_hash": self._hash_user_id(user_id),
            "event_type": "REFUSAL",
            "query": query,
            "refusal_reason": refusal_reason
        }
        
        await self.firestore.add(self.collection, log_entry)
```

---

## 11. Infrastructure & Deployment

### 11.1 Infrastructure Diagram

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                        CLARITY INFRASTRUCTURE (GCP)                             │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                         FRONTEND (Vercel)                               │   │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │   │
│  │  │   Next.js PWA   │  │   Edge Functions│  │   CDN Cache     │         │   │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘         │   │
│  └──────────────────────────────────┬──────────────────────────────────────┘   │
│                                     │                                          │
│                                     ▼                                          │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                    API LAYER (Cloud Run)                                │   │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │   │
│  │  │  FastAPI App    │  │   Rate Limiter  │  │   Auth Service  │         │   │
│  │  │  (Query API)    │  │   (Redis)       │  │   (Firebase)    │         │   │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘         │   │
│  └──────────────────────────────────┬──────────────────────────────────────┘   │
│                                     │                                          │
│                    ┌────────────────┼────────────────┐                         │
│                    │                │                │                         │
│                    ▼                ▼                ▼                         │
│  ┌────────────────────┐ ┌────────────────────┐ ┌────────────────────┐         │
│  │   QUERY PIPELINE   │ │   INGESTION JOBS   │ │   SNAPSHOT SVC     │         │
│  │   (Cloud Run)      │ │   (Cloud Composer) │ │   (Cloud Run)      │         │
│  │                    │ │                    │ │                    │         │
│  │  • Classifier      │ │  • NSE/BSE ETL     │ │  • Market Data     │         │
│  │  • Retriever       │ │  • News Ingestion  │ │  • Real-time       │         │
│  │  • Assembler       │ │  • PDF Processing  │ │  • Caching         │         │
│  │  • LLM Client      │ │  • Embedding Gen   │ │                    │         │
│  └─────────┬──────────┘ └─────────┬──────────┘ └─────────┬──────────┘         │
│            │                      │                      │                     │
│            ▼                      ▼                      ▼                     │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                         DATA LAYER                                      │   │
│  │                                                                         │   │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │   │
│  │  │   Pinecone      │  │   Firestore     │  │   Cloud Storage │         │   │
│  │  │   (Vectors)     │  │   (Metadata)    │  │   (Raw Docs)    │         │   │
│  │  │                 │  │                 │  │                 │         │   │
│  │  │  • 768-dim      │  │  • Chunk meta   │  │  • PDFs         │         │   │
│  │  │  • 4 namespaces │  │  • User data    │  │  • CSVs         │         │   │
│  │  │  • ~1M vectors  │  │  • Audit logs   │  │  • Backups      │         │   │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘         │   │
│  │                                                                         │   │
│  │  ┌─────────────────┐  ┌─────────────────┐                              │   │
│  │  │   Redis         │  │   BigQuery      │                              │   │
│  │  │   (Cache)       │  │   (Analytics)   │                              │   │
│  │  └─────────────────┘  └─────────────────┘                              │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
│  ┌─────────────────────────────────────────────────────────────────────────┐   │
│  │                      EXTERNAL SERVICES                                  │   │
│  │  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐         │   │
│  │  │   Anthropic     │  │   NSE/BSE APIs  │  │   News APIs     │         │   │
│  │  │   (Claude API)  │  │   (Market Data) │  │                 │         │   │
│  │  └─────────────────┘  └─────────────────┘  └─────────────────┘         │   │
│  └─────────────────────────────────────────────────────────────────────────┘   │
│                                                                                 │
└─────────────────────────────────────────────────────────────────────────────────┘
```

### 11.2 Environment Configuration

```yaml
# config/production.yaml
environment: production

# API Configuration
api:
  host: 0.0.0.0
  port: 8080
  workers: 4
  timeout: 30

# Vector Store
pinecone:
  environment: gcp-starter
  index_name: clarity-knowledge-base
  dimension: 768

# LLM Configuration
llm:
  provider: anthropic
  model: claude-3-sonnet
  max_tokens: 2000
  temperature: 0.3  # Lower for factual responses

# Retrieval Configuration
retrieval:
  top_k: 10
  rerank_top_k: 5
  min_confidence: 0.6
  max_context_tokens: 4000

# Caching
redis:
  host: ${REDIS_HOST}
  port: 6379
  ttl_snapshot: 300  # 5 minutes
  ttl_query: 3600    # 1 hour

# Rate Limiting
rate_limit:
  free_tier:
    queries_per_day: 10
    queries_per_minute: 2
  paid_tier:
    queries_per_day: 100
    queries_per_minute: 10
  pro_tier:
    queries_per_day: unlimited
    queries_per_minute: 30
```

---

## 12. Monitoring & Observability

### 12.1 Key Metrics

```python
from prometheus_client import Counter, Histogram, Gauge
import time

# Query metrics
QUERY_TOTAL = Counter(
    'clarity_queries_total',
    'Total number of queries',
    ['query_type', 'template_used']
)

QUERY_LATENCY = Histogram(
    'clarity_query_latency_seconds',
    'Query processing latency',
    ['stage'],  # classification, retrieval, generation, total
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0]
)

RETRIEVAL_SCORE = Histogram(
    'clarity_retrieval_score',
    'Retrieval confidence scores',
    ['namespace'],
    buckets=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
)

# Compliance metrics
REFUSALS_TOTAL = Counter(
    'clarity_refusals_total',
    'Total number of refusals',
    ['reason']  # advisory, low_confidence, etc.
)

FILTER_VIOLATIONS = Counter(
    'clarity_filter_violations_total',
    'Language filter violations caught',
    ['category']  # advisory, certainty, fear_amplification
)

# System health
VECTOR_STORE_SIZE = Gauge(
    'clarity_vector_store_size',
    'Number of vectors in store',
    ['namespace']
)

CACHE_HIT_RATE = Gauge(
    'clarity_cache_hit_rate',
    'Cache hit rate for queries'
)


class MetricsMiddleware:
    """Middleware to collect metrics on every request"""
    
    async def __call__(self, request, call_next):
        start_time = time.time()
        
        response = await call_next(request)
        
        # Record latency
        latency = time.time() - start_time
        QUERY_LATENCY.labels(stage='total').observe(latency)
        
        return response
```

### 12.2 Alerting Rules

```yaml
# alerting/rules.yaml
groups:
  - name: clarity_alerts
    rules:
      # High latency alert
      - alert: HighQueryLatency
        expr: histogram_quantile(0.95, rate(clarity_query_latency_seconds_bucket[5m])) > 5
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High query latency detected"
          description: "95th percentile latency is above 5 seconds"
      
      # Low retrieval confidence
      - alert: LowRetrievalConfidence
        expr: histogram_quantile(0.5, rate(clarity_retrieval_score_bucket[1h])) < 0.5
        for: 30m
        labels:
          severity: warning
        annotations:
          summary: "Retrieval confidence is consistently low"
          description: "Median retrieval score is below 0.5 for 30 minutes"
      
      # High refusal rate
      - alert: HighRefusalRate
        expr: rate(clarity_refusals_total[1h]) / rate(clarity_queries_total[1h]) > 0.3
        for: 1h
        labels:
          severity: info
        annotations:
          summary: "High refusal rate detected"
          description: "More than 30% of queries are being refused"
      
      # Filter violations spike
      - alert: FilterViolationsSpike
        expr: rate(clarity_filter_violations_total[15m]) > 10
        for: 15m
        labels:
          severity: critical
        annotations:
          summary: "Spike in language filter violations"
          description: "LLM is producing non-compliant content"
```

### 12.3 Dashboard Queries

```sql
-- BigQuery: Daily query analysis
SELECT
  DATE(timestamp) as date,
  query_classification,
  template_used,
  COUNT(*) as query_count,
  AVG(response_confidence) as avg_confidence,
  COUNTIF(was_refusal) as refusal_count,
  AVG(latency_ms) as avg_latency_ms
FROM `clarity.audit_logs`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
GROUP BY date, query_classification, template_used
ORDER BY date DESC, query_count DESC;

-- Top retrieval sources
SELECT
  source_type,
  COUNT(*) as times_used,
  AVG(retrieval_score) as avg_score
FROM `clarity.audit_logs`,
UNNEST(retrieval_sources) as source_type
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 7 DAY)
GROUP BY source_type
ORDER BY times_used DESC;

-- Compliance tracking
SELECT
  DATE(timestamp) as date,
  COUNTIF(compliance_passed = true) as compliant,
  COUNTIF(compliance_passed = false) as non_compliant,
  COUNTIF(uncertainty_acknowledged = true) as uncertainty_acknowledged
FROM `clarity.audit_logs`
WHERE timestamp >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 30 DAY)
GROUP BY date
ORDER BY date DESC;
```

---

## Summary

This RAG pipeline architecture provides Clarity with:

1. **India-First Data Ingestion** — Canonical Indian market data from trusted sources only
2. **Semantic Chunking** — Context-preserving chunks with rich metadata
3. **Time-Aware Retrieval** — Balance of recent and historical content
4. **Today Pipeline** — Specialized handling for real-time market questions
5. **Compliance by Design** — Language filtering and confidence thresholds
6. **Full Observability** — Metrics, logging, and alerting for quality assurance

The system ensures that every response is grounded in evidence, maintains intellectual honesty through uncertainty acknowledgment, and never crosses into advisory territory.

---

*Clarity — Less noise. More understanding.*
