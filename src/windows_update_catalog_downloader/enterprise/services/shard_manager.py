"""
Shard-based exhaustive harvesting manager.

Manages the generation, tracking, and persistence of search shards
for complete catalog enumeration using substring matching.
"""

import itertools
import json
import random
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TaskProgressColumn,
    TextColumn,
    TimeElapsedColumn,
    TimeRemainingColumn,
)
from rich.table import Table

from ..models.driver import DriverStatus


@dataclass
class Shard:
    """Represents a search shard (substring pattern)."""
    pattern: str
    index: int
    total: int
    status: str = "pending"  # pending, in_progress, completed, failed
    attempts: int = 0
    drivers_found: int = 0
    started_at: str | None = None
    completed_at: str | None = None
    error_message: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "Shard":
        return cls(**data)


class ShardManager:
    """Manages shard-based exhaustive catalog harvesting."""

    def __init__(
        self,
        checkpoint_path: Path = Path("./harvest_checkpoint.json"),
        shard_type: str = "hex3",
        rate_limit_seconds: float = 2.0,
        max_retries: int = 3
    ):
        self.checkpoint_path = checkpoint_path
        self.shard_type = shard_type
        self.rate_limit_seconds = rate_limit_seconds
        self.max_retries = max_retries

        self.shards: list[Shard] = []
        self.current_shard_index: int = 0
        self.total_drivers_found: int = 0
        self.start_time: datetime | None = None
        self.console = Console()

        # Statistics
        self.stats = {
            "queries_completed": 0,
            "queries_failed": 0,
            "total_drivers": 0,
            "unique_drivers": set(),
            "errors": [],
            "rate_limited_count": 0,
            "last_query_time": None,
            "queries_per_second": 0.0
        }

    def generate_shards(self) -> list[Shard]:
        """Generate all shards based on strategy."""
        shards = []

        if self.shard_type == "hex3":
            # 3-character hex patterns (000-fff)
            hex_chars = '0123456789abcdef'
            patterns = [''.join(p) for p in itertools.product(hex_chars, repeat=3)]
            total = len(patterns)

            for idx, pattern in enumerate(patterns):
                shards.append(Shard(
                    pattern=pattern,
                    index=idx,
                    total=total
                ))

        elif self.shard_type == "hex4":
            # 4-character hex patterns (0000-ffff)
            hex_chars = '0123456789abcdef'
            patterns = [''.join(p) for p in itertools.product(hex_chars, repeat=4)]
            total = len(patterns)

            for idx, pattern in enumerate(patterns):
                shards.append(Shard(
                    pattern=pattern,
                    index=idx,
                    total=total
                ))

        elif self.shard_type == "smart":
            # Smart combination of patterns
            patterns = []

            # Recent years
            for year in range(2020, 2026):
                patterns.append(str(year))

            # Common KB prefixes
            for prefix in range(400, 600, 10):
                patterns.append(f"KB{prefix}")

            # Common version patterns
            for major in range(10, 40, 5):
                patterns.append(f"{major}.0")

            # 2-char hex for broader coverage
            hex_chars = '0123456789abcdef'
            for p in itertools.product(hex_chars, repeat=2):
                patterns.append(''.join(p))

            total = len(patterns)
            for idx, pattern in enumerate(patterns):
                shards.append(Shard(
                    pattern=pattern,
                    index=idx,
                    total=total
                ))

        else:
            raise ValueError(f"Unknown shard type: {self.shard_type}")

        return shards

    def save_checkpoint(self):
        """Save current progress to checkpoint file."""
        checkpoint = {
            "shard_type": self.shard_type,
            "current_index": self.current_shard_index,
            "total_drivers": self.total_drivers_found,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "stats": {
                **self.stats,
                "unique_drivers": list(self.stats["unique_drivers"])
            },
            "shards": [shard.to_dict() for shard in self.shards]
        }

        with open(self.checkpoint_path, 'w') as f:
            json.dump(checkpoint, f, indent=2)

    def load_checkpoint(self) -> bool:
        """Load progress from checkpoint file."""
        if not self.checkpoint_path.exists():
            return False

        try:
            with open(self.checkpoint_path) as f:
                checkpoint = json.load(f)

            self.shard_type = checkpoint["shard_type"]
            self.current_shard_index = checkpoint["current_index"]
            self.total_drivers_found = checkpoint["total_drivers"]

            if checkpoint["start_time"]:
                self.start_time = datetime.fromisoformat(checkpoint["start_time"])

            # Restore stats
            self.stats = checkpoint["stats"]
            self.stats["unique_drivers"] = set(self.stats["unique_drivers"])

            # Restore shards
            self.shards = [Shard.from_dict(s) for s in checkpoint["shards"]]

            return True

        except Exception as e:
            self.console.print(f"[red]Failed to load checkpoint: {e}[/red]")
            return False

    def get_next_shard(self) -> Shard | None:
        """Get the next shard to process."""
        # Find first incomplete shard
        for shard in self.shards:
            if shard.status in ["pending", "failed"]:
                if shard.status == "failed" and shard.attempts >= self.max_retries:
                    continue
                return shard

        return None

    def update_shard(self, shard: Shard, status: str, drivers_found: int = 0, error: str | None = None):
        """Update shard status and statistics."""
        shard.status = status
        shard.attempts += 1

        if status == "in_progress":
            shard.started_at = datetime.now().isoformat()

        elif status == "completed":
            shard.completed_at = datetime.now().isoformat()
            shard.drivers_found = drivers_found
            self.total_drivers_found += drivers_found
            self.stats["queries_completed"] += 1

        elif status == "failed":
            shard.error_message = error
            self.stats["queries_failed"] += 1
            self.stats["errors"].append({
                "shard": shard.pattern,
                "error": error,
                "timestamp": datetime.now().isoformat()
            })

    def calculate_progress(self) -> dict[str, Any]:
        """Calculate harvest progress and statistics."""
        completed = sum(1 for s in self.shards if s.status == "completed")
        total = len(self.shards)

        if completed == 0:
            eta = "calculating..."
            rate = 0.0
        else:
            elapsed = (datetime.now() - self.start_time).total_seconds()
            rate = completed / elapsed if elapsed > 0 else 0
            remaining = total - completed
            eta_seconds = remaining / rate if rate > 0 else 0
            eta = str(timedelta(seconds=int(eta_seconds)))

        return {
            "completed": completed,
            "total": total,
            "percentage": (completed / total * 100) if total > 0 else 0,
            "eta": eta,
            "rate": rate,
            "drivers_found": self.total_drivers_found,
            "unique_drivers": len(self.stats["unique_drivers"]),
            "elapsed": str(datetime.now() - self.start_time) if self.start_time else "0:00:00"
        }

    def apply_rate_limit(self, with_jitter: bool = True):
        """Apply rate limiting with optional jitter."""
        base_delay = self.rate_limit_seconds

        if with_jitter:
            # Add 0-20% random jitter
            jitter = random.uniform(0, base_delay * 0.2)
            delay = base_delay + jitter
        else:
            delay = base_delay

        time.sleep(delay)

    def apply_backoff(self, attempt: int):
        """Apply exponential backoff for retries."""
        delay = min(2 ** attempt, 60)  # Cap at 60 seconds
        jitter = random.uniform(0, delay * 0.1)
        time.sleep(delay + jitter)

    def create_progress_display(self) -> Progress:
        """Create rich progress display."""
        return Progress(
            SpinnerColumn(),
            TextColumn("[bold blue]Harvesting"),
            BarColumn(),
            MofNCompleteColumn(),
            TaskProgressColumn(),
            TimeElapsedColumn(),
            TextColumn("•"),
            TimeRemainingColumn(),
            TextColumn("•"),
            TextColumn("[green]{task.fields[drivers]} drivers"),
            console=self.console,
            refresh_per_second=2
        )

    def create_stats_table(self) -> Table:
        """Create statistics table for display."""
        progress = self.calculate_progress()

        table = Table(title="Harvest Statistics", show_header=False)
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Shard Type", self.shard_type)
        table.add_row("Progress", f"{progress['completed']}/{progress['total']} ({progress['percentage']:.1f}%)")
        table.add_row("Drivers Found", f"{progress['drivers_found']:,}")
        table.add_row("Unique Drivers", f"{progress['unique_drivers']:,}")
        table.add_row("Query Rate", f"{progress['rate']:.2f} shards/sec")
        table.add_row("Elapsed Time", progress['elapsed'])
        table.add_row("ETA", progress['eta'])

        if self.stats['rate_limited_count'] > 0:
            table.add_row("Rate Limited", f"{self.stats['rate_limited_count']} times")

        if self.stats['queries_failed'] > 0:
            table.add_row("Failed Queries", f"{self.stats['queries_failed']}")

        return table

    def initialize_harvest(self, resume: bool = False) -> bool:
        """Initialize harvest, optionally resuming from checkpoint."""
        if resume and self.load_checkpoint():
            self.console.print("[green]✓[/green] Resuming from checkpoint")
            self.console.print(f"  Continuing from shard {self.current_shard_index}/{len(self.shards)}")
            self.console.print(f"  Drivers found so far: {self.total_drivers_found}")
            return True

        else:
            self.console.print("[blue]Starting fresh harvest[/blue]")
            self.shards = self.generate_shards()
            self.start_time = datetime.now()
            self.console.print(f"  Generated {len(self.shards)} shards")
            self.console.print(f"  Shard type: {self.shard_type}")
            self.console.print(f"  Rate limit: {self.rate_limit_seconds}s between queries")

            # Save initial checkpoint
            self.save_checkpoint()
            return True

    def should_checkpoint(self, shard_index: int) -> bool:
        """Determine if we should save a checkpoint."""
        # Checkpoint every 10 shards or 5 minutes
        if shard_index % 10 == 0:
            return True

        if self.stats["last_query_time"]:
            elapsed = (datetime.now() - datetime.fromisoformat(self.stats["last_query_time"])).seconds
            if elapsed >= 300:  # 5 minutes
                return True

        return False


class ExhaustiveHarvester:
    """Orchestrates exhaustive catalog harvesting using shards."""

    def __init__(
        self,
        shard_manager: ShardManager,
        search_service,  # PlaywrightSearchService
        registry_service,  # RegistryService
        download_service = None  # Optional DownloadService
    ):
        self.shard_manager = shard_manager
        self.search_service = search_service
        self.registry_service = registry_service
        self.download_service = download_service
        self.console = Console()

    async def harvest(self, download: bool = True, max_shards: int | None = None):
        """Execute exhaustive harvest."""
        # Create progress display
        with self.shard_manager.create_progress_display() as progress:

            # Add main task
            total_shards = len(self.shard_manager.shards)
            if max_shards:
                total_shards = min(total_shards, max_shards)

            task = progress.add_task(
                "Harvesting catalog",
                total=total_shards,
                drivers=0
            )

            processed = 0

            # Process each shard
            while True:
                shard = self.shard_manager.get_next_shard()

                if not shard:
                    break

                if max_shards and processed >= max_shards:
                    break

                # Update progress
                progress.update(
                    task,
                    description=f"[cyan]Shard {shard.pattern}[/cyan]"
                )

                # Mark as in progress
                self.shard_manager.update_shard(shard, "in_progress")

                try:
                    # Execute search directly using browser search
                    drivers = await self.search_service._search_catalog_browser(shard.pattern)

                    # Create SearchResult for registry
                    from ..models.search import SearchQuery, SearchResult, SearchType

                    # Create the search query object
                    query = SearchQuery(
                        query_string=shard.pattern,
                        search_type=SearchType.GENERIC
                    )

                    # Create a single SearchResult with all drivers
                    result = SearchResult(
                        query=query,
                        drivers=drivers,
                        total_results=len(drivers),
                        driver_results=len(drivers)
                    )

                    # Add to registry (it handles deduplication)
                    self.registry_service.add_search_results([result])

                    # Download drivers if download service is available
                    # Check for ANY drivers with URLs, not just new ones
                    if download and self.download_service and len(drivers) > 0:
                        # Get drivers that have URLs but aren't downloaded yet
                        # Use O(1) hash index for fast lookups
                        drivers_to_download = []
                        for driver_info in drivers:
                            if driver_info.download_url is not None:
                                # Use O(1) index lookup - driver should now be in registry after add_search_results
                                registry_driver = self.registry_service.driver_index.get(driver_info.driver_hash)
                                if registry_driver:
                                    # Check if not already downloaded
                                    if registry_driver.driver_info.status != DriverStatus.DOWNLOADED:
                                        drivers_to_download.append(registry_driver)
                                    else:
                                        self.console.print(f"[dim]Skipping already downloaded: {driver_info.title[:50]}[/dim]")

                        if drivers_to_download:
                            self.console.print(f"[green]📦 Downloading {len(drivers_to_download)} drivers from this shard...[/green]")
                            # Create download requests
                            from pathlib import Path

                            from ..models.download import DownloadRequest

                            for driver_meta in drivers_to_download:
                                try:
                                    request = DownloadRequest(
                                        driver_info=driver_meta.driver_info,
                                        download_directory=Path(self.download_service.settings.download.base_directory),
                                        extract_cab=self.download_service.settings.download.extract_cab_files,
                                        verify_download=self.download_service.settings.download.verify_downloads,
                                        overwrite_existing=False,
                                        request_id=f"req_{driver_meta.driver_info.driver_hash}"
                                    )

                                    # Download immediately
                                    result = await self.download_service.download_driver(request)

                                    # Update registry with download result
                                    if result.is_successful():
                                        driver_meta.driver_info.status = DriverStatus.DOWNLOADED
                                        self.registry_service.save_registry()

                                except Exception as e:
                                    self.console.print(f"[yellow]Download failed for {driver_meta.driver_info.title[:50]}: {e}[/yellow]")

                    # Track unique drivers
                    for driver_info in drivers:
                        self.shard_manager.stats["unique_drivers"].add(driver_info.driver_hash)

                    # Update shard status
                    self.shard_manager.update_shard(shard, "completed", len(drivers))

                    # Update progress
                    progress.update(
                        task,
                        advance=1,
                        drivers=self.shard_manager.total_drivers_found
                    )

                    # Apply rate limit
                    self.shard_manager.apply_rate_limit()

                    # Checkpoint periodically
                    if self.shard_manager.should_checkpoint(processed):
                        self.shard_manager.save_checkpoint()

                    processed += 1

                except Exception as e:
                    # Handle errors
                    self.shard_manager.update_shard(shard, "failed", error=str(e))

                    # Apply backoff for retry
                    if shard.attempts < self.shard_manager.max_retries:
                        self.shard_manager.apply_backoff(shard.attempts)

                    # Log error
                    self.console.print(f"[red]Error on shard {shard.pattern}: {e}[/red]")

            # Final checkpoint
            self.shard_manager.save_checkpoint()

            # Show final statistics
            self.console.print("\n[green]✓[/green] Harvest complete!")
            self.console.print(self.shard_manager.create_stats_table())
