"""
Helper functions for CLI handlers to reduce code duplication.

Provides reusable methods for common CLI operations like dry-run checks,
progress callbacks, configuration logging, and summary parsing.
"""

import argparse
import logging
from collections.abc import Callable
from typing import Any


def check_dry_run(args: argparse.Namespace, logger: logging.Logger, action_description: str) -> bool:
    """
    Check if dry-run mode is enabled and log the action that would be taken.

    Args:
        args: Parsed command-line arguments
        logger: Logger instance for output
        action_description: Description of what would be done

    Returns:
        True if dry-run mode is enabled, False otherwise
    """
    if hasattr(args, 'dry_run') and args.dry_run:
        logger.info(f"DRY RUN: {action_description}")
        return True
    return False


def setup_progress_callback(logger: logging.Logger) -> Callable[[str], None]:
    """
    Create a progress callback function for the harvester service.

    Args:
        logger: Logger instance for output

    Returns:
        Progress callback function
    """
    def progress_callback(message: str):
        logger.info(message)

    return progress_callback


def log_download_config(
    logger: logging.Logger,
    download_enabled: bool,
    download_directory: str
) -> None:
    """
    Log download configuration details.

    Args:
        logger: Logger instance for output
        download_enabled: Whether downloads are enabled
        download_directory: Path to download directory
    """
    logger.info(f"Download enabled: {download_enabled}")
    logger.info(f"Download directory: {download_directory}")


def parse_and_log_summary(
    report: Any,
    logger: logging.Logger,
    operation_name: str = "Operation"
) -> None:
    """
    Parse and log operation summary from various report formats.

    Args:
        report: Report object with summary data
        logger: Logger instance for output
        operation_name: Name of the operation for logging
    """
    # Extract summary from different report formats
    if hasattr(report, 'get_executive_summary'):
        summary = report.get_executive_summary()
    elif hasattr(report, 'summary'):
        summary = report.summary
    else:
        logger.warning(f"{operation_name} completed but no summary available")
        return

    if not isinstance(summary, dict):
        logger.warning(f"{operation_name} completed but summary format unexpected")
        return

    logger.info(f"{operation_name} completed successfully!")

    # Handle different summary formats
    if 'successful_downloads' in summary:
        # Download/harvest report format
        total = summary.get('total_drivers', 0)
        successful = summary.get('successful_downloads', 0)
        logger.info(f"Results: {successful}/{total} drivers downloaded")

        if 'storage_used_gb' in summary:
            logger.info(f"Storage used: {summary['storage_used_gb']:.1f} GB")

    elif 'shards_completed' in summary:
        # Exhaustive harvest format
        completed = summary.get('shards_completed', 'N/A')
        total = summary.get('shards_total', 'N/A')
        logger.info(f"Shards completed: {completed}/{total}")
        logger.info(f"Drivers found: {summary.get('drivers_found', 0)}")
        logger.info(f"Unique drivers: {summary.get('unique_drivers', 0)}")

        if 'completion_percentage' in summary:
            logger.info(f"Completion: {summary['completion_percentage']:.1f}%")

    elif 'total_drivers' in summary:
        # Search report format
        logger.info(f"Drivers discovered: {summary.get('total_drivers', 0)}")

        if 'successful_downloads' in summary:
            logger.info(f"Drivers downloaded: {summary.get('successful_downloads', 0)}")

    # Common fields
    if 'duration_hours' in summary:
        logger.info(f"Duration: {summary['duration_hours']:.1f} hours")


def apply_command_overrides(
    settings: Any,
    args: argparse.Namespace,
    logger: logging.Logger
) -> None:
    """
    Apply command-line argument overrides to settings.

    Args:
        settings: EnterpriseSettings instance to modify
        args: Parsed command-line arguments
        logger: Logger instance for output
    """
    modified = False

    # Apply search overrides
    if hasattr(args, 'max_queries') and args.max_queries:
        settings.search.max_queries_per_batch = args.max_queries
        logger.debug(f"Overriding max_queries_per_batch to {args.max_queries}")
        modified = True

    # Apply download overrides
    if hasattr(args, 'max_downloads') and args.max_downloads:
        settings.download.batch_size = args.max_downloads
        logger.debug(f"Overriding download batch_size to {args.max_downloads}")
        modified = True

    # Apply concurrent download overrides
    if hasattr(args, 'concurrent') and args.concurrent:
        settings.harvesting.max_concurrent = args.concurrent
        logger.debug(f"Overriding max_concurrent to {args.concurrent}")
        modified = True

    if modified:
        logger.info("Applied command-line configuration overrides")


def format_resumable_summary(resumable_ops: dict[str, list]) -> tuple[int, int, str]:
    """
    Format resumable operations summary for logging.

    Args:
        resumable_ops: Dictionary of resumable operations

    Returns:
        Tuple of (pending_count, failed_count, description_string)
    """
    pending = len(resumable_ops.get("pending_downloads", []))
    failed = len(resumable_ops.get("failed_downloads", []))
    incomplete = len(resumable_ops.get("incomplete_extractions", []))

    parts = []
    if pending > 0:
        parts.append(f"{pending} pending")
    if failed > 0:
        parts.append(f"{failed} failed")
    if incomplete > 0:
        parts.append(f"{incomplete} incomplete extractions")

    description = " and ".join(parts) if parts else "no operations"

    return pending, failed, f"Would resume {description}"


def validate_download_targets(
    registry: Any,
    args: argparse.Namespace,
    logger: logging.Logger
) -> tuple[list, list]:
    """
    Validate and prepare download targets from registry.

    Args:
        registry: Registry service instance
        args: Parsed command-line arguments
        logger: Logger instance for output

    Returns:
        Tuple of (drivers_without_urls, drivers_with_urls)
    """
    from .models.driver import DriverStatus

    # Get drivers in discovered state
    drivers_without_urls = [
        driver for driver in registry.driver_collection.drivers
        if driver.driver_info.status == DriverStatus.DISCOVERED
        and driver.driver_info.download_url is None
    ]

    drivers_with_urls = [
        driver for driver in registry.driver_collection.drivers
        if driver.driver_info.status == DriverStatus.DISCOVERED
        and driver.driver_info.download_url is not None
    ]

    logger.info(f"Found {len(drivers_without_urls)} drivers without download URLs")
    logger.info(f"Found {len(drivers_with_urls)} drivers ready to download")

    # Apply limit if specified
    if hasattr(args, 'limit') and args.limit:
        drivers_without_urls = drivers_without_urls[:args.limit]
        drivers_with_urls = drivers_with_urls[:args.limit]
        logger.info(f"Limited to {args.limit} drivers per category")

    return drivers_without_urls, drivers_with_urls
