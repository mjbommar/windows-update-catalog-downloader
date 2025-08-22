"""
Default configuration constants for enterprise harvester.

Provides sensible defaults for all configuration parameters.
"""

from typing import Dict, Any

# Default timeout values (seconds)
DEFAULT_TIMEOUTS = {
    "search_query": 30,
    "download_file": 300,
    "extraction": 120,
    "network_connect": 10,
}

# Default concurrency limits
DEFAULT_CONCURRENCY = {
    "max_concurrent_searches": 3,
    "max_concurrent_downloads": 5,
    "max_queries_per_batch": 100,
    "download_batch_size": 50,
}

# Default rate limiting (seconds)
DEFAULT_RATE_LIMITS = {
    "search_delay": 0.5,
    "download_delay": 0.1,
    "retry_delay": 2.0,
}

# Default file size limits (MB)
DEFAULT_SIZE_LIMITS = {
    "max_download_size": 500,
    "warning_size": 100,
    "batch_size_limit": 5000,
}

# Default retry configuration
DEFAULT_RETRY_CONFIG = {
    "max_retries": 3,
    "exponential_backoff": True,
    "retry_status_codes": [429, 500, 502, 503, 504],
}

# Default directory structure
DEFAULT_DIRECTORIES = {
    "base_name": "windows_drivers",
    "config_subdir": "config",
    "data_subdir": "data", 
    "registry_subdir": "registry",
    "downloads_subdir": "downloads",
    "reports_subdir": "reports",
    "backups_subdir": "backups",
    "logs_subdir": "logs",
}

# Default file patterns
DEFAULT_FILE_PATTERNS = {
    "driver_extensions": [".cab", ".msu", ".exe"],
    "extracted_driver_extensions": [".sys", ".inf", ".dll"],
    "archive_extensions": [".zip", ".7z", ".rar"],
    "config_extension": ".json",
    "report_extensions": [".json", ".csv", ".html"],
}

# Default Windows Update Catalog settings
DEFAULT_CATALOG_SETTINGS = {
    "base_url": "https://catalog.update.microsoft.com",
    "search_endpoint": "/Search.aspx",
    "download_endpoint": "/DownloadDialog.aspx",
    "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "follow_redirects": True,
    "verify_ssl": True,
}

# Default extraction settings
DEFAULT_EXTRACTION_SETTINGS = {
    "extract_cab_files": True,
    "extract_msu_files": True,
    "extract_exe_files": False,
    "cleanup_archives": False,
    "create_extraction_subdirs": True,
    "preserve_timestamps": True,
}

# Default deduplication settings
DEFAULT_DEDUPLICATION = {
    "enabled": True,
    "hash_algorithm": "md5",
    "include_title": True,
    "include_version": False,
    "skip_duplicates": True,
}

# Default logging configuration
DEFAULT_LOGGING = {
    "level": "INFO",
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "file_rotation": True,
    "max_file_size_mb": 10,
    "backup_count": 5,
}

# Default progress reporting
DEFAULT_PROGRESS = {
    "enabled": True,
    "update_interval": 5,
    "show_percentage": True,
    "show_eta": True,
    "show_speed": True,
}

# Complete default configuration
DEFAULT_ENTERPRISE_CONFIG: Dict[str, Any] = {
    "organization": {
        "name": "Enterprise Organization",
        "data_directory": "./enterprise_drivers",
        "contact_email": "",
        "description": "Enterprise driver harvesting operation"
    },
    
    "harvesting": {
        "strategy": "comprehensive",
        "enable_deduplication": True,
        "save_intermediate_results": True,
        "resume_on_failure": True,
        "cleanup_on_completion": False
    },
    
    "search": {
        "max_queries_per_batch": DEFAULT_CONCURRENCY["max_queries_per_batch"],
        "concurrent_queries": DEFAULT_CONCURRENCY["max_concurrent_searches"],
        "rate_limit_delay": DEFAULT_RATE_LIMITS["search_delay"],
        "timeout_seconds": DEFAULT_TIMEOUTS["search_query"],
        "fetch_download_urls": True,
        "retry_failed_queries": True,
        "max_retries": DEFAULT_RETRY_CONFIG["max_retries"]
    },
    
    "download": {
        "base_directory": "./downloads",
        "max_concurrent": DEFAULT_CONCURRENCY["max_concurrent_downloads"],
        "batch_size": DEFAULT_CONCURRENCY["download_batch_size"],
        "timeout_seconds": DEFAULT_TIMEOUTS["download_file"],
        "max_file_size_mb": DEFAULT_SIZE_LIMITS["max_download_size"],
        "extract_cab_files": DEFAULT_EXTRACTION_SETTINGS["extract_cab_files"],
        "verify_downloads": True,
        "overwrite_existing": False,
        "cleanup_failed": True
    }
}

# Environment-specific defaults
DEVELOPMENT_OVERRIDES = {
    "search": {
        "max_queries_per_batch": 20,
        "concurrent_queries": 1,
        "rate_limit_delay": 1.0,
    },
    "download": {
        "max_concurrent": 2,
        "batch_size": 10,
        "max_file_size_mb": 100,
    }
}

PRODUCTION_OVERRIDES = {
    "search": {
        "max_queries_per_batch": 200,
        "concurrent_queries": 5,
        "rate_limit_delay": 0.3,
    },
    "download": {
        "max_concurrent": 10,
        "batch_size": 100,
        "max_file_size_mb": 1000,
    }
}

# Hardware-specific defaults for targeted searches
HARDWARE_SPECIFIC_DEFAULTS = {
    "laptops": {
        "focus_categories": ["Graphics", "Audio", "Network", "Input", "Power"],
        "priority_vendors": ["Intel", "AMD", "NVIDIA", "Realtek", "Synaptics"],
        "search_patterns": ["ThinkPad", "Latitude", "ProBook", "EliteBook"]
    },
    
    "desktops": {
        "focus_categories": ["Graphics", "Audio", "Network", "Storage", "Chipset"],
        "priority_vendors": ["Intel", "AMD", "NVIDIA", "Realtek", "Broadcom"],
        "search_patterns": ["OptiPlex", "ThinkCentre", "ProDesk", "Veriton"]
    },
    
    "servers": {
        "focus_categories": ["Network", "Storage", "System", "Security"],
        "priority_vendors": ["Intel", "Broadcom", "LSI", "Adaptec", "Mellanox"],
        "search_patterns": ["PowerEdge", "ProLiant", "ThinkServer", "System x"]
    },
    
    "workstations": {
        "focus_categories": ["Graphics", "Storage", "Network", "Audio"],
        "priority_vendors": ["NVIDIA", "AMD", "Intel", "Quadro", "FirePro"],
        "search_patterns": ["Precision", "Z Workstation", "ThinkStation"]
    }
}

def get_default_config(environment: str = "production") -> Dict[str, Any]:
    """Get default configuration for specified environment."""
    # Build the correct structure for EnterpriseSettings
    config = {
        "organization": {
            "name": "Enterprise Organization",
            "description": "Enterprise driver harvesting operation",
            "data_directory": "./enterprise_data",
            "folder_structure": ["vendor", "category", "driver_hash"],
            "deduplication_enabled": True,
            "resumable_downloads": True
        },
        "harvesting": {
            "base_directory": "enterprise_drivers",
            "max_concurrent_downloads": 3,
            "batch_size": 50,
            "timeout_seconds": 300,
            "rate_limit_delay_seconds": 0.5,
            "retry_attempts": 3
        },
        "search": {
            "max_queries_per_batch": 100,
            "concurrent_queries": 3,
            "rate_limit_delay": 0.5,
            "timeout_seconds": 30,
            "fetch_download_urls": True
        },
        "download": {
            "base_directory": "./downloads",
            "max_concurrent": 5,
            "batch_size": 50,
            "timeout_seconds": 300,
            "retry_attempts": 3,
            "extract_cab_files": True,
            "verify_downloads": True,
            "overwrite_existing": False,
            "max_file_size_mb": 500
        }
    }
    
    if environment == "development":
        # Apply development overrides
        for section, overrides in DEVELOPMENT_OVERRIDES.items():
            if section in config:
                config[section].update(overrides)
    elif environment == "production":
        # Apply production overrides
        for section, overrides in PRODUCTION_OVERRIDES.items():
            if section in config:
                config[section].update(overrides)
    
    return config

def get_hardware_defaults(hardware_type: str) -> Dict[str, Any]:
    """Get hardware-specific default configuration."""
    return HARDWARE_SPECIFIC_DEFAULTS.get(hardware_type, {})

def validate_config_bounds(config: Dict[str, Any]) -> Dict[str, Any]:
    """Validate and enforce bounds on configuration values."""
    validated = config.copy()
    
    # Enforce concurrency limits
    if "search" in validated:
        search = validated["search"]
        search["concurrent_queries"] = max(1, min(search.get("concurrent_queries", 3), 10))
        search["max_queries_per_batch"] = max(10, min(search.get("max_queries_per_batch", 100), 1000))
        search["rate_limit_delay"] = max(0.1, min(search.get("rate_limit_delay", 0.5), 5.0))
    
    if "download" in validated:
        download = validated["download"]
        download["max_concurrent"] = max(1, min(download.get("max_concurrent", 5), 20))
        download["batch_size"] = max(5, min(download.get("batch_size", 50), 200))
        download["max_file_size_mb"] = max(1, min(download.get("max_file_size_mb", 500), 5000))
    
    return validated