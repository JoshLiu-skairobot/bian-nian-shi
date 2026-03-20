"""
Fact Extractor - Extracts verifiable factual claims from chapter text.

Used by EditorAgent (Step 1) to identify claims that need consistency checking.

Phase 4 will implement the full extraction pipeline.
"""

import re
import uuid
from typing import Any, Dict, List, Optional


class FactExtractor:
    """Extracts factual claims from chapter text with lightweight heuristics."""

    _SENTENCE_SPLIT = re.compile(r"[。！？!?;\n]+")
    _TIME_MARKERS = re.compile(
        r"(今天|昨日|昨天|明天|今夜|夜里|黎明|黄昏|春|夏|秋|冬|第[一二三四五六七八九十0-9]+天|"
        r"\d{4}年|\d+月\d+日|year|month|day|dawn|night|morning|evening)",
        re.IGNORECASE,
    )
    _WORLD_MARKERS = re.compile(
        r"(魔法|法术|咒|王国|帝国|宗门|科技|AI|机器人|飞船|星际|internet|枪|蒸汽|神殿|禁忌|规则)",
        re.IGNORECASE,
    )
    _RELATION_MARKERS = re.compile(
        r"(父亲|母亲|兄弟|姐妹|师父|徒弟|恋人|朋友|仇人|盟友|couple|friend|enemy|master|apprentice)",
        re.IGNORECASE,
    )

    async def extract_claims(
        self,
        chapter_text: str,
        known_character_names: Optional[List[str]] = None,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """Extract all verifiable claims from chapter text.

        Returns:
            {
                "character_claims": [...],
                "world_claims": [...],
                "timeline_claims": [...],
                "relationship_claims": [...]
            }
        """
        character_claims: List[Dict[str, Any]] = []
        world_claims: List[Dict[str, Any]] = []
        timeline_claims: List[Dict[str, Any]] = []
        relationship_claims: List[Dict[str, Any]] = []

        known_character_names = known_character_names or []
        sentences = self._split_sentences(chapter_text)
        for sentence, start_idx in sentences:
            text = sentence.strip()
            if not text:
                continue

            if self._TIME_MARKERS.search(text):
                timeline_claims.append(
                    self._claim("timeline", text, start_idx, start_idx + len(sentence))
                )

            if self._WORLD_MARKERS.search(text):
                world_claims.append(
                    self._claim("world", text, start_idx, start_idx + len(sentence))
                )

            if self._RELATION_MARKERS.search(text):
                relation_meta = self._extract_relation_meta(text)
                relationship_claims.append(
                    self._claim(
                        "relationship",
                        text,
                        start_idx,
                        start_idx + len(sentence),
                        meta=relation_meta,
                    )
                )

            matched_names = [n for n in known_character_names if n and n in text]
            if matched_names:
                character_claims.append(
                    self._claim(
                        "character",
                        text,
                        start_idx,
                        start_idx + len(sentence),
                        meta={"characters": matched_names},
                    )
                )

        # Fallback: if we failed to identify explicit claims, keep a small sample
        # to avoid returning an empty extraction result on short chapters.
        if not any([character_claims, world_claims, timeline_claims, relationship_claims]):
            for sentence, start_idx in sentences[:3]:
                txt = sentence.strip()
                if not txt:
                    continue
                world_claims.append(self._claim("world", txt, start_idx, start_idx + len(sentence)))

        return {
            "character_claims": character_claims,
            "world_claims": world_claims,
            "timeline_claims": timeline_claims,
            "relationship_claims": relationship_claims,
        }

    def _split_sentences(self, text: str) -> List[tuple[str, int]]:
        output: List[tuple[str, int]] = []
        cursor = 0
        for match in self._SENTENCE_SPLIT.finditer(text):
            end = match.start()
            sentence = text[cursor:end]
            if sentence.strip():
                output.append((sentence, cursor))
            cursor = match.end()
        tail = text[cursor:]
        if tail.strip():
            output.append((tail, cursor))
        return output

    def _claim(
        self,
        claim_type: str,
        claim_text: str,
        start: int,
        end: int,
        meta: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        return {
            "id": str(uuid.uuid4()),
            "type": claim_type,
            "claim_text": claim_text.strip(),
            "text_position": [max(start, 0), max(end, 0)],
            "meta": meta or {},
        }

    def _extract_relation_meta(self, text: str) -> Dict[str, Any]:
        # Very lightweight relation candidate extraction:
        # try "A和B是..." or "A是B的..."
        pair_pattern = re.compile(r"([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9]{0,7})和([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9]{0,7})")
        poss_pattern = re.compile(r"([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9]{0,7})是([\u4e00-\u9fa5A-Za-z][\u4e00-\u9fa5A-Za-z0-9]{0,7})的")

        pair_match = pair_pattern.search(text)
        if pair_match:
            return {"subject": pair_match.group(1), "object": pair_match.group(2)}

        poss_match = poss_pattern.search(text)
        if poss_match:
            return {"subject": poss_match.group(1), "object": poss_match.group(2)}

        return {}
