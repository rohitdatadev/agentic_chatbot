import os
import uuid
import ipaddress
import logging
from typing import Tuple, Dict, List, Optional
import tldextract

# Ensure tldextract does not make external HTTP calls in offline or sandboxed environments
try:
    tldextract.tldextract._GLOBAL_EXTRACT = tldextract.TLDExtract(suffix_list_urls=())
except Exception:
    pass

import re
from presidio_analyzer import AnalyzerEngine, RecognizerResult, EntityRecognizer
from presidio_analyzer.nlp_engine import NlpEngineProvider
from presidio_anonymizer import AnonymizerEngine

from app.config import settings
from app.database import get_pool

logger = logging.getLogger("pii_service")

class ApiKeyRecognizer(EntityRecognizer):
    """
    Standard, non-overfit recognizer for API keys, secret tokens, and bearer credentials.
    Uses structural provider prefixes (e.g. AWS, Google, Slack, Stripe/OpenAI styles),
    JWT formats, Authorization headers, and context-boosted high-entropy alphanumeric strings.
    """
    def __init__(self):
        super().__init__(supported_entities=["API_KEY"], name="ApiKeyRecognizer")
        self.context_re = re.compile(
            r"(?i)\b[a-z0-9_]*(?:api[_\-\s]?key|access[_\-\s]?token|auth[_\-\s]?token|secret[_\-\s]?key|bearer|credential|apikey|api|token|secret)\b"
        )
        self.direct_patterns = [
            # Standard service prefixes (e.g., sk_live_..., svc_test_..., api_dev_..., etc.)
            re.compile(r"\b(?:sk|pk|ak|api|svc|srv|read|write|admin|test|live|dev|prod)_[a-zA-Z0-9_\-]{8,}\b"),
            # Cloud and SaaS provider formats
            re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                     # AWS Access Key ID
            re.compile(r"\bAIza[0-9A-Za-z_\-]{35,}\b"),              # Google API Key
            re.compile(r"\bxox[baprs]-[0-9A-Za-z_\-]{10,}\b"),       # Slack Token
            re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{36,}\b"),          # GitHub Token
            # JSON Web Token (JWT)
            re.compile(r"\beyJ[a-zA-Z0-9_\-]{10,}\.[a-zA-Z0-9_\-]{10,}\.[a-zA-Z0-9_\-]{10,}\b"),
        ]
        self.context_patterns = [
            # Authorization: Bearer <token>
            re.compile(r"(?i)\bbearer\s+([a-zA-Z0-9_\-\.]{14,})\b"),
            # Contextual assignment (e.g. api_key: <token>, access_token = '<token>')
            re.compile(r"(?i)\b[a-z0-9_\-]*(?:api[_\-\s]?key|access[_\-\s]?token|auth[_\-\s]?token|secret[_\-\s]?key|key|token)[\"\'\`]?[\s:=]+[\"\'\`]?([a-zA-Z0-9_\-\.]{8,64})[\"\'\`]?"),
        ]
        # Alphanumeric candidate string (must have digit and letter, length 14-64)
        self.token_candidate_re = re.compile(r"\b(?=[a-zA-Z0-9_\-]*[0-9])(?=[a-zA-Z0-9_\-]*[a-zA-Z])[a-zA-Z0-9_\-]{14,64}\b")

    def analyze(self, text: str, entities: List[str], nlp_artifacts=None) -> List[RecognizerResult]:
        if "API_KEY" not in entities and "ALL" not in entities:
            return []

        results: List[RecognizerResult] = []
        seen_spans = set()

        def add_result(start: int, end: int, score: float):
            span = (start, end)
            if span not in seen_spans:
                seen_spans.add(span)
                results.append(RecognizerResult(entity_type="API_KEY", start=start, end=end, score=score))

        # 1. Unambiguous provider & architectural signatures
        for pattern in self.direct_patterns:
            for match in pattern.finditer(text):
                add_result(match.start(), match.end(), 0.95)

        # 2. Contextual assignments (extract exact token group)
        for pattern in self.context_patterns:
            for match in pattern.finditer(text):
                add_result(match.start(1), match.end(1), 0.90)

        # 3. Alphanumeric strings within proximity to credential context cues
        for match in self.token_candidate_re.finditer(text):
            start, end = match.start(), match.end()
            window_start = max(0, start - 60)
            window_end = min(len(text), end + 60)
            if self.context_re.search(text[window_start:window_end]):
                add_result(start, end, 0.85)

        return results

# Initialize Presidio with local spacy en_core_web_sm model
_nlp_config = {
    "nlp_engine_name": "spacy",
    "models": [{"lang_code": "en", "model_name": "en_core_web_sm"}]
}

try:
    _provider = NlpEngineProvider(nlp_configuration=_nlp_config)
    _nlp_engine = _provider.create_engine()
    _analyzer = AnalyzerEngine(nlp_engine=_nlp_engine)
except Exception as e:
    logger.warning(f"Failed to initialize custom NLP engine for Presidio, falling back: {e}")
    _analyzer = AnalyzerEngine()

# Register custom API Key recognizer
_api_key_recognizer = ApiKeyRecognizer()
_analyzer.registry.add_recognizer(_api_key_recognizer)

_anonymizer = AnonymizerEngine()

# Fastino GLiNER2 natural-language query labels -> canonical vault placeholder types
GLINER2_LABEL_MAP: Dict[str, str] = {
    "person name": "PERSON",
    "first name": "PERSON",
    "email address": "EMAIL_ADDRESS",
    "telephone number": "PHONE_NUMBER",
    "phone number": "PHONE_NUMBER",
    "credit card number": "CREDIT_CARD",
    "ip address": "IP_ADDRESS",
    "api key": "API_KEY",
    "url": "URL",
    "tax number": "TAX_ID",
    "driver license number": "DRIVER_LICENSE",
    "id card number": "ID_CARD",
    "account number": "ACCOUNT_NUMBER",
    "bank routing number": "BANK_ROUTING_NUMBER",
    "medical record number": "MEDICAL_RECORD_NUMBER",
    "customer id": "CUSTOMER_ID",
    "swift bic code": "SWIFT_BIC",
    "cvv": "CVV",
    "pin": "PIN",
    "license plate": "LICENSE_PLATE",
    "fax number": "FAX_NUMBER",
    "iban code": "IBAN_CODE",
    "social security number": "US_SSN",
    "health plan beneficiary number": "HEALTH_PLAN_BENEFICIARY_NUMBER",
    "biometric identifier": "BIOMETRIC_IDENTIFIER",
    "certificate license number": "CERTIFICATE_LICENSE_NUMBER",
}
GLINER2_SEARCH_LABELS: List[str] = list(GLINER2_LABEL_MAP.keys())

# Lightweight syntactic patterns for GLiNER2 blind spots & false-positive validation
_URL_REGEX = re.compile(r"https?://[^\s<>\"'\)\]]+")
_IPV6_CANDIDATE_REGEX = re.compile(r"(?<![0-9a-fA-F:])[0-9a-fA-F:]{3,39}(?![0-9a-fA-F:])")
_SWIFT_VALID_REGEX = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}(?:[A-Z0-9]{3})?$")

def _is_valid_ip(value: str) -> bool:
    """Validates IPv4 or IPv6 addresses (rejects version numbers like 1.0.0)."""
    try:
        ipaddress.ip_address(value)
        return True
    except ValueError:
        return False

def _is_valid_ipv6(value: str) -> bool:
    """Validates RFC-compliant IPv6 addresses."""
    if value.count(":") < 2:
        return False
    try:
        ipaddress.IPv6Address(value)
        return True
    except ValueError:
        return False

def _load_gliner2_model():
    """Loads Fastino GLiNER2 model, preferring local Hugging Face cache if available."""
    try:
        from gliner2 import GLiNER2
        # Avoid Hugging Face Hub API network checks when model is already cached locally
        hf_cache_dir = os.path.expanduser("~/.cache/huggingface/hub")
        model_slug = f"models--{settings.PII_GLINER_MODEL.replace('/', '--')}"
        if os.path.isdir(os.path.join(hf_cache_dir, model_slug)):
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
        return GLiNER2.from_pretrained(settings.PII_GLINER_MODEL)
    except Exception as exc:
        logger.warning(f"Failed to load Fastino GLiNER2 ('{settings.PII_GLINER_MODEL}'), falling back to Presidio: {exc}")
        return None

_gliner2_model = _load_gliner2_model()

# Standard PII entities to detect and mask (strictly personal identifiers, avoiding non-PII like LOCATION/ORGANIZATION)
SUPPORTED_ENTITIES = [
    "EMAIL_ADDRESS",
    "PHONE_NUMBER",
    "PERSON",
    "IP_ADDRESS",
    "CREDIT_CARD",
    "CRYPTO",
    "IBAN_CODE",
    "US_SSN",
    "URL",
    "API_KEY"
]

async def get_vault_mappings(conv_id: str) -> Dict[str, str]:
    """
    Retrieves all stored placeholder -> original_value mappings for a conversation.
    Example return: {"<PERSON_1>": "Rohit", "<EMAIL_ADDRESS_1>": "rohit@example.com"}
    """
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            SELECT placeholder, original_value
            FROM pii_vault
            WHERE conversation_id = %s;
            """,
            (conv_id,)
        )
        rows = await cursor.fetchall()
        return {r["placeholder"]: r["original_value"] for r in rows}

async def get_vault_reverse_mappings(conv_id: str) -> Dict[str, str]:
    """
    Retrieves lowercase original_value -> placeholder mappings for consistent re-masking.
    Example return: {"rohit": "<PERSON_1>", "rohit@example.com": "<EMAIL_ADDRESS_1>"}
    """
    pool = get_pool()
    async with pool.connection() as conn:
        cursor = await conn.execute(
            """
            SELECT placeholder, original_value
            FROM pii_vault
            WHERE conversation_id = %s;
            """,
            (conv_id,)
        )
        rows = await cursor.fetchall()
        return {r["original_value"].strip().lower(): r["placeholder"] for r in rows}

def _filter_and_deduplicate_results(
    results: List[RecognizerResult],
    threshold: Optional[float] = None
) -> List[RecognizerResult]:
    """
    Filters results by confidence score threshold and resolves overlapping spans
    by selecting the candidate with the highest confidence score.
    """
    min_score = settings.PII_SCORE_THRESHOLD if threshold is None else threshold
    filtered = [r for r in results if r.score >= min_score]
    # Sort primarily by start position, then by score descending
    sorted_results = sorted(filtered, key=lambda x: (x.start, -x.score))

    clean_results: List[RecognizerResult] = []
    last_end = -1

    for res in sorted_results:
        if res.start >= last_end:
            clean_results.append(res)
            last_end = res.end
        else:
            # Overlap detected: if current has higher score, replace previous
            if clean_results and res.score > clean_results[-1].score:
                clean_results[-1] = res
                last_end = res.end

    return clean_results

def detect_pii(text: str, threshold: Optional[float] = None) -> List[RecognizerResult]:
    """
    Detects PII using Fastino GLiNER2 (threshold 0.40 by default) augmented with
    lightweight syntactic regexes for URLs, IPv6, and structured API keys, plus
    post-validation for SWIFT_BIC and IP_ADDRESS. Falls back to Presidio if unavailable.
    """
    if not text or not text.strip():
        return []

    min_score = settings.PII_SCORE_THRESHOLD if threshold is None else threshold

    if _gliner2_model is None:
        raw_results = _analyzer.analyze(text=text, entities=SUPPORTED_ENTITIES, language="en")
        return _filter_and_deduplicate_results(raw_results, threshold=min_score)

    candidates: List[RecognizerResult] = []

    # 1. Primary Neural Engine: Fastino GLiNER2
    raw_ext = _gliner2_model.extract_entities(
        text,
        GLINER2_SEARCH_LABELS,
        threshold=min_score,
        include_spans=True,
        include_confidence=True,
    )
    for raw_lbl, entities in raw_ext.get("entities", {}).items():
        canonical_type = GLINER2_LABEL_MAP.get(raw_lbl, raw_lbl.upper().replace(" ", "_"))
        for ent in entities:
            start, end = ent["start"], ent["end"]
            span_text = text[start:end].strip()
            score = float(ent.get("confidence", 1.0))

            # Post-filter false positives identified during benchmark audit
            if canonical_type == "SWIFT_BIC" and not _SWIFT_VALID_REGEX.match(span_text):
                continue
            if canonical_type == "IP_ADDRESS" and not _is_valid_ip(span_text):
                continue

            candidates.append(
                RecognizerResult(entity_type=canonical_type, start=start, end=end, score=score)
            )

    # 2. Lightweight syntactic safeguards for GLiNER2 blind spots (URLs, IPv6, structured API keys)
    for match in _URL_REGEX.finditer(text):
        url_text = match.group(0).rstrip(".,;:!?")
        end_pos = match.start() + len(url_text)
        candidates.append(RecognizerResult(entity_type="URL", start=match.start(), end=end_pos, score=0.95))

    for match in _IPV6_CANDIDATE_REGEX.finditer(text):
        if _is_valid_ipv6(match.group(0)):
            candidates.append(RecognizerResult(entity_type="IP_ADDRESS", start=match.start(), end=match.end(), score=0.95))

    candidates.extend(_api_key_recognizer.analyze(text=text, entities=["API_KEY"]))

    return _filter_and_deduplicate_results(candidates, threshold=min_score)

async def anonymize_text(conv_id: str, text: str) -> Tuple[str, Dict[str, str]]:
    """
    Detects PII in the input text using Fastino GLiNER2 (with syntactic regex safeguards),
    replaces entities with deterministic placeholders (e.g. <PERSON_1>, <EMAIL_ADDRESS_1>),
    saves the mapping to pii_vault, and returns (anonymized_text, full_vault_map).
    """
    if not settings.ENABLE_PII_MASKING or not text or not text.strip():
        return text, {}

    # 1. Analyze text for PII entities
    try:
        results = detect_pii(text)
    except Exception as exc:
        logger.error(f"PII detection error: {exc}")
        return text, {}

    if not results:
        # No PII detected in this turn, return existing mappings
        current_mappings = await get_vault_mappings(conv_id)
        return text, current_mappings

    # 2. Fetch existing mappings for this conversation
    existing_forward = await get_vault_mappings(conv_id)
    existing_reverse = await get_vault_reverse_mappings(conv_id)

    # Track entity counts to assign deterministic incrementing numbers (e.g. <PERSON_1>, <PERSON_2>)
    entity_counts: Dict[str, int] = {}
    for placeholder in existing_forward.keys():
        # placeholder format is typically '<ENTITY_TYPE_INDEX>'
        stripped = placeholder.strip("<>").rsplit("_", 1)
        if len(stripped) == 2 and stripped[1].isdigit():
            etype = stripped[0]
            idx = int(stripped[1])
            entity_counts[etype] = max(entity_counts.get(etype, 0), idx)

    # 3. Process entities and prepare replacements
    # We sort in descending order of start position so replacements do not shift string offsets
    results_descending = sorted(results, key=lambda x: x.start, reverse=True)
    
    anonymized_chars = list(text)
    new_vault_entries: List[Tuple[str, str, str, str, str]] = [] # (id, conv_id, placeholder, original_value, entity_type)

    for res in results_descending:
        original_span = text[res.start:res.end]
        original_clean = original_span.strip()
        original_lower = original_clean.lower()
        entity_type = res.entity_type

        # Check if we already have a placeholder for this exact entity in this thread
        if original_lower in existing_reverse:
            placeholder = existing_reverse[original_lower]
        else:
            # Generate next indexed placeholder
            next_idx = entity_counts.get(entity_type, 0) + 1
            entity_counts[entity_type] = next_idx
            placeholder = f"<{entity_type}_{next_idx}>"
            
            # Record mapping in memory
            existing_reverse[original_lower] = placeholder
            existing_forward[placeholder] = original_clean
            new_vault_entries.append((
                str(uuid.uuid4()),
                conv_id,
                placeholder,
                original_clean,
                entity_type
            ))

        # Perform replacement in character slice
        anonymized_chars[res.start:res.end] = list(placeholder)

    anonymized_text = "".join(anonymized_chars)

    # 4. Batch persist newly created mappings to pii_vault in PostgreSQL
    if new_vault_entries:
        pool = get_pool()
        async with pool.connection() as conn:
            for entry in new_vault_entries:
                await conn.execute(
                    """
                    INSERT INTO pii_vault (id, conversation_id, placeholder, original_value, entity_type)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (conversation_id, placeholder) DO NOTHING;
                    """,
                    entry
                )

    return anonymized_text, existing_forward

def deanonymize_text(text: str, vault_map: Dict[str, str]) -> str:
    """
    Synchronous / batch string replacement of placeholders back to original values.
    """
    if not text or not vault_map:
        return text

    result = text
    for placeholder, original in vault_map.items():
        if placeholder in result:
            result = result.replace(placeholder, original)
    return result

