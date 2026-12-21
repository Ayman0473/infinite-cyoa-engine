"""Deterministic offline NLP extractor for local development without paid APIs."""

import re
from collections import defaultdict
from typing import Dict, List, Set, Tuple

from app.ai.schemas import ExtractedEntity, ExtractedRelationship, ExtractionResult
from app.models.knowledge import EntityType, ExtractionMethod

_STOP_PHRASES = {
    "the",
    "this",
    "that",
    "these",
    "those",
    "however",
    "therefore",
    "moreover",
    "furthermore",
    "additionally",
    "finally",
    "example",
    "for example",
    "in addition",
    "note",
    "notes",
    "introduction",
    "conclusion",
    "summary",
    "chapter",
    "section",
    "figure",
    "table",
    "document",
    "research",
    "paper",
    "it",
    "they",
    "we",
    "you",
    "he",
    "she",
    "which",
    "what",
    "when",
    "where",
    "while",
    "although",
    "because",
    "since",
}

_TECH_HINTS = {
    "python",
    "pytorch",
    "tensorflow",
    "fastapi",
    "postgresql",
    "pgvector",
    "react",
    "typescript",
    "docker",
    "kubernetes",
    "transformer",
    "transformers",
    "bert",
    "gpt",
    "cnn",
    "rnn",
    "lstm",
    "networkx",
    "sql",
    "sqlite",
    "api",
    "rest",
}

_CONCEPT_HINTS = {
    "neural networks",
    "neural network",
    "deep learning",
    "machine learning",
    "artificial intelligence",
    "computer vision",
    "image recognition",
    "natural language processing",
    "reinforcement learning",
    "knowledge graph",
    "knowledge graphs",
    "gradient descent",
    "backpropagation",
    "self-attention",
    "attention mechanism",
    "semantic search",
    "vector embeddings",
    "representation learning",
    "supervised learning",
    "unsupervised learning",
    "data science",
    "cybersecurity",
    "graph theory",
    "betweenness centrality",
    "degree centrality",
}

_RELATION_PATTERNS: List[Tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:is\s+a\s+(?:subset|branch|type|kind|form|class)\s+of|is\s+an?\s+)\s*(?P<tgt>[A-Za-z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "IS_A",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:is\s+part\s+of|belongs\s+to|comprises)\s+(?P<tgt>[A-Za-z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "PART_OF",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:uses|utilizes|leverages|applies|employs)\s+(?P<tgt>[A-Za-z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "USES",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:was\s+developed\s+by|developed\s+by|created\s+by|built\s+by)\s+(?P<tgt>[A-Z][A-Za-z0-9\-/. ]{1,50}?)(?:[.,;]|$)"
        ),
        "DEVELOPED_BY",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:depends\s+on|relies\s+on|requires)\s+(?P<tgt>[A-Za-z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "DEPENDS_ON",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:causes|leads\s+to|triggers|enables|powers)\s+(?P<tgt>[A-Za-z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "CAUSES",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:is\s+derived\s+from|derives\s+from|evolved\s+from)\s+(?P<tgt>[A-Za-z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "DERIVED_FROM",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:contrasts\s+with|differs\s+from|unlike)\s+(?P<tgt>[A-Za-z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "CONTRASTS_WITH",
    ),
    (
        re.compile(
            r"\b(?P<src>[A-Z][A-Za-z0-9\-/ ]{1,50}?)\s+(?:is\s+located\s+in|located\s+in|based\s+in)\s+(?P<tgt>[A-Z][A-Za-z0-9\-/ ]{1,50}?)(?:[.,;]|$)"
        ),
        "LOCATED_IN",
    ),
]


def _clean_candidate(name: str) -> str:
    cleaned = re.sub(r"\s+", " ", name.strip(" \t\r\n.,;:!?\"'()[]"))
    cleaned = re.sub(r"^(?:the|a|an)\s+", "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip()


def _is_valid_entity_name(name: str) -> bool:
    if len(name) < 2 or len(name) > 80:
        return False
    lowered = name.lower()
    if lowered in _STOP_PHRASES:
        return False
    if lowered.isdigit():
        return False
    if len(name.split()) > 5:
        return False
    return True


def _infer_entity_type(name: str, context: str) -> str:
    lowered = name.lower()
    ctx_lower = context.lower()
    if lowered in _TECH_HINTS or re.search(r"\b(framework|library|database|language|tool|sdk|api)\b", ctx_lower):
        if any(tok in ctx_lower for tok in (f"{lowered} framework", f"{lowered} library", f"{lowered} database", f"{lowered} language")):
            return EntityType.TECHNOLOGY.value
        if lowered in _TECH_HINTS:
            return EntityType.TECHNOLOGY.value
    if any(org_kw in lowered for org_kw in ("university", "institute", "labs", "laboratory", "inc", "corp", "google", "openai", "deepmind", "mit", "stanford")):
        return EntityType.ORGANIZATION.value
    if re.search(rf"\b(?:developed by|created by|founded by|authored by)\s+{re.escape(name)}\b", context, re.IGNORECASE):
        if " " in name and name.istitle():
            return EntityType.PERSON.value
    if re.search(rf"\b(?:located in|based in|in)\s+{re.escape(name)}\b", context) and name.istitle():
        return EntityType.LOCATION.value
    if lowered in _CONCEPT_HINTS:
        return EntityType.CONCEPT.value
    if re.search(r"\b(algorithm|theorem|metric|centrality|attention|entropy)\b", lowered):
        return EntityType.SCIENTIFIC_TERM.value
    return EntityType.CONCEPT.value


def extract_locally(text: str, document_title: str = "") -> ExtractionResult:
    """Extract entities and explicit/inferred relationships using deterministic NLP rules."""
    entities_by_key: Dict[str, ExtractedEntity] = {}
    aliases_map: Dict[str, Set[str]] = defaultdict(set)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", text) if s.strip()]

    def _register_entity(raw_name: str, context: str = "", alias: str | None = None) -> str | None:
        cleaned = _clean_candidate(raw_name)
        if not _is_valid_entity_name(cleaned):
            return None
        key = cleaned.lower()
        if key not in entities_by_key:
            entities_by_key[key] = ExtractedEntity(
                name=cleaned,
                entity_type=_infer_entity_type(cleaned, context),
                description=context[:240] if context else f"Concept referenced in {document_title or 'document'}.",
                aliases=[],
            )
        if alias:
            alias_clean = _clean_candidate(alias)
            if alias_clean and alias_clean.lower() != key:
                aliases_map[key].add(alias_clean)
        return entities_by_key[key].name

    # 1. Parenthetical acronym definitions: e.g., "Artificial Intelligence (AI)"
    for match in re.finditer(r"\b([A-Z][A-Za-z\-]+(?:\s+[A-Z][A-Za-z\-]+){1,4})\s*\(([A-Z][A-Za-z.]{1,10})\)", text):
        full_term, acronym = match.group(1), match.group(2)
        _register_entity(full_term, context=match.group(0), alias=acronym)

    # 2. Known domain concepts / technologies anywhere in text
    lower_text = text.lower()
    for phrase in sorted(_CONCEPT_HINTS | _TECH_HINTS, key=len, reverse=True):
        pattern = re.compile(rf"\b{re.escape(phrase)}\b", re.IGNORECASE)
        match = pattern.search(text)
        if match:
            canonical = phrase.title() if phrase not in _TECH_HINTS else (
                phrase.upper() if len(phrase) <= 4 else phrase.title()
            )
            # Prefer exact capitalization if present in source
            canonical = match.group(0) if match.group(0)[0].isupper() else canonical
            _register_entity(canonical, context=match.group(0))

    # 3. Capitalized multi-word phrases & proper nouns inside sentences
    for sentence in sentences:
        for cap_match in re.finditer(r"\b([A-Z][A-Za-z0-9\-]+(?:\s+[A-Z][A-Za-z0-9\-]+){0,3})\b", sentence):
            candidate = _clean_candidate(cap_match.group(1))
            if _is_valid_entity_name(candidate):
                # Skip plain sentence-initial single common words unless known tech/acronym
                if cap_match.start() == 0 and " " not in candidate and not candidate.isupper():
                    if candidate.lower() not in _TECH_HINTS:
                        continue
                _register_entity(candidate, context=sentence)

    # 4. Explicit syntactic relationships per sentence
    relationships: List[ExtractedRelationship] = []
    seen_edges: Set[Tuple[str, str, str]] = set()

    for sentence in sentences:
        for pattern, rel_type in _RELATION_PATTERNS:
            for match in pattern.finditer(sentence):
                src_raw = _clean_candidate(match.group("src"))
                tgt_raw = _clean_candidate(match.group("tgt"))
                # Trim trailing clause/prepositional phrases from target if needed
                tgt_raw = re.split(
                    r"\s+\b(?:that|which|where|when|because|for|to|with|while|and\s+is)\b",
                    tgt_raw,
                    maxsplit=1,
                    flags=re.IGNORECASE,
                )[0].strip()
                src_name = _register_entity(src_raw, context=sentence)
                tgt_name = _register_entity(tgt_raw, context=sentence)
                if src_name and tgt_name and src_name.lower() != tgt_name.lower():
                    edge_key = (src_name.lower(), tgt_name.lower(), rel_type)
                    if edge_key not in seen_edges:
                        seen_edges.add(edge_key)
                        relationships.append(
                            ExtractedRelationship(
                                source_name=src_name,
                                target_name=tgt_name,
                                relationship_type=rel_type,
                                confidence=0.88,
                                supporting_text=sentence[:500],
                                extraction_method=ExtractionMethod.EXPLICIT.value,
                            )
                        )

    # 5. Sentence co-occurrence (explicit RELATED_TO when multiple entities appear together)
    entity_names = [e.name for e in entities_by_key.values()]
    entity_positions: Dict[str, List[int]] = defaultdict(list)

    for s_idx, sentence in enumerate(sentences):
        s_lower = sentence.lower()
        present: List[str] = []
        for name in entity_names:
            if re.search(rf"\b{re.escape(name.lower())}\b", s_lower):
                present.append(name)
                entity_positions[name].append(s_idx)

        if 2 <= len(present) <= 5:
            for i in range(len(present)):
                for j in range(i + 1, len(present)):
                    a, b = present[i], present[j]
                    # Do not add generic RELATED_TO if a specific explicit relation already links pair
                    already_linked = any(
                        (r.source_name.lower() == a.lower() and r.target_name.lower() == b.lower())
                        or (r.source_name.lower() == b.lower() and r.target_name.lower() == a.lower())
                        for r in relationships
                    )
                    if not already_linked:
                        edge_key = (a.lower(), b.lower(), "RELATED_TO")
                        if edge_key not in seen_edges:
                            seen_edges.add(edge_key)
                            relationships.append(
                                ExtractedRelationship(
                                    source_name=a,
                                    target_name=b,
                                    relationship_type="RELATED_TO",
                                    confidence=0.72,
                                    supporting_text=sentence[:500],
                                    extraction_method=ExtractionMethod.EXPLICIT.value,
                                )
                            )

    # 6. AI-inferred contextual proximity links across adjacent sentences (clearly marked inferred)
    for i, name_a in enumerate(entity_names):
        pos_a = entity_positions.get(name_a, [])
        if not pos_a:
            continue
        for name_b in entity_names[i + 1 :]:
            pos_b = entity_positions.get(name_b, [])
            if not pos_b:
                continue
            already_linked = any(
                (r.source_name.lower() == name_a.lower() and r.target_name.lower() == name_b.lower())
                or (r.source_name.lower() == name_b.lower() and r.target_name.lower() == name_a.lower())
                for r in relationships
            )
            if already_linked:
                continue
            min_dist = min(abs(pa - pb) for pa in pos_a for pb in pos_b)
            if min_dist == 1:
                edge_key = (name_a.lower(), name_b.lower(), "RELATED_TO")
                if edge_key not in seen_edges:
                    seen_edges.add(edge_key)
                    relationships.append(
                        ExtractedRelationship(
                            source_name=name_a,
                            target_name=name_b,
                            relationship_type="RELATED_TO",
                            confidence=0.58,
                            supporting_text=(
                                f"Inferred from adjacent contextual proximity between '{name_a}' and '{name_b}'."
                            ),
                            extraction_method=ExtractionMethod.INFERRED.value,
                        )
                    )

    # Attach collected aliases
    final_entities: List[ExtractedEntity] = []
    for key, entity in entities_by_key.items():
        if key in aliases_map:
            entity = entity.model_copy(update={"aliases": sorted(aliases_map[key])})
        final_entities.append(entity)

    # Cap to prevent noisy explosions on huge texts
    return ExtractionResult(
        entities=final_entities[:40],
        relationships=relationships[:80],
        provider="local_heuristic",
    )
