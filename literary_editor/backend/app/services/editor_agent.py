"""
Editor Agent - reviews chapter consistency and style using project context.
"""

import json
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..config import get_config
from ..database import get_db
from .fact_extractor import FactExtractor
from .memory_service import MemoryService


class EditorAgent:
    """Runs review checks and stores/retrieves review records."""

    def __init__(self):
        self.extractor = FactExtractor()
        self._memory_service: Optional[MemoryService] = None

    def _get_memory_service(self) -> Optional[MemoryService]:
        if self._memory_service is None:
            try:
                cfg = get_config()
                self._memory_service = MemoryService(cfg.ov_config_path, cfg.ov_data_path)
            except Exception:
                self._memory_service = None
        return self._memory_service

    async def review_chapter(
        self,
        chapter_text: str,
        project_id: str,
        chapter_id: str = "",
    ) -> Dict[str, Any]:
        context = self._load_project_context(project_id)
        claims_by_type = await self.extractor.extract_claims(
            chapter_text,
            known_character_names=context["character_names"],
        )
        extracted_claims = self._flatten_claims(claims_by_type)
        issues = self._generate_issues(chapter_text, context, extracted_claims)
        summary = self._build_summary(issues, extracted_claims)
        return {
            "issues": issues,
            "summary": summary,
            "extracted_claims": extracted_claims,
        }

    def _load_project_context(self, project_id: str) -> Dict[str, Any]:
        with get_db() as conn:
            chars = conn.execute(
                "SELECT name, relationships, description, personality FROM characters WHERE project_id = ?",
                (project_id,),
            ).fetchall()
            timeline = conn.execute(
                "SELECT label, description FROM timeline_events WHERE project_id = ? ORDER BY order_index",
                (project_id,),
            ).fetchall()
            world_row = conn.execute(
                "SELECT content_text FROM chapters WHERE project_id = ? AND title = '__world_building__'",
                (project_id,),
            ).fetchone()

        world_text = world_row["content_text"] if world_row and world_row["content_text"] else ""
        character_names = [c["name"] for c in chars if c["name"]]
        relationship_index: Dict[tuple[str, str], str] = {}
        for row in chars:
            raw_rel = row["relationships"] or "[]"
            try:
                rels = json.loads(raw_rel)
            except (json.JSONDecodeError, TypeError):
                rels = []
            for rel in rels:
                target = (rel or {}).get("target")
                relation = (rel or {}).get("relation")
                if target and relation:
                    relationship_index[(row["name"], target)] = str(relation)

        return {
            "characters": chars,
            "character_names": character_names,
            "timeline": timeline,
            "world_text": world_text,
            "relationship_index": relationship_index,
        }

    def _flatten_claims(self, claims_by_type: Dict[str, List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
        flattened: List[Dict[str, Any]] = []
        for key in ("character_claims", "relationship_claims", "world_claims", "timeline_claims"):
            for claim in claims_by_type.get(key, []):
                flattened.append(
                    {
                        "id": claim.get("id", str(uuid.uuid4())),
                        "type": claim.get("type", key.replace("_claims", "")),
                        "claim_text": claim.get("claim_text", ""),
                        "text_position": claim.get("text_position", []),
                        "meta": claim.get("meta", {}),
                    }
                )
        return flattened

    def _generate_issues(
        self,
        chapter_text: str,
        context: Dict[str, Any],
        extracted_claims: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        issues: List[Dict[str, Any]] = []
        known_names = set(context["character_names"])
        relationship_index = context["relationship_index"]
        world_text = (context["world_text"] or "").lower()

        for claim in extracted_claims:
            if claim["type"] != "relationship":
                continue
            meta = claim.get("meta", {})
            subject = meta.get("subject")
            target = meta.get("object")
            unknown = [n for n in (subject, target) if n and n not in known_names]
            if unknown:
                issues.append(
                    self._issue(
                        issue_type="ghost_reference",
                        severity="warning",
                        claim=claim,
                        conflicting_fact=f"Unknown character(s): {', '.join(unknown)}",
                        source="characters",
                        explanation="Relationship statement references characters not found in project roster.",
                        suggestion="Add characters to settings or adjust names in chapter text.",
                    )
                )
                continue

            existing = relationship_index.get((subject, target)) or relationship_index.get((target, subject))
            relation_text = claim["claim_text"]
            if existing and existing not in relation_text:
                issues.append(
                    self._issue(
                        issue_type="fact_contradiction",
                        severity="error",
                        claim=claim,
                        conflicting_fact=f"Existing relation: {subject} <-> {target}: {existing}",
                        source="character.relationships",
                        explanation="Relationship appears inconsistent with existing character settings.",
                        suggestion="Align chapter statement with canonical relation or update character data.",
                    )
                )

        if ("无魔法" in world_text or "no magic" in world_text) and re.search(
            r"(魔法|法术|spell|magic)",
            chapter_text,
            re.IGNORECASE,
        ):
            match = re.search(r"(魔法|法术|spell|magic)", chapter_text, re.IGNORECASE)
            issues.append(
                self._issue(
                    issue_type="world_violation",
                    severity="error",
                    claim={
                        "id": str(uuid.uuid4()),
                        "claim_text": match.group(0),
                        "text_position": [match.start(), match.end()],
                    },
                    conflicting_fact="World settings include a no-magic rule.",
                    source="world_building",
                    explanation="Chapter content conflicts with a hard world rule.",
                    suggestion="Remove magic usage or update world rules first.",
                )
            )

        if ("中世纪" in world_text or "medieval" in world_text) and re.search(
            r"(手机|互联网|internet|AI|机甲|飞船|枪)",
            chapter_text,
            re.IGNORECASE,
        ):
            match = re.search(r"(手机|互联网|internet|AI|机甲|飞船|枪)", chapter_text, re.IGNORECASE)
            issues.append(
                self._issue(
                    issue_type="world_violation",
                    severity="warning",
                    claim={
                        "id": str(uuid.uuid4()),
                        "claim_text": match.group(0),
                        "text_position": [match.start(), match.end()],
                    },
                    conflicting_fact="World settings suggest low-tech baseline.",
                    source="world_building",
                    explanation="Potential high-tech term found in low-tech setting.",
                    suggestion="Clarify as an intentional exception or revise wording.",
                )
            )

        timeline_labels = " ".join(
            [(r["label"] or "") + " " + (r["description"] or "") for r in context["timeline"]]
        ).lower()
        if timeline_labels and re.search(r"(十年后|20年后|三十年后|100年后)", chapter_text):
            jump = re.search(r"(十年后|20年后|三十年后|100年后)", chapter_text)
            issues.append(
                self._issue(
                    issue_type="timeline_conflict",
                    severity="warning",
                    claim={
                        "id": str(uuid.uuid4()),
                        "claim_text": jump.group(0),
                        "text_position": [jump.start(), jump.end()],
                    },
                    conflicting_fact="Large time jump detected against existing timeline context.",
                    source="timeline",
                    explanation="A major jump may skip required events in project timeline.",
                    suggestion="Confirm chronology and add missing events if intentional.",
                )
            )

        for match in re.finditer(r"[!！]{3,}", chapter_text):
            issues.append(
                self._issue(
                    issue_type="style_suggestion",
                    severity="info",
                    claim={
                        "id": str(uuid.uuid4()),
                        "claim_text": match.group(0),
                        "text_position": [match.start(), match.end()],
                    },
                    conflicting_fact="",
                    source="style",
                    explanation="Repeated exclamation can make tone noisy.",
                    suggestion="Reduce punctuation for smoother narrative rhythm.",
                )
            )

        long_sentence_pattern = re.compile(r"[^\n。！？!?]{170,}")
        for match in long_sentence_pattern.finditer(chapter_text):
            issues.append(
                self._issue(
                    issue_type="style_suggestion",
                    severity="info",
                    claim={
                        "id": str(uuid.uuid4()),
                        "claim_text": match.group(0)[:80] + "...",
                        "text_position": [match.start(), match.end()],
                    },
                    conflicting_fact="",
                    source="style",
                    explanation="Long sentence may reduce readability.",
                    suggestion="Break into shorter units around actions or viewpoint changes.",
                )
            )

        return issues

    def _issue(
        self,
        issue_type: str,
        severity: str,
        claim: Dict[str, Any],
        conflicting_fact: str,
        source: str,
        explanation: str,
        suggestion: str,
    ) -> Dict[str, Any]:
        return {
            "id": str(uuid.uuid4()),
            "type": issue_type,
            "severity": severity,
            "claim_text": claim.get("claim_text", ""),
            "text_position": claim.get("text_position", []),
            "conflicting_fact": conflicting_fact,
            "source": source,
            "explanation": explanation,
            "suggestion": suggestion,
        }

    def _build_summary(self, issues: List[Dict[str, Any]], claims: List[Dict[str, Any]]) -> str:
        errors = sum(1 for i in issues if i["severity"] == "error")
        warnings = sum(1 for i in issues if i["severity"] == "warning")
        infos = sum(1 for i in issues if i["severity"] == "info")
        if not issues:
            return f"No major consistency issues found. Extracted {len(claims)} claim(s)."
        return (
            f"Review finished: {errors} error(s), {warnings} warning(s), {infos} suggestion(s). "
            f"Extracted {len(claims)} claim(s)."
        )

    def persist_review(
        self,
        chapter_id: str,
        issues: List[Dict[str, Any]],
        summary: str,
        extracted_claims: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        review_id = str(uuid.uuid4())
        now = datetime.utcnow().isoformat()
        payload = {
            "issues": issues,
            "extracted_claims": extracted_claims,
            "writeback_confirmed_at": None,
        }
        with get_db() as conn:
            conn.execute(
                """INSERT INTO editor_reviews (id, chapter_id, issues, summary, extracted_claims, writeback_confirmed_at, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    review_id,
                    chapter_id,
                    json.dumps(issues, ensure_ascii=False),
                    summary,
                    json.dumps(extracted_claims, ensure_ascii=False),
                    "",
                    now,
                ),
            )
        return {
            "id": review_id,
            "chapter_id": chapter_id,
            "issues": issues,
            "summary": summary,
            "extracted_claims": extracted_claims,
            "created_at": now,
            "writeback_confirmed_at": None,
        }

    def list_reviews(self, chapter_id: str) -> List[Dict[str, Any]]:
        with get_db() as conn:
            rows = conn.execute(
                """SELECT id, chapter_id, issues, summary, extracted_claims, writeback_confirmed_at, created_at
                   FROM editor_reviews WHERE chapter_id = ? ORDER BY created_at DESC""",
                (chapter_id,),
            ).fetchall()
        return [self._decode_review_row(row) for row in rows]

    def latest_review(self, chapter_id: str) -> Optional[Dict[str, Any]]:
        with get_db() as conn:
            row = conn.execute(
                """SELECT id, chapter_id, issues, summary, extracted_claims, writeback_confirmed_at, created_at
                   FROM editor_reviews WHERE chapter_id = ? ORDER BY created_at DESC LIMIT 1""",
                (chapter_id,),
            ).fetchone()
        if not row:
            return None
        return self._decode_review_row(row)

    def confirm_writeback(self, project_id: str, chapter_id: str, review_id: str) -> Dict[str, Any]:
        with get_db() as conn:
            row = conn.execute(
                """SELECT id, chapter_id, issues, summary, extracted_claims, writeback_confirmed_at, created_at
                   FROM editor_reviews WHERE id = ? AND chapter_id = ?""",
                (review_id, chapter_id),
            ).fetchone()
        if not row:
            return {
                "review_id": review_id,
                "accepted": False,
                "message": "Review not found.",
                "writeback_confirmed_at": None,
                "metadata": {},
            }

        review = self._decode_review_row(row)
        if review["writeback_confirmed_at"]:
            return {
                "review_id": review_id,
                "accepted": True,
                "message": "Review already confirmed.",
                "writeback_confirmed_at": review["writeback_confirmed_at"],
                "metadata": {"already_confirmed": True},
            }

        memory = self._get_memory_service()
        metadata: Dict[str, Any] = {}
        accepted = True
        message = "Writeback confirmed."
        if memory and hasattr(memory, "confirm_review_writeback"):
            try:
                result = memory.confirm_review_writeback(project_id, chapter_id, review)
                if isinstance(result, dict):
                    metadata = result
            except Exception as exc:
                accepted = False
                message = f"Writeback failed: {exc}"
        else:
            accepted = False
            message = "Writeback backend is not available yet."

        confirmed_at = datetime.utcnow().isoformat() if accepted else None
        payload = {
            "issues": review["issues"],
            "extracted_claims": review["extracted_claims"],
            "writeback_confirmed_at": confirmed_at,
        }
        with get_db() as conn:
            conn.execute(
                "UPDATE editor_reviews SET extracted_claims = ?, writeback_confirmed_at = ? WHERE id = ?",
                (json.dumps(review["extracted_claims"], ensure_ascii=False), confirmed_at or "", review_id),
            )

        return {
            "review_id": review_id,
            "accepted": accepted,
            "message": message,
            "writeback_confirmed_at": confirmed_at,
            "metadata": metadata,
        }

    def _decode_review_row(self, row: Any) -> Dict[str, Any]:
        raw = row["issues"] or "[]"
        decoded_issues: List[Dict[str, Any]] = []
        extracted_claims: List[Dict[str, Any]] = []
        writeback_confirmed_at: Optional[str] = None
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict):
                decoded_issues = parsed.get("issues", [])
                extracted_claims = parsed.get("extracted_claims", [])
                writeback_confirmed_at = parsed.get("writeback_confirmed_at")
            elif isinstance(parsed, list):
                decoded_issues = parsed
        except (json.JSONDecodeError, TypeError):
            decoded_issues = []

        raw_claims = row["extracted_claims"] if "extracted_claims" in row.keys() else ""
        if raw_claims:
            try:
                parsed_claims = json.loads(raw_claims)
                if isinstance(parsed_claims, list):
                    extracted_claims = parsed_claims
            except (json.JSONDecodeError, TypeError):
                pass

        if "writeback_confirmed_at" in row.keys():
            writeback_confirmed_at = row["writeback_confirmed_at"] or writeback_confirmed_at

        return {
            "id": row["id"],
            "chapter_id": row["chapter_id"],
            "issues": decoded_issues,
            "summary": row["summary"] or "",
            "extracted_claims": extracted_claims,
            "created_at": row["created_at"],
            "writeback_confirmed_at": writeback_confirmed_at,
        }
