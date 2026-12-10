from .states import ClaimState


class PipelineError(Exception):
    state = ClaimState.EXTRACTION_FAILED


class InvalidInputError(PipelineError):
    state = ClaimState.INVALID_INPUT


class LowQualityError(PipelineError):
    state = ClaimState.LOW_QUALITY


class ExtractionError(PipelineError):
    state = ClaimState.EXTRACTION_FAILED
