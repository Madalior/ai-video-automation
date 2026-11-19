"""
keyword_caption_detector.py - Thousand Sunny V2 Keyword Caption Detector
Self-contained keyword detection engine for dynamic viral captions.
Detects proper nouns, statistics, emotional trigger words, and hooks.
Supports LLM routing with fast deterministic rules-based fallback.
"""

import os
import re
import json
from typing import Optional, Set, List, Dict, Any

# Emotion/hook words that pop in viral 2-sword captions
ALWAYS_HIGHLIGHT = {
    "never", "always", "insane", "crazy", "literally", "actually",
    "honestly", "basically", "worst", "best", "biggest", "first",
    "last", "only", "every", "million", "billion", "thousand",
    "secret", "truth", "real", "fake", "free", "instantly",
    "immediately", "suddenly", "finally", "seriously", "absolutely",
    "incredible", "unbelievable", "impossible", "legendary", "viral",
    "shocking", "breaking", "exclusive", "rare", "hidden", "leaked",
    "god", "king", "pirate", "one piece", "gear", "haki", "punch",
    "wano", "luffy", "kaido", "ace", "speed", "stream", "money"
}

class CaptionKeywordDetector:
    """
    Detects which words in a caption transcript should be highlighted
    with vibrant accent colors and deep neon glow.
    """

    def __init__(self):
        pass

    def detect(self, words: List[Dict[str, Any]], max_keywords: int = 6) -> Set[str]:
        """
        Given a list of word dicts [{"text": "WORD", "start": 0.0, "end": 0.3}],
        returns a set of uppercase words that should be highlighted.
        """
        if not words:
            return set()

        sentence = " ".join(w.get("text", w.get("word", "")) for w in words)

        # Try LLM first if available, fall back to rules
        result = self._detect_with_llm(sentence, max_keywords)
        if result:
            return result

        return self._detect_with_rules(words, max_keywords)

    def _detect_with_llm(self, sentence: str, max_keywords: int) -> Optional[Set[str]]:
        """Ask LLM which words to highlight in the caption."""
        prompt = f"""You are a viral short-form video editor specializing in high-retention captions.

Given this spoken transcript, pick up to {max_keywords} words to highlight with neon accent colors.
Choose words that are:
- Proper nouns (people's names, places, brands)
- Numbers or statistics ("$1000", "3X", "100%", "20")
- Emotionally powerful words ("NEVER", "INSANE", "CRAZY", "BEST", "TRUTH")
- The primary subject/verb of the sentence
- Hook words that maximize viewer retention

Caption text: "{sentence}"

Return ONLY a JSON object like this:
{{"keywords": ["WORD1", "WORD2", "WORD3"]}}

Rules:
- Return words in UPPERCASE exactly as they appear
- Maximum {max_keywords} words
- Only return words that actually appear in the caption
- Do NOT add punctuation
"""
        try:
            from thousand_sunny.utils.llm_router import get_llm_configs
            from openai import OpenAI

            configs = get_llm_configs()
            if not configs:
                return None

            cfg = configs[0]
            client = OpenAI(base_url=cfg.base_url, api_key=cfg.api_key)
            model = cfg.models[0] if cfg.models else "nvidia/nemotron-3-super:free"

            resp = client.chat.completions.create(
                model=model,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=120
            )
            content = resp.choices[0].message.content.strip()

            if "```" in content:
                match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", content, re.DOTALL)
                if match:
                    content = match.group(1)
                else:
                    content = content.replace("```json", "").replace("```", "").strip()

            data = json.loads(content)
            keywords = data.get("keywords", [])

            result = set()
            for kw in keywords:
                clean = re.sub(r"[^\w]", "", str(kw)).upper()
                if clean:
                    result.add(clean)

            return result if result else None
        except Exception:
            return None

    def _detect_with_rules(self, words: List[Dict[str, Any]], max_keywords: int) -> Set[str]:
        """
        Fast rules-based fallback:
        1. Proper nouns (starts with capital letter)
        2. Numbers or currency ($100, 50%, 2026)
        3. Known emotional triggers
        """
        result = set()

        for w in words:
            raw = w.get("text", w.get("word", "")).strip()
            clean = re.sub(r"[^\w]", "", raw).upper()

            if not clean:
                continue

            # Proper noun: raw text capitalized
            if raw and raw[0].isupper() and len(raw) > 1 and clean.lower() not in {"the", "and", "but", "for", "with"}:
                result.add(clean)

            # Numbers or statistics
            if re.search(r"\d", raw):
                result.add(clean)

            # Emotional trigger words
            if clean.lower() in ALWAYS_HIGHLIGHT:
                result.add(clean)

            if len(result) >= max_keywords:
                break

        return result

