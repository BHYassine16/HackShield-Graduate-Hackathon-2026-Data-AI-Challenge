from enum import Enum


class ClaimState(str, Enum):
    """Etats d'erreur minimaux definis dans ARCHITECTURE.md."""
    INVALID_INPUT = "invalid_input"
    LOW_QUALITY = "low_quality"
    EXTRACTION_FAILED = "extraction_failed"
    CITATION_INVALID = "citation_invalid"
    NEEDS_HUMAN_REVIEW = "needs_human_review"
