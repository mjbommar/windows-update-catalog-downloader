"""
Custom exceptions for enterprise driver harvesting.

Provides specific exception types for better error handling and debugging.
"""

from typing import Optional, Dict, Any


class EnterpriseHarvesterError(Exception):
    """Base exception for all enterprise harvester errors."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}
    
    def __str__(self) -> str:
        if self.details:
            return f"{self.message} (Details: {self.details})"
        return self.message


class ConfigurationError(EnterpriseHarvesterError):
    """Raised when configuration is invalid or missing."""
    
    def __init__(self, message: str, config_section: Optional[str] = None, invalid_value: Optional[Any] = None):
        details = {}
        if config_section:
            details["config_section"] = config_section
        if invalid_value is not None:
            details["invalid_value"] = invalid_value
        
        super().__init__(message, details)
        self.config_section = config_section
        self.invalid_value = invalid_value


class SearchError(EnterpriseHarvesterError):
    """Raised when search operations fail."""
    
    def __init__(self, message: str, query: Optional[str] = None, status_code: Optional[int] = None):
        details = {}
        if query:
            details["query"] = query
        if status_code:
            details["status_code"] = status_code
        
        super().__init__(message, details)
        self.query = query
        self.status_code = status_code


class SearchTimeoutError(SearchError):
    """Raised when search operations timeout."""
    
    def __init__(self, message: str, query: Optional[str] = None, timeout_seconds: Optional[int] = None):
        details = {}
        if query:
            details["query"] = query
        if timeout_seconds:
            details["timeout_seconds"] = timeout_seconds
        
        super().__init__(message, query)
        self.timeout_seconds = timeout_seconds


class SearchRateLimitError(SearchError):
    """Raised when search rate limits are exceeded."""
    
    def __init__(self, message: str, retry_after: Optional[int] = None):
        details = {}
        if retry_after:
            details["retry_after"] = retry_after
        
        super().__init__(message, None, 429)
        self.retry_after = retry_after


class DownloadError(EnterpriseHarvesterError):
    """Raised when download operations fail."""
    
    def __init__(self, message: str, url: Optional[str] = None, status_code: Optional[int] = None, 
                 file_path: Optional[str] = None):
        details = {}
        if url:
            details["url"] = url
        if status_code:
            details["status_code"] = status_code
        if file_path:
            details["file_path"] = file_path
        
        super().__init__(message, details)
        self.url = url
        self.status_code = status_code
        self.file_path = file_path


class DownloadTimeoutError(DownloadError):
    """Raised when download operations timeout."""
    
    def __init__(self, message: str, url: Optional[str] = None, timeout_seconds: Optional[int] = None):
        details = {}
        if url:
            details["url"] = url
        if timeout_seconds:
            details["timeout_seconds"] = timeout_seconds
        
        super().__init__(message, url)
        self.timeout_seconds = timeout_seconds


class DownloadSizeError(DownloadError):
    """Raised when downloaded file size is invalid."""
    
    def __init__(self, message: str, expected_size: Optional[int] = None, actual_size: Optional[int] = None):
        details = {}
        if expected_size is not None:
            details["expected_size"] = expected_size
        if actual_size is not None:
            details["actual_size"] = actual_size
        
        super().__init__(message)
        self.expected_size = expected_size
        self.actual_size = actual_size


class ExtractionError(EnterpriseHarvesterError):
    """Raised when file extraction operations fail."""
    
    def __init__(self, message: str, file_path: Optional[str] = None, extraction_tool: Optional[str] = None):
        details = {}
        if file_path:
            details["file_path"] = file_path
        if extraction_tool:
            details["extraction_tool"] = extraction_tool
        
        super().__init__(message, details)
        self.file_path = file_path
        self.extraction_tool = extraction_tool


class ExtractionToolNotFoundError(ExtractionError):
    """Raised when required extraction tool is not available."""
    
    def __init__(self, tool_name: str, alternatives: Optional[list] = None):
        message = f"Extraction tool '{tool_name}' not found"
        if alternatives:
            message += f". Alternatives: {', '.join(alternatives)}"
        
        super().__init__(message, None, tool_name)
        self.tool_name = tool_name
        self.alternatives = alternatives or []


class RegistryError(EnterpriseHarvesterError):
    """Raised when registry operations fail."""
    
    def __init__(self, message: str, registry_file: Optional[str] = None, operation: Optional[str] = None):
        details = {}
        if registry_file:
            details["registry_file"] = registry_file
        if operation:
            details["operation"] = operation
        
        super().__init__(message, details)
        self.registry_file = registry_file
        self.operation = operation


class RegistryCorruptionError(RegistryError):
    """Raised when registry data is corrupted."""
    
    def __init__(self, message: str, registry_file: Optional[str] = None, backup_available: bool = False):
        super().__init__(message, registry_file, "read")
        self.backup_available = backup_available


class DuplicationError(EnterpriseHarvesterError):
    """Raised when driver deduplication fails."""
    
    def __init__(self, message: str, driver_hash: Optional[str] = None, conflict_count: Optional[int] = None):
        details = {}
        if driver_hash:
            details["driver_hash"] = driver_hash
        if conflict_count is not None:
            details["conflict_count"] = conflict_count
        
        super().__init__(message, details)
        self.driver_hash = driver_hash
        self.conflict_count = conflict_count


class ValidationError(EnterpriseHarvesterError):
    """Raised when data validation fails."""
    
    def __init__(self, message: str, field_name: Optional[str] = None, field_value: Optional[Any] = None):
        details = {}
        if field_name:
            details["field_name"] = field_name
        if field_value is not None:
            details["field_value"] = field_value
        
        super().__init__(message, details)
        self.field_name = field_name
        self.field_value = field_value


class NetworkError(EnterpriseHarvesterError):
    """Raised when network operations fail."""
    
    def __init__(self, message: str, url: Optional[str] = None, error_code: Optional[str] = None):
        details = {}
        if url:
            details["url"] = url
        if error_code:
            details["error_code"] = error_code
        
        super().__init__(message, details)
        self.url = url
        self.error_code = error_code


class NetworkConnectionError(NetworkError):
    """Raised when network connection fails."""
    
    def __init__(self, message: str, url: Optional[str] = None, retry_count: int = 0):
        super().__init__(message, url, "connection_failed")
        self.retry_count = retry_count


class BatchError(EnterpriseHarvesterError):
    """Raised when batch operations fail."""
    
    def __init__(self, message: str, batch_id: Optional[str] = None, failed_count: Optional[int] = None, 
                 total_count: Optional[int] = None):
        details = {}
        if batch_id:
            details["batch_id"] = batch_id
        if failed_count is not None:
            details["failed_count"] = failed_count
        if total_count is not None:
            details["total_count"] = total_count
        
        super().__init__(message, details)
        self.batch_id = batch_id
        self.failed_count = failed_count
        self.total_count = total_count


class ReportError(EnterpriseHarvesterError):
    """Raised when report generation fails."""
    
    def __init__(self, message: str, report_type: Optional[str] = None, output_path: Optional[str] = None):
        details = {}
        if report_type:
            details["report_type"] = report_type
        if output_path:
            details["output_path"] = output_path
        
        super().__init__(message, details)
        self.report_type = report_type
        self.output_path = output_path


class DependencyError(EnterpriseHarvesterError):
    """Raised when required dependencies are missing."""
    
    def __init__(self, message: str, dependency_name: Optional[str] = None, install_command: Optional[str] = None):
        details = {}
        if dependency_name:
            details["dependency_name"] = dependency_name
        if install_command:
            details["install_command"] = install_command
        
        super().__init__(message, details)
        self.dependency_name = dependency_name
        self.install_command = install_command


class PermissionError(EnterpriseHarvesterError):
    """Raised when file/directory permission errors occur."""
    
    def __init__(self, message: str, path: Optional[str] = None, operation: Optional[str] = None):
        details = {}
        if path:
            details["path"] = path
        if operation:
            details["operation"] = operation
        
        super().__init__(message, details)
        self.path = path
        self.operation = operation


class DiskSpaceError(EnterpriseHarvesterError):
    """Raised when insufficient disk space is available."""
    
    def __init__(self, message: str, required_space_mb: Optional[int] = None, 
                 available_space_mb: Optional[int] = None, path: Optional[str] = None):
        details = {}
        if required_space_mb is not None:
            details["required_space_mb"] = required_space_mb
        if available_space_mb is not None:
            details["available_space_mb"] = available_space_mb
        if path:
            details["path"] = path
        
        super().__init__(message, details)
        self.required_space_mb = required_space_mb
        self.available_space_mb = available_space_mb
        self.path = path


# Exception mapping for HTTP status codes
HTTP_EXCEPTION_MAP = {
    400: ValidationError,
    401: NetworkError,
    403: PermissionError,
    404: SearchError,
    408: SearchTimeoutError,
    429: SearchRateLimitError,
    500: NetworkError,
    502: NetworkError,
    503: NetworkError,
    504: NetworkConnectionError,
}


def create_http_exception(status_code: int, message: str, **kwargs) -> EnterpriseHarvesterError:
    """Create appropriate exception based on HTTP status code."""
    exception_class = HTTP_EXCEPTION_MAP.get(status_code, NetworkError)
    return exception_class(message, **kwargs)


def handle_extraction_error(error: Exception, file_path: str, tool: str) -> ExtractionError:
    """Convert generic extraction errors to specific ExtractionError."""
    if "not found" in str(error).lower() or "command not found" in str(error).lower():
        return ExtractionToolNotFoundError(tool)
    else:
        return ExtractionError(f"Extraction failed: {error}", file_path, tool)


def handle_network_error(error: Exception, url: str = None) -> NetworkError:
    """Convert generic network errors to specific NetworkError."""
    error_msg = str(error).lower()
    
    if "timeout" in error_msg:
        return NetworkConnectionError(f"Connection timeout: {error}", url)
    elif "connection" in error_msg:
        return NetworkConnectionError(f"Connection failed: {error}", url)
    elif "ssl" in error_msg or "certificate" in error_msg:
        return NetworkError(f"SSL/Certificate error: {error}", url, "ssl_error")
    else:
        return NetworkError(f"Network error: {error}", url)


def validate_and_raise(condition: bool, exception_class: type, message: str, **kwargs):
    """Validate condition and raise exception if false."""
    if not condition:
        raise exception_class(message, **kwargs)


class ErrorContext:
    """Context manager for enhanced error handling."""
    
    def __init__(self, operation: str, **context_data):
        self.operation = operation
        self.context_data = context_data
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type and issubclass(exc_type, Exception):
            # Enhance exception with context
            if hasattr(exc_val, 'details'):
                exc_val.details.update(self.context_data)
                exc_val.details['operation'] = self.operation
        return False  # Don't suppress the exception