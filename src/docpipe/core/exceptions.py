class PipelineError(Exception):
    """Base exception for document pipeline failures."""


class UnsupportedFormatError(PipelineError):
    """Raised when no reader supports the file format."""


class ConfigurationError(PipelineError):
    """Raised when pipeline configuration is invalid."""
