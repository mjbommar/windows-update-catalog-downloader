"""
Registry service for driver deduplication and persistence.

Manages driver metadata, deduplication, and resumable operations.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any, Set

from ..models.driver import DriverInfo, DriverMetadata, DriverCollection, DriverStatus
from ..models.search import SearchResult, SearchBatch
from ..models.download import DownloadResult, DownloadBatch
from ..config.settings import EnterpriseSettings


class RegistryService:
    """Service for managing driver registry and persistence."""
    
    def __init__(self, settings: EnterpriseSettings):
        self.settings = settings
        self.registry_dir = Path(settings.organization.data_directory) / "registry"
        self.registry_dir.mkdir(parents=True, exist_ok=True)
        
        # Registry files
        self.drivers_db_file = self.registry_dir / "drivers.json"
        self.search_history_file = self.registry_dir / "search_history.json"
        self.download_history_file = self.registry_dir / "download_history.json"
        self.hashes_file = self.registry_dir / "driver_hashes.json"
        
        # In-memory collections
        self.driver_collection = DriverCollection()
        self.known_hashes: Set[str] = set()
        
        # Load existing data
        self._load_registry()
    
    def _load_registry(self) -> None:
        """Load existing registry data."""
        try:
            # Load driver collection
            if self.drivers_db_file.exists():
                with open(self.drivers_db_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.driver_collection = DriverCollection.model_validate(data)
            
            # Load known hashes
            if self.hashes_file.exists():
                with open(self.hashes_file, 'r', encoding='utf-8') as f:
                    self.known_hashes = set(json.load(f))
            
        except Exception:
            # Start with empty registry if loading fails
            self.driver_collection = DriverCollection()
            self.known_hashes = set()
    
    def save_registry(self) -> None:
        """Save registry data to disk."""
        try:
            # Save driver collection
            with open(self.drivers_db_file, 'w', encoding='utf-8') as f:
                f.write(self.driver_collection.model_dump_json(indent=2))
            
            # Save known hashes
            with open(self.hashes_file, 'w', encoding='utf-8') as f:
                json.dump(list(self.known_hashes), f, indent=2)
                
        except Exception as e:
            print(f"Warning: Failed to save registry: {e}")
    
    def add_search_results(self, search_results: List[SearchResult]) -> int:
        """Add search results to registry, returning count of new drivers."""
        new_count = 0
        
        for result in search_results:
            for driver_info in result.drivers:
                if self.is_duplicate(driver_info):
                    continue
                
                # Create driver metadata
                driver_metadata = DriverMetadata(driver_info=driver_info)
                
                # Add to collection
                self.driver_collection.add_driver(driver_metadata)
                self.known_hashes.add(driver_info.driver_hash)
                new_count += 1
        
        # Save updated registry
        self.save_registry()
        return new_count
    
    def update_download_results(self, download_results: List[DownloadResult]) -> None:
        """Update registry with download results."""
        for result in download_results:
            driver_hash = result.request.driver_info.driver_hash
            
            # Find driver in collection
            for driver_metadata in self.driver_collection.drivers:
                if driver_metadata.driver_info.driver_hash == driver_hash:
                    # Update status and metadata
                    driver_metadata.driver_info.status = result.request.driver_info.status
                    
                    if result.downloaded_file:
                        driver_metadata.mark_downloaded(result.downloaded_file)
                    
                    if result.extracted_directory and result.extracted_files:
                        driver_metadata.mark_extracted(result.extracted_directory, result.extracted_files)
                    
                    if result.error_message:
                        driver_metadata.mark_failed(result.error_message)
                    
                    break
        
        # Save updated registry
        self.save_registry()
    
    def is_duplicate(self, driver_info: DriverInfo) -> bool:
        """Check if driver is already in registry."""
        return driver_info.driver_hash in self.known_hashes
    
    def get_pending_downloads(self) -> List[DriverMetadata]:
        """Get drivers that need to be downloaded."""
        return [
            driver for driver in self.driver_collection.drivers
            if driver.driver_info.status == DriverStatus.DISCOVERED
            and driver.driver_info.download_url is not None
        ]
    
    def get_failed_drivers(self) -> List[DriverMetadata]:
        """Get drivers that failed processing."""
        return self.driver_collection.get_failed_drivers()
    
    def get_successful_drivers(self) -> List[DriverMetadata]:
        """Get successfully processed drivers."""
        return self.driver_collection.get_successful_drivers()
    
    def get_drivers_by_vendor(self, vendor: str) -> List[DriverMetadata]:
        """Get drivers by vendor."""
        return self.driver_collection.get_by_vendor(vendor)
    
    def get_drivers_by_category(self, category: str) -> List[DriverMetadata]:
        """Get drivers by category."""
        return self.driver_collection.get_by_category(category)
    
    def get_collection_summary(self) -> Dict[str, Any]:
        """Get summary of driver collection."""
        return {
            "total_drivers": self.driver_collection.total_count,
            "vendors": len(self.driver_collection.by_vendor),
            "categories": len(self.driver_collection.by_category),
            "by_status": dict(self.driver_collection.by_status),
            "total_size_mb": self.driver_collection.get_total_size_mb(),
            "last_updated": self.driver_collection.updated_at.isoformat()
        }
    
    def log_search_batch(self, batch: SearchBatch) -> None:
        """Log search batch to history."""
        try:
            history = []
            if self.search_history_file.exists():
                with open(self.search_history_file, 'r', encoding='utf-8') as f:
                    history = json.load(f)
            
            # Add batch summary
            history.append({
                "batch_id": batch.batch_id,
                "timestamp": datetime.now().isoformat(),
                "strategy": batch.strategy.name,
                "summary": batch.get_summary()
            })
            
            # Keep only last 100 entries
            history = history[-100:]
            
            with open(self.search_history_file, 'w', encoding='utf-8') as f:
                json.dump(history, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            print(f"Warning: Failed to log search batch: {e}")
    
    def log_download_batch(self, batch: DownloadBatch) -> None:
        """Log download batch to history."""
        try:
            history = []
            if self.download_history_file.exists():
                with open(self.download_history_file, 'r', encoding='utf-8') as f:
                    history = json.load(f)
            
            # Add batch summary
            history.append({
                "batch_id": batch.batch_id,
                "timestamp": datetime.now().isoformat(),
                "summary": batch.get_summary()
            })
            
            # Keep only last 100 entries
            history = history[-100:]
            
            with open(self.download_history_file, 'w', encoding='utf-8') as f:
                json.dump(history, f, indent=2, ensure_ascii=False)
                
        except Exception as e:
            print(f"Warning: Failed to log download batch: {e}")
    
    def get_search_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent search history."""
        try:
            if not self.search_history_file.exists():
                return []
            
            with open(self.search_history_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
            
            return history[-limit:]
            
        except Exception:
            return []
    
    def get_download_history(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get recent download history."""
        try:
            if not self.download_history_file.exists():
                return []
            
            with open(self.download_history_file, 'r', encoding='utf-8') as f:
                history = json.load(f)
            
            return history[-limit:]
            
        except Exception:
            return []
    
    def cleanup_failed_downloads(self) -> int:
        """Clean up files from failed downloads."""
        cleanup_count = 0
        
        for driver in self.get_failed_drivers():
            if driver.local_path and driver.local_path.exists():
                try:
                    driver.local_path.unlink()
                    cleanup_count += 1
                except Exception:
                    continue
        
        return cleanup_count
    
    def export_collection(self, export_path: Path, format: str = "json") -> None:
        """Export driver collection to file."""
        export_path.parent.mkdir(parents=True, exist_ok=True)
        
        if format == "json":
            with open(export_path, 'w', encoding='utf-8') as f:
                f.write(self.driver_collection.model_dump_json(indent=2))
        
        elif format == "csv":
            import csv
            
            with open(export_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                
                # Header
                writer.writerow([
                    "Update ID", "Title", "Vendor", "Category", "Version", 
                    "Size", "Status", "Download URL", "Local Path"
                ])
                
                # Data rows
                for driver in self.driver_collection.drivers:
                    info = driver.driver_info
                    writer.writerow([
                        info.update_id,
                        info.title,
                        info.vendor,
                        info.category,
                        info.version,
                        info.size,
                        info.status,
                        str(info.download_url) if info.download_url else "",
                        str(driver.local_path) if driver.local_path else ""
                    ])
        
        else:
            raise ValueError(f"Unsupported export format: {format}")
    
    def get_resumable_operations(self) -> Dict[str, List[DriverMetadata]]:
        """Get operations that can be resumed."""
        return {
            "pending_downloads": self.get_pending_downloads(),
            "failed_downloads": [
                d for d in self.get_failed_drivers() 
                if d.driver_info.download_url is not None
            ],
            "incomplete_extractions": [
                d for d in self.driver_collection.drivers
                if d.driver_info.status == DriverStatus.DOWNLOADED
                and not d.extracted_files
            ]
        }