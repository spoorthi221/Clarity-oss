import re
from difflib import get_close_matches
from typing import Dict, List


class QueryEnhancer:
    """Normalizes and expands finance queries for better recall."""

    _SYNONYM_MAP: Dict[str, List[str]] = {
        "tax": ["taxation", "deduction", "itr", "income tax", "tds"],
        "insurance": ["policy", "premium", "claim", "sum assured"],
        "salary": ["income", "payslip", "ctc", "compensation"],
        "loan": ["emi", "interest", "principal", "repayment"],
        "equity": ["stock", "share", "holding", "nse", "bse"],
        "mutual fund": ["mf", "sip", "nav", "folio"],
    }

    def normalize(self, query: str) -> str:
        text = (query or "").lower().strip()
        text = re.sub(r"[^\w\s]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
        return text

    def expand(self, query: str) -> List[str]:
        normalized = self.normalize(query)
        if not normalized:
            return []

        expanded = {normalized}
        tokens = normalized.split()

        # Token-level synonym expansion.
        for token in tokens:
            if token in self._SYNONYM_MAP:
                expanded.update(self._SYNONYM_MAP[token])
            # Typo tolerance: match nearest known keys.
            close = get_close_matches(token, self._SYNONYM_MAP.keys(), n=1, cutoff=0.84)
            for guess in close:
                expanded.add(guess)
                expanded.update(self._SYNONYM_MAP[guess])

        # Phrase-level synonym expansion.
        for phrase, synonyms in self._SYNONYM_MAP.items():
            if phrase in normalized:
                expanded.update(synonyms)

        return sorted(expanded)


query_enhancer = QueryEnhancer()
