"""
Pydantic-based configuration management for enterprise driver harvesting.
"""

import json
from pathlib import Path
from typing import List, Literal

from pydantic import BaseModel, Field, validator
from pydantic_settings import BaseSettings


class OrganizationConfig(BaseModel):
    """Organization-specific configuration."""
    
    name: str = Field(description="Organization name")
    description: str = Field(description="Organization description")
    data_directory: str = Field(default="./enterprise_data", description="Data directory for registry and reports")


class HarvestingConfig(BaseModel):
    """Driver harvesting configuration."""
    
    base_directory: str = Field(default="enterprise_drivers", description="Base directory for driver storage")
    max_concurrent_downloads: int = Field(default=3, ge=1, le=10, description="Maximum concurrent downloads")
    batch_size: int = Field(default=50, ge=1, le=500, description="Number of drivers per batch")
    timeout_seconds: int = Field(default=300, ge=30, le=3600, description="Download timeout in seconds")
    rate_limit_delay_seconds: float = Field(default=0.5, ge=0.1, le=5.0, description="Delay between requests")
    retry_attempts: int = Field(default=3, ge=1, le=10, description="Number of retry attempts")


class SearchConfig(BaseModel):
    """Search configuration."""
    
    max_queries_per_batch: int = Field(default=100, description="Maximum queries per batch")
    concurrent_queries: int = Field(default=3, description="Concurrent queries")
    rate_limit_delay: float = Field(default=0.5, description="Rate limit delay")
    timeout_seconds: int = Field(default=30, description="Query timeout")
    fetch_download_urls: bool = Field(default=True, description="Fetch download URLs")
    max_retries: int = Field(default=3, description="Max retries")
    include_legacy_vendors: bool = Field(default=True, description="Include legacy vendor searches")
    include_oem_specific: bool = Field(default=True, description="Include OEM-specific searches")
    include_specialized_hardware: bool = Field(default=True, description="Include specialized hardware")
    max_results_per_query: int = Field(default=100, ge=10, le=1000, description="Maximum results per search query")
    enable_broad_search: bool = Field(default=True, description="Enable broad search patterns")


class DownloadConfig(BaseModel):
    """Download and extraction configuration."""
    
    base_directory: str = Field(default="./downloads", description="Base download directory")
    max_concurrent: int = Field(default=5, description="Max concurrent downloads")
    batch_size: int = Field(default=50, description="Download batch size")
    timeout_seconds: int = Field(default=300, description="Download timeout")
    max_file_size_mb: int = Field(default=500, description="Max file size in MB")
    extract_cab_files: bool = Field(default=True, description="Extract CAB files automatically")
    verify_downloads: bool = Field(default=True, description="Verify download integrity")
    overwrite_existing: bool = Field(default=False, description="Overwrite existing files")
    cleanup_failed: bool = Field(default=True, description="Cleanup failed downloads")
    keep_original_files: bool = Field(default=True, description="Keep original MSU/CAB files")
    generate_dism_scripts: bool = Field(default=True, description="Generate DISM integration scripts")


class OrganizationStructureConfig(BaseModel):
    """Folder organization configuration."""
    
    folder_structure: List[Literal["vendor", "category", "driver_hash"]] = Field(
        default=["vendor", "category", "driver_hash"],
        description="Folder hierarchy structure"
    )
    deduplication_enabled: bool = Field(default=True, description="Enable deduplication")
    resumable_downloads: bool = Field(default=True, description="Enable resumable downloads")
    
    @validator('folder_structure')
    def validate_folder_structure(cls, v):
        required = {"vendor", "category", "driver_hash"}
        if set(v) != required:
            raise ValueError(f"folder_structure must contain exactly: {required}")
        return v


class ReportingConfig(BaseModel):
    """Reporting configuration."""
    
    generate_detailed_reports: bool = Field(default=True, description="Generate detailed reports")
    include_vendor_analysis: bool = Field(default=True, description="Include vendor analysis")
    include_size_analysis: bool = Field(default=True, description="Include size analysis")
    export_formats: List[Literal["json", "csv", "xlsx"]] = Field(
        default=["json", "csv"],
        description="Report export formats"
    )


class LoggingConfig(BaseModel):
    """Logging configuration."""
    
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO", description="Log level")
    file_rotation: bool = Field(default=True, description="Enable log file rotation")
    max_log_size_mb: int = Field(default=100, ge=1, le=1000, description="Maximum log file size in MB")
    backup_count: int = Field(default=5, ge=1, le=20, description="Number of backup log files")


class EnterpriseSettings(BaseSettings):
    """
    Complete enterprise settings configuration.
    
    Loads configuration from JSON file with Pydantic validation.
    """
    
    organization: OrganizationConfig = Field(default_factory=OrganizationConfig)
    harvesting: HarvestingConfig = Field(default_factory=HarvestingConfig)
    search: SearchConfig = Field(default_factory=SearchConfig)
    download: DownloadConfig = Field(default_factory=DownloadConfig)
    organization_structure: OrganizationStructureConfig = Field(
        default_factory=OrganizationStructureConfig,
        alias="organization"
    )
    reporting: ReportingConfig = Field(default_factory=ReportingConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
    
    @classmethod
    def load_from_json(cls, config_path: Path) -> "EnterpriseSettings":
        """
        Load settings from JSON configuration file.
        
        Args:
            config_path: Path to JSON configuration file
            
        Returns:
            Validated EnterpriseSettings instance
            
        Raises:
            FileNotFoundError: If config file doesn't exist
            ValueError: If config is invalid
        """
        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config_data = json.load(f)
            
            return cls(**config_data)
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in configuration file: {e}")
        except Exception as e:
            raise ValueError(f"Failed to load configuration: {e}")
    
    @classmethod
    def get_default_config_path(cls) -> Path:
        """Get the default configuration file path."""
        return Path(__file__).parent / "enterprise_config.json"
    
    @classmethod
    def load_default(cls) -> "EnterpriseSettings":
        """Load default configuration."""
        return cls.load_from_json(cls.get_default_config_path())
    
    def save_to_json(self, config_path: Path) -> None:
        """
        Save current settings to JSON file.
        
        Args:
            config_path: Path where to save the configuration
        """
        config_data = self.model_dump(by_alias=True)
        
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(config_data, f, indent=2, ensure_ascii=False)
    
    def get_base_directory(self) -> Path:
        """Get the base directory as a Path object."""
        return Path(self.harvesting.base_directory)
    
    def validate_configuration(self) -> List[str]:
        """
        Validate the current configuration and return any warnings.
        
        Returns:
            List of warning messages
        """
        warnings = []
        
        # Check for performance warnings
        if self.harvesting.max_concurrent_downloads > 5:
            warnings.append("High concurrent downloads may overwhelm servers")
        
        if self.harvesting.batch_size > 100:
            warnings.append("Large batch sizes may cause memory issues")
        
        if self.harvesting.timeout_seconds < 60:
            warnings.append("Short timeouts may cause failures for large drivers")
        
        # Check for storage warnings
        base_dir = self.get_base_directory()
        if base_dir.exists():
            try:
                import shutil
                _, _, free_space = shutil.disk_usage(base_dir)
                free_gb = free_space / (1024**3)
                
                if free_gb < 50:
                    warnings.append(f"Low disk space: {free_gb:.1f}GB available (recommend 50GB+)")
            except Exception:
                pass
        
        return warnings