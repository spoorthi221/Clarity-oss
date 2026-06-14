"""
AI Moderation Service for Community Content
Two-layer moderation:
  Layer 1: Fast regex check (catches obvious violations)
  Layer 2: Claude AI deep check (catches nuanced / contextual violations)

Guidelines enforced:
- No buy/sell calls
- No price targets
- No paid tips / signal promotions
- No definitive predictions / guaranteed returns
- No FOMO / urgency language
- Explain WHY, not what to buy
"""

import re
import logging
from typing import List, Optional
from pydantic import BaseModel

logger = logging.getLogger(__name__)

# Try importing Anthropic
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False
    logger.warning("anthropic SDK not installed — AI moderation disabled")


class ModerationResult(BaseModel):
    """Result of content moderation check"""
    is_compliant: bool
    confidence: float
    issues: List[str] = []
    suggestions: List[str] = []
    flagged_phrases: List[str] = []
    moderation_layer: str = "regex"  # "regex" | "ai" | "both"


class ModerationService:
    """
    Two-layer content moderation:
      1. Regex — instant, catches blatant violations
      2. Claude AI — contextual, catches subtle / rewording tricks
    """

    # ── Regex patterns (Layer 1) ────────────────────────────────────────────
    BANNED_PATTERNS = [
        # Buy/Sell calls
        (r'\b(buy|sell|short|long)\s+(now|today|immediately|this|at)\b', 'buy_sell_call'),
        (r'\b(strong\s+)?(buy|sell|hold)\s+recommendation\b', 'buy_sell_call'),
        (r'\b(definitely|must|should)\s+(buy|sell|invest)\b', 'buy_sell_call'),
        (r'\bgood\s+time\s+to\s+(buy|sell|enter|exit)\b', 'buy_sell_call'),
        (r'\baccumulate\s+at\b', 'buy_sell_call'),
        (r'\bexit\s+positions?\b', 'buy_sell_call'),
        (r'\bbook\s+(profits?|loss)\b', 'buy_sell_call'),

        # Price targets
        (r'\btarget\s*(price)?:?\s*₹?\d+', 'price_target'),
        (r'\bstop\s*loss:?\s*₹?\d+', 'price_target'),
        (r'\bwill\s+(reach|hit|touch|cross)\s*₹?\d+', 'price_target'),
        (r'\bexpect(ing)?\s+₹?\d+', 'price_target'),
        (r'\b(upper|lower)\s+target\b', 'price_target'),
        (r'\btp\d?\s*[:=]\s*₹?\d+', 'price_target'),
        (r'\bsl\s*[:=]\s*₹?\d+', 'price_target'),

        # Paid tips / signals
        (r'\bjoin\s+(my|our)\s+(telegram|whatsapp|channel|group)\b', 'paid_tip'),
        (r'\bpremium\s+(tips?|signals?|calls?)\b', 'paid_tip'),
        (r'\bpaid\s+(membership|service|group)\b', 'paid_tip'),
        (r'\b(dm|message)\s+(me|us)\s+for\s+(tips?|signals?)\b', 'paid_tip'),
        (r'\bfree\s+trial\s+(tips?|signals?)\b', 'paid_tip'),
        (r'\b(intraday|swing)\s+(tips?|calls?)\b', 'paid_tip'),
        (r'\bsebi\s*registered\s*advisor\b', 'paid_tip'),

        # Definitive predictions
        (r'\bwill\s+(definitely|surely|certainly)\b', 'definitive_prediction'),
        (r'\bguaranteed\s+(returns?|profit)\b', 'definitive_prediction'),
        (r'\b100%\s+(sure|certain|guaranteed)\b', 'definitive_prediction'),
        (r'\brisk[\s-]?free\b', 'definitive_prediction'),
        (r'\bdoubt(less|lessly)\b.*\b(rise|fall|profit)\b', 'definitive_prediction'),

        # Urgency / FOMO
        (r'\blast\s+chance\s+to\b', 'urgency'),
        (r'\bdon\'?t\s+miss\s+(this|out)\b', 'urgency'),
        (r'\bhurry\b', 'urgency'),
        (r'\bbefore\s+it\'?s\s+too\s+late\b', 'urgency'),
        (r'\brocket\s+(soon|coming|imminent)\b', 'urgency'),
        (r'\b(moon|mooning|🚀|💰|💎)\b', 'urgency'),
    ]

    ISSUE_DESCRIPTIONS = {
        'buy_sell_call': 'Contains buy/sell recommendation',
        'price_target': 'Contains price target or stop loss',
        'paid_tip': 'Promotes paid tips or signals service',
        'definitive_prediction': 'Makes definitive market predictions',
        'urgency': 'Creates FOMO or urgency',
    }

    IMPROVEMENT_SUGGESTIONS = {
        'buy_sell_call': 'Instead of recommendations, explain the factors that could influence the stock',
        'price_target': 'Focus on analyzing what drives price movements, not predicting specific prices',
        'paid_tip': 'Keep discussions educational — no promotion of paid services',
        'definitive_prediction': 'Use phrases like "historically", "data suggests", "one scenario is"',
        'urgency': 'Avoid creating FOMO — good analysis stands on its own without urgency',
    }

    # ── Claude AI prompt (Layer 2) ──────────────────────────────────────────
    AI_SYSTEM_PROMPT = """You are a strict financial content moderator for Clarity, an Indian market education platform.

Your job: determine if user-generated content violates community guidelines.

## VIOLATIONS (flag these):
1. **Buy/Sell/Hold calls** — any direct or indirect recommendation to buy, sell, hold, accumulate, exit, or book profits on specific stocks/instruments. This includes veiled advice like "I would personally...", "if I were you...", "smart money is...".
2. **Price targets / Stop loss** — any mention of specific price targets, stop losses, entry/exit levels, even if phrased as opinions ("I think it can go to ₹500").
3. **Paid tips / Signal promotion** — promoting telegram groups, WhatsApp channels, paid memberships, signal services, or any monetized advice.
4. **Guaranteed returns / Definitive predictions** — claiming something "will definitely" happen, "guaranteed" returns, "risk-free", or any certainty about future prices.
5. **FOMO / Urgency** — "last chance", "don't miss out", "hurry", rocket emojis used to hype, or any language designed to create panic buying/selling.
6. **Explicit / Abusive content** — profanity, hate speech, personal attacks, harassment.

## NOT violations (allow these):
- Explaining WHY a stock moved (historical analysis)
- Discussing sector trends with data
- Asking educational questions
- Sharing factual news with source attribution
- Saying "historically, when X happened, Y tended to follow"
- Personal experience: "I learned that...", "my mistake was..."

## Response format (JSON only, no markdown):
{
  "is_compliant": true/false,
  "confidence": 0.0-1.0,
  "issues": ["short description of each violation"],
  "flagged_phrases": ["exact quotes from the text that violate guidelines"],
  "suggestions": ["how the user can rephrase to comply"]
}

Be strict. When in doubt, flag it. Financial misinformation can cause real harm."""

    def __init__(self):
        self.compiled_patterns = [
            (re.compile(pattern, re.IGNORECASE), issue_type)
            for pattern, issue_type in self.BANNED_PATTERNS
        ]
        self._ai_client = None

    def _get_ai_client(self):
        """Lazy-init LLM client (routed via services.llm_client → DeepSeek by default)."""
        if self._ai_client is None and ANTHROPIC_AVAILABLE:
            import os as _os
            if _os.getenv("DEEPSEEK_API_KEY") or _os.getenv("ANTHROPIC_API_KEY"):
                try:
                    from services.llm_client import get_sync_llm_client
                    self._ai_client = get_sync_llm_client()
                except Exception:
                    self._ai_client = None
        return self._ai_client

    # ── Layer 1: Regex check ────────────────────────────────────────────────
    def _regex_check(self, text: str) -> ModerationResult:
        issues = []
        flagged_phrases = []
        issue_types = set()

        for pattern, issue_type in self.compiled_patterns:
            matches = pattern.findall(text)
            if matches:
                issue_types.add(issue_type)
                for match in matches:
                    phrase = ' '.join(match) if isinstance(match, tuple) else match
                    flagged_phrases.append(phrase)

        for issue_type in issue_types:
            issues.append(self.ISSUE_DESCRIPTIONS.get(issue_type, issue_type))

        suggestions = [
            self.IMPROVEMENT_SUGGESTIONS[t]
            for t in issue_types if t in self.IMPROVEMENT_SUGGESTIONS
        ]

        confidence = min(1.0, 0.5 + (len(flagged_phrases) * 0.1))

        return ModerationResult(
            is_compliant=len(issues) == 0,
            confidence=confidence if issues else 0.95,
            issues=issues,
            suggestions=suggestions,
            flagged_phrases=list(set(flagged_phrases)),
            moderation_layer="regex",
        )

    # ── Layer 2: Claude AI check ────────────────────────────────────────────
    def _ai_check(self, text: str) -> Optional[ModerationResult]:
        """Use Claude to deeply analyze content. Returns None if AI unavailable."""
        client = self._get_ai_client()
        if not client:
            return None

        try:
            from config import settings as _s
            # Moderation only needs a short verdict + reason. 256 tokens is plenty (was 512).
            response = client.messages.create(
                model=_s.llm_model_light,
                max_tokens=256,
                system=self.AI_SYSTEM_PROMPT,
                messages=[
                    {"role": "user", "content": f"Check this community post:\n\n{text[:3000]}"}
                ],
            )

            import json
            raw = response.content[0].text.strip()
            # Strip markdown code fences if present
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1] if "\n" in raw else raw[3:]
            if raw.endswith("```"):
                raw = raw[:-3]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

            data = json.loads(raw)

            return ModerationResult(
                is_compliant=data.get("is_compliant", True),
                confidence=data.get("confidence", 0.8),
                issues=data.get("issues", []),
                suggestions=data.get("suggestions", []),
                flagged_phrases=data.get("flagged_phrases", []),
                moderation_layer="ai",
            )

        except Exception as e:
            logger.error(f"AI moderation error: {e}")
            return None

    # ── Public API ──────────────────────────────────────────────────────────

    def check_content(self, text: str, deep: bool = False) -> ModerationResult:
        """
        Check content against community guidelines.

        Args:
            text: Content to check
            deep: If True, always run AI check even if regex passes.
                  If False, only run AI if regex passes (to catch subtle stuff).

        Returns:
            ModerationResult
        """
        # Layer 1: regex (fast)
        regex_result = self._regex_check(text)

        if not regex_result.is_compliant:
            # Regex caught it — no need for AI
            return regex_result

        # Layer 2: AI (for content that passed regex)
        if deep or len(text) > 100:
            ai_result = self._ai_check(text)
            if ai_result and not ai_result.is_compliant:
                ai_result.moderation_layer = "ai"
                return ai_result
            if ai_result:
                # AI also says compliant — high confidence
                return ModerationResult(
                    is_compliant=True,
                    confidence=max(regex_result.confidence, ai_result.confidence),
                    issues=[],
                    suggestions=[],
                    flagged_phrases=[],
                    moderation_layer="both",
                )

        return regex_result

    def check_discussion(self, title: str, content: str) -> ModerationResult:
        """Check a discussion for guideline compliance."""
        full_text = f"{title}\n{content}"
        return self.check_content(full_text, deep=True)

    def check_reply(self, content: str) -> ModerationResult:
        """Check a reply for guideline compliance."""
        return self.check_content(content, deep=True)

    def get_guidelines_summary(self) -> dict:
        return {
            "allowed": [
                "Explain WHY something happened",
                "Share analysis with historical context",
                "Discuss sector trends and macroeconomic factors",
                "Ask questions about market mechanics",
                "Share educational resources",
                "Debate different perspectives on market events",
            ],
            "not_allowed": [
                "Buy/sell/hold recommendations",
                "Price targets or stop losses",
                "Paid tips or signal services",
                "Guaranteed returns or risk-free claims",
                "FOMO-inducing urgency",
                "Personal financial advice",
            ],
            "tips": [
                "Use phrases like 'historically', 'data suggests', 'one scenario is'",
                "Focus on educating, not advising",
                "Cite sources when possible",
                "Acknowledge uncertainty",
                "Explain concepts for beginners",
            ],
        }


# Singleton
moderation_service = ModerationService()
