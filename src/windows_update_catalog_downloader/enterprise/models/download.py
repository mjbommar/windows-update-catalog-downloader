"""
Download-related Pydantic models.

Models for download requests, results, and batch operations.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_serializer, field_validator

from .driver import DriverInfo, DriverStatus


class DownloadStatus(str, Enum):
    """Download operation status."""
    PENDING = "pending"
    DOWNLOADING = "downloading"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


class ExtractionStatus(str, Enum):
    """CAB extraction status."""
    NOT_REQUIRED = "not_required"
    PENDING = "pending"
    EXTRACTING = "extracting"
    COMPLETED = "completed"
    FAILED = "failed"


class DownloadRequest(BaseModel):
    """
    Download request for a single driver.
    """

    driver_info: DriverInfo = Field(description="Driver to download")

    # Download configuration
    download_directory: Path = Field(description="Target download directory")
    extract_cab: bool = Field(default=True, description="Extract CAB files")
    verify_download: bool = Field(default=True, description="Verify download integrity")
    overwrite_existing: bool = Field(default=False, description="Overwrite existing files")

    # Request metadata
    request_id: str = Field(description="Unique request identifier")
    priority: int = Field(default=5, ge=1, le=10, description="Download priority")
    timeout_seconds: int = Field(default=300, description="Download timeout")

    # Tracking
    created_at: datetime = Field(default_factory=datetime.now, description="Request creation time")
    started_at: datetime | None = Field(default=None, description="Download start time")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_serializer('download_directory')
    def serialize_path(self, v: Path) -> str | None:
        """Serialize Path to string."""
        return str(v) if v else None

    @field_serializer('created_at', 'started_at')
    def serialize_datetime(self, v: datetime | None) -> str | None:
        """Serialize datetime to ISO format."""
        return v.isoformat() if v else None

    @field_validator('request_id', mode='before')
    @classmethod
    def generate_request_id(cls, v, info: ValidationInfo):
        """Generate request ID if not provided."""
        if v:
            return v

        driver_info = info.data.get('driver_info')
        if driver_info:
            return f"req_{driver_info.update_id}_{int(datetime.now().timestamp())}"

        return f"req_{int(datetime.now().timestamp())}"


class DownloadResult(BaseModel):
    """
    Result of a download operation.
    """

    request: DownloadRequest = Field(description="Original download request")

    # Download results
    status: DownloadStatus = Field(default=DownloadStatus.PENDING, description="Download status")
    downloaded_file: Path | None = Field(default=None, description="Downloaded file path")
    file_size_bytes: int | None = Field(default=None, description="Downloaded file size")

    # Extraction results
    extraction_status: ExtractionStatus = Field(default=ExtractionStatus.NOT_REQUIRED, description="Extraction status")
    extracted_directory: Path | None = Field(default=None, description="Extraction directory")
    extracted_files: list[str] = Field(default_factory=list, description="List of extracted files")

    # File categorization
    sys_files: list[str] = Field(default_factory=list, description="Extracted .sys files")
    inf_files: list[str] = Field(default_factory=list, description="Extracted .inf files")
    dll_files: list[str] = Field(default_factory=list, description="Extracted .dll files")
    other_files: list[str] = Field(default_factory=list, description="Other extracted files")

    # Timing information
    download_started_at: datetime | None = Field(default=None, description="Download start time")
    download_completed_at: datetime | None = Field(default=None, description="Download completion time")
    extraction_started_at: datetime | None = Field(default=None, description="Extraction start time")
    extraction_completed_at: datetime | None = Field(default=None, description="Extraction completion time")

    # Performance metrics
    download_duration_seconds: float | None = Field(default=None, description="Download duration")
    download_speed_mbps: float | None = Field(default=None, description="Download speed in Mbps")

    # Error tracking
    error_message: str | None = Field(default=None, description="Error message if failed")
    retry_count: int = Field(default=0, description="Number of retry attempts")

    # Verification
    file_hash: str | None = Field(default=None, description="File hash for verification")
    verified: bool = Field(default=False, description="File integrity verified")

    model_config = ConfigDict(arbitrary_types_allowed=True)

    @field_serializer('downloaded_file', 'extracted_directory')
    def serialize_path(self, v: Path | None) -> str | None:
        """Serialize Path to string."""
        return str(v) if v else None

    @field_serializer('download_started_at', 'download_completed_at', 'extraction_started_at', 'extraction_completed_at')
    def serialize_datetime(self, v: datetime | None) -> str | None:
        """Serialize datetime to ISO format."""
        return v.isoformat() if v else None

    def mark_download_started(self) -> None:
        """Mark download as started."""
        self.status = DownloadStatus.DOWNLOADING
        self.download_started_at = datetime.now()
        self.request.driver_info.status = DriverStatus.DOWNLOADING

    def mark_download_completed(self, file_path: Path, file_size: int) -> None:
        """Mark download as completed."""
        self.status = DownloadStatus.COMPLETED
        self.downloaded_file = file_path
        self.file_size_bytes = file_size
        self.download_completed_at = datetime.now()
        self.request.driver_info.status = DriverStatus.DOWNLOADED

        # Calculate duration and speed
        if self.download_started_at:
            duration = (self.download_completed_at - self.download_started_at).total_seconds()
            self.download_duration_seconds = duration

            if duration > 0 and file_size > 0:
                mbytes = file_size / (1024 * 1024)
                self.download_speed_mbps = (mbytes * 8) / duration  # Convert to Mbps

    def mark_download_failed(self, error: str) -> None:
        """Mark download as failed."""
        self.status = DownloadStatus.FAILED
        self.error_message = error
        self.retry_count += 1
        self.request.driver_info.status = DriverStatus.FAILED

    def mark_extraction_started(self) -> None:
        """Mark extraction as started."""
        self.extraction_status = ExtractionStatus.EXTRACTING
        self.extraction_started_at = datetime.now()
        self.request.driver_info.status = DriverStatus.EXTRACTING

    def mark_extraction_completed(self, extract_dir: Path, files: list[str]) -> None:
        """Mark extraction as completed."""
        self.extraction_status = ExtractionStatus.COMPLETED
        self.extracted_directory = extract_dir
        self.extracted_files = files
        self.extraction_completed_at = datetime.now()
        self.request.driver_info.status = DriverStatus.EXTRACTED

        # Categorize extracted files
        self.sys_files = [f for f in files if f.lower().endswith('.sys')]
        self.inf_files = [f for f in files if f.lower().endswith('.inf')]
        self.dll_files = [f for f in files if f.lower().endswith('.dll')]
        self.other_files = [f for f in files if not any(f.lower().endswith(ext)
                                                       for ext in ['.sys', '.inf', '.dll'])]

    def mark_extraction_failed(self, error: str) -> None:
        """Mark extraction as failed."""
        self.extraction_status = ExtractionStatus.FAILED
        self.error_message = f"{self.error_message or ''}\nExtraction failed: {error}".strip()

    def get_total_duration_seconds(self) -> float:
        """Get total operation duration."""
        if not self.download_started_at:
            return 0.0

        end_time = self.extraction_completed_at or self.download_completed_at or datetime.now()
        return (end_time - self.download_started_at).total_seconds()

    def is_successful(self) -> bool:
        """Check if download was successful."""
        return self.status == DownloadStatus.COMPLETED

    def has_drivers(self) -> bool:
        """Check if extraction found driver files."""
        return len(self.sys_files) > 0


class DownloadBatch(BaseModel):
    """
    Batch download operation.
    """

    batch_id: str = Field(description="Unique batch identifier")
    requests: list[DownloadRequest] = Field(description="Download requests in batch")

    # Batch configuration
    max_concurrent: int = Field(default=3, ge=1, le=10, description="Maximum concurrent downloads")
    batch_size: int = Field(default=50, description="Number of downloads per batch")

    # Batch metadata
    created_at: datetime = Field(default_factory=datetime.now, description="Batch creation time")
    started_at: datetime | None = Field(default=None, description="Batch start time")
    completed_at: datetime | None = Field(default=None, description="Batch completion time")

    # Batch statistics
    total_requests: int = Field(default=0, description="Total download requests")
    completed_downloads: int = Field(default=0, description="Completed downloads")
    failed_downloads: int = Field(default=0, description="Failed downloads")
    skipped_downloads: int = Field(default=0, description="Skipped downloads")

    # Size statistics
    total_bytes_downloaded: int = Field(default=0, description="Total bytes downloaded")
    total_files_extracted: int = Field(default=0, description="Total files extracted")
    total_driver_files: int = Field(default=0, description="Total .sys files found")

    # Results
    results: list[DownloadResult] = Field(default_factory=list, description="Download results")

    @field_serializer('created_at', 'started_at', 'completed_at')
    def serialize_datetime(self, v: datetime | None) -> str | None:
        """Serialize datetime to ISO format."""
        return v.isoformat() if v else None

    @field_validator('total_requests', mode='before')
    @classmethod
    def set_total_requests(cls, v, info: ValidationInfo):
        """Set total requests from requests list."""
        requests = info.data.get('requests', [])
        return len(requests)

    def start_batch(self) -> None:
        """Mark batch as started."""
        self.started_at = datetime.now()

    def complete_batch(self) -> None:
        """Mark batch as completed and update statistics."""
        self.completed_at = datetime.now()

        # Update statistics
        self.completed_downloads = len([r for r in self.results if r.status == DownloadStatus.COMPLETED])
        self.failed_downloads = len([r for r in self.results if r.status == DownloadStatus.FAILED])
        self.skipped_downloads = len([r for r in self.results if r.status == DownloadStatus.SKIPPED])

        self.total_bytes_downloaded = sum(r.file_size_bytes or 0 for r in self.results)
        self.total_files_extracted = sum(len(r.extracted_files) for r in self.results)
        self.total_driver_files = sum(len(r.sys_files) for r in self.results)

    def add_result(self, result: DownloadResult) -> None:
        """Add a download result to the batch."""
        self.results.append(result)

    def get_progress_percentage(self) -> float:
        """Get batch progress as percentage."""
        if self.total_requests == 0:
            return 0.0

        completed = len([r for r in self.results
                        if r.status in [DownloadStatus.COMPLETED, DownloadStatus.FAILED, DownloadStatus.SKIPPED]])
        return (completed / self.total_requests) * 100.0

    def get_success_rate(self) -> float:
        """Get success rate as percentage."""
        if len(self.results) == 0:
            return 0.0

        successful = len([r for r in self.results if r.status == DownloadStatus.COMPLETED])
        return (successful / len(self.results)) * 100.0

    def get_average_speed_mbps(self) -> float:
        """Get average download speed."""
        speeds = [r.download_speed_mbps for r in self.results
                 if r.download_speed_mbps is not None]

        if not speeds:
            return 0.0

        return sum(speeds) / len(speeds)

    def get_total_size_mb(self) -> float:
        """Get total downloaded size in MB."""
        return self.total_bytes_downloaded / (1024 * 1024)

    def get_summary(self) -> dict[str, Any]:
        """Get batch summary statistics."""
        duration_minutes = 0.0
        if self.started_at and self.completed_at:
            duration_minutes = (self.completed_at - self.started_at).total_seconds() / 60

        return {
            "batch_id": self.batch_id,
            "total_requests": self.total_requests,
            "completed_downloads": self.completed_downloads,
            "failed_downloads": self.failed_downloads,
            "skipped_downloads": self.skipped_downloads,
            "success_rate": self.get_success_rate(),
            "progress_percentage": self.get_progress_percentage(),
            "total_size_mb": self.get_total_size_mb(),
            "total_driver_files": self.total_driver_files,
            "average_speed_mbps": self.get_average_speed_mbps(),
            "duration_minutes": duration_minutes,
        }
