"""
Enterprise CLI for Windows Update Catalog driver harvesting.

Provides comprehensive command-line interface for enterprise operations.
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

from .cli_helpers import (
    apply_command_overrides,
    check_dry_run,
    format_resumable_summary,
    log_download_config,
    parse_and_log_summary,
    setup_progress_callback,
    validate_download_targets,
)
from .config.settings import EnterpriseSettings
from .constants.defaults import get_default_config, get_hardware_defaults
from .exceptions import ConfigurationError, EnterpriseHarvesterError
from .services.harvester_service import HarvesterService
from .services.registry_service import RegistryService


class EnterpriseCLI:
    """Main CLI class for enterprise driver harvesting."""

    def __init__(self):
        self.settings: EnterpriseSettings | None = None
        self.harvester: HarvesterService | None = None
        self.logger = self._setup_logging()

    def _setup_logging(self) -> logging.Logger:
        """Setup logging configuration."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        return logging.getLogger(__name__)

    def create_parser(self) -> argparse.ArgumentParser:
        """Create and configure argument parser."""
        parser = argparse.ArgumentParser(
            description="Enterprise Windows Update Catalog Driver Harvester",
            formatter_class=argparse.RawDescriptionHelpFormatter,
            epilog="""
Examples:
  # Exhaustive harvest with hex4 (default - 65,536 queries for complete coverage)
  %(prog)s harvest

  # Exhaustive harvest with hex3 shards (4,096 queries - faster but less thorough)
  %(prog)s harvest --shard-type hex3

  # Resume interrupted exhaustive harvest
  %(prog)s harvest --resume

  # Test exhaustive harvest with limited shards (without downloading)
  %(prog)s harvest --max-shards 10 --no-download

  # Targeted search mode (uses specific search terms)
  %(prog)s search --strategy comprehensive

  # Targeted search with custom configuration
  %(prog)s search --strategy targeted --config custom_config.json

  # Resume incomplete operations
  %(prog)s resume

  # Generate configuration template
  %(prog)s config --create-template ./enterprise_config.json

  # Validate configuration and dependencies
  %(prog)s validate --config enterprise_config.json

  # Export driver registry
  %(prog)s registry --export drivers.csv --format csv
            """
        )

        # Global options
        parser.add_argument(
            '--config', '-c',
            type=str,
            help='Path to configuration file (default: ./enterprise_config.json)'
        )
        parser.add_argument(
            '--verbose', '-v',
            action='count',
            default=0,
            help='Increase verbosity (use -v, -vv, or -vvv)'
        )
        parser.add_argument(
            '--quiet', '-q',
            action='store_true',
            help='Suppress non-error output'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without executing'
        )

        # Subcommands
        subparsers = parser.add_subparsers(dest='command', help='Available commands')

        # Harvest command
        harvest_parser = subparsers.add_parser(
            'harvest',
            help='Execute exhaustive driver harvesting operation (downloads ALL drivers)'
        )
        harvest_parser.add_argument(
            '--shard-type',
            choices=['hex3', 'hex4', 'smart'],
            default='hex4',  # Changed default to hex4 for more complete coverage
            help='Shard type for exhaustive harvest (hex3=4096 queries, hex4=65536 queries, default: hex4)'
        )
        harvest_parser.add_argument(
            '--resume',
            action='store_true',
            help='Resume from checkpoint if available'
        )
        harvest_parser.add_argument(
            '--max-shards',
            type=int,
            help='Maximum number of shards to process (for testing)'
        )
        harvest_parser.add_argument(
            '--no-download',
            action='store_true',
            help='Only discover drivers without downloading (default is to download)'
        )
        harvest_parser.add_argument(
            '--max-downloads',
            type=int,
            help='Maximum number of downloads'
        )

        # Search command (replaces old --quick mode)
        search_parser = subparsers.add_parser(
            'search',
            help='Execute targeted driver search using specific search terms'
        )
        search_parser.add_argument(
            '--strategy',
            choices=['comprehensive', 'targeted', 'legacy_focused', 'recent_only'],
            default='comprehensive',
            help='Search strategy to use (default: comprehensive)'
        )
        search_parser.add_argument(
            '--max-queries',
            type=int,
            help='Maximum number of search queries'
        )
        search_parser.add_argument(
            '--hardware-type',
            choices=['laptops', 'desktops', 'servers', 'workstations'],
            help='Hardware type for targeted search'
        )
        search_parser.add_argument(
            '--no-download',
            action='store_true',
            help='Only discover drivers without downloading (default is to download)'
        )
        search_parser.add_argument(
            '--max-downloads',
            type=int,
            help='Maximum number of downloads'
        )

        # Resume command
        resume_parser = subparsers.add_parser(
            'resume',
            help='Resume incomplete operations'
        )
        resume_parser.add_argument(
            '--force',
            action='store_true',
            help='Force resume even if registry indicates completion'
        )

        # Configuration command
        config_parser = subparsers.add_parser(
            'config',
            help='Configuration management'
        )
        config_parser.add_argument(
            '--create-template',
            type=str,
            metavar='PATH',
            help='Create configuration template at specified path'
        )
        config_parser.add_argument(
            '--validate',
            action='store_true',
            help='Validate existing configuration'
        )
        config_parser.add_argument(
            '--environment',
            choices=['development', 'production'],
            default='production',
            help='Environment for template generation'
        )

        # Registry command
        registry_parser = subparsers.add_parser(
            'registry',
            help='Registry operations'
        )
        registry_parser.add_argument(
            '--export',
            type=str,
            metavar='PATH',
            help='Export registry to file'
        )
        registry_parser.add_argument(
            '--format',
            choices=['json', 'csv'],
            default='json',
            help='Export format'
        )
        registry_parser.add_argument(
            '--summary',
            action='store_true',
            help='Show registry summary'
        )
        registry_parser.add_argument(
            '--cleanup',
            action='store_true',
            help='Clean up failed downloads and temporary files'
        )

        # Status command
        status_parser = subparsers.add_parser(
            'status',
            help='Show operation status'
        )
        status_parser.add_argument(
            '--detailed',
            action='store_true',
            help='Show detailed status information'
        )

        # Download command
        download_parser = subparsers.add_parser(
            'download',
            help='Download discovered drivers that are missing URLs'
        )
        download_parser.add_argument(
            '--limit',
            type=int,
            help='Limit number of drivers to process'
        )
        download_parser.add_argument(
            '--fetch-urls-only',
            action='store_true',
            help='Only fetch download URLs without downloading'
        )
        download_parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be downloaded without actually downloading'
        )

        # Validate command
        validate_parser = subparsers.add_parser(
            'validate',
            help='Validate configuration and dependencies'
        )
        validate_parser.add_argument(
            '--fix',
            action='store_true',
            help='Attempt to fix common issues'
        )

        return parser

    async def run(self, args: list[str] | None = None) -> int:
        """Main CLI entry point."""
        parser = self.create_parser()
        parsed_args = parser.parse_args(args)

        # Setup logging level
        if parsed_args.quiet:
            logging.getLogger().setLevel(logging.ERROR)
        elif parsed_args.verbose >= 3:
            logging.getLogger().setLevel(logging.DEBUG)
        elif parsed_args.verbose >= 2:
            logging.getLogger().setLevel(logging.INFO)
        elif parsed_args.verbose >= 1:
            logging.getLogger().setLevel(logging.WARNING)

        try:
            # Load configuration if not creating template
            if parsed_args.command != 'config' or not parsed_args.create_template:
                await self._load_configuration(parsed_args)

            # Execute command
            if parsed_args.command == 'harvest':
                return await self._handle_harvest(parsed_args)
            elif parsed_args.command == 'search':
                return await self._handle_search(parsed_args)
            elif parsed_args.command == 'resume':
                return await self._handle_resume(parsed_args)
            elif parsed_args.command == 'config':
                return await self._handle_config(parsed_args)
            elif parsed_args.command == 'registry':
                return await self._handle_registry(parsed_args)
            elif parsed_args.command == 'status':
                return await self._handle_status(parsed_args)
            elif parsed_args.command == 'validate':
                return await self._handle_validate(parsed_args)
            elif parsed_args.command == 'download':
                return await self._handle_download(parsed_args)
            else:
                parser.print_help()
                return 1

        except EnterpriseHarvesterError as e:
            self.logger.error(f"Operation failed: {e}")
            if parsed_args.verbose >= 2:
                self.logger.exception("Full error details:")
            return 1
        except KeyboardInterrupt:
            self.logger.info("Operation cancelled by user")
            return 130
        except Exception as e:
            self.logger.error(f"Unexpected error: {e}")
            if parsed_args.verbose >= 1:
                self.logger.exception("Full error details:")
            return 1

    async def _load_configuration(self, args: argparse.Namespace) -> None:
        """Load configuration from file or defaults."""
        config_path = args.config or "./enterprise_config.json"

        try:
            config_file = Path(config_path)
            if config_file.exists():
                self.settings = EnterpriseSettings.load_from_json(config_file)
                self.logger.info(f"Loaded configuration from {config_path}")
            else:
                # Create default configuration
                default_config = get_default_config("production")
                self.settings = EnterpriseSettings.model_validate(default_config)
                self.logger.warning("Configuration file not found, using defaults")

                # Optionally create default config file
                if not args.dry_run and not config_file.exists():
                    config_file.parent.mkdir(parents=True, exist_ok=True)
                    self.settings.save_to_json(config_file)
                    self.logger.info(f"Created default configuration at {config_path}")

            # Initialize harvester service
            self.harvester = HarvesterService(self.settings)

        except Exception as e:
            raise ConfigurationError(f"Failed to load configuration: {e}") from e

    async def _handle_harvest(self, args: argparse.Namespace) -> int:
        """Handle harvest command - exhaustive harvest only."""
        self.logger.info(f"Starting exhaustive harvest with {args.shard_type} shards...")

        # Show download configuration
        download_enabled = not args.no_download
        log_download_config(self.logger, download_enabled, self.settings.download.base_directory)

        if args.resume:
            self.logger.info("Resuming from checkpoint...")

        # Check dry-run mode
        if check_dry_run(args, self.logger, f"Would execute exhaustive harvest with {args.shard_type}"):
            return 0

        # Execute exhaustive harvest
        report = await self.harvester.execute_exhaustive_harvest(
            shard_type=args.shard_type,
            resume=args.resume,
            max_shards=args.max_shards,
            download_drivers=download_enabled
        )

        # Display summary
        parse_and_log_summary(report, self.logger, "Harvest")
        return 0

    async def _handle_search(self, args: argparse.Namespace) -> int:
        """Handle search command - targeted search with specific terms."""
        self.logger.info(f"Starting targeted search with {args.strategy} strategy...")

        # Show download configuration
        download_enabled = not args.no_download
        log_download_config(self.logger, download_enabled, self.settings.download.base_directory)

        # Apply command-line overrides
        apply_command_overrides(self.settings, args, self.logger)

        # Apply hardware-specific defaults
        if args.hardware_type:
            get_hardware_defaults(args.hardware_type)
            self.logger.info(f"Applying {args.hardware_type} hardware defaults")

        # Check dry-run mode
        if check_dry_run(args, self.logger, "Would execute targeted search"):
            return 0

        # Set up progress callback
        self.harvester.set_progress_callback(setup_progress_callback(self.logger))

        # Execute targeted search
        report = await self.harvester.execute_targeted_search(args.strategy)

        # Display summary
        parse_and_log_summary(report, self.logger, "Search")
        return 0

    async def _handle_resume(self, args: argparse.Namespace) -> int:
        """Handle resume command."""
        self.logger.info("Resuming incomplete operations...")

        # Check dry-run mode with resumable operations info
        if hasattr(args, 'dry_run') and args.dry_run:
            resumable = self.harvester.registry.get_resumable_operations()
            _, _, description = format_resumable_summary(resumable)
            if check_dry_run(args, self.logger, description):
                return 0

        # Set up progress callback
        self.harvester.set_progress_callback(setup_progress_callback(self.logger))

        # Execute resume
        await self.harvester.resume_operations()

        self.logger.info("Resume operation completed!")
        return 0

    async def _handle_config(self, args: argparse.Namespace) -> int:
        """Handle config command."""
        if args.create_template:
            # Create configuration template
            template_path = Path(args.create_template)
            default_config = get_default_config(args.environment)

            # Check dry-run mode
            if check_dry_run(args, self.logger, f"Would create config template at {template_path}"):
                return 0

            template_path.parent.mkdir(parents=True, exist_ok=True)

            with open(template_path, 'w', encoding='utf-8') as f:
                json.dump(default_config, f, indent=2, ensure_ascii=False)

            self.logger.info(f"Configuration template created at {template_path}")
            return 0

        elif args.validate:
            # Validate configuration
            if not self.settings:
                self.logger.error("No configuration loaded to validate")
                return 1

            validation = await self.harvester.validate_configuration()

            if validation["valid"]:
                self.logger.info("Configuration is valid")

                # Show dependency status
                deps = validation["dependencies"]
                self.logger.info(f"Dependencies: 7z={deps['7z']}, expand={deps['expand']}, network={deps['network']}")

                if validation["warnings"]:
                    for warning in validation["warnings"]:
                        self.logger.warning(warning)

                return 0
            else:
                self.logger.error("Configuration validation failed:")
                for error in validation["errors"]:
                    self.logger.error(f"  - {error}")
                return 1

        else:
            self.logger.error("Config command requires --create-template or --validate")
            return 1

    async def _handle_registry(self, args: argparse.Namespace) -> int:
        """Handle registry command."""
        registry = RegistryService(self.settings)

        if args.export:
            # Export registry
            export_path = Path(args.export)

            if args.dry_run:
                self.logger.info(f"DRY RUN: Would export registry to {export_path} in {args.format} format")
                return 0

            registry.export_collection(export_path, args.format)
            self.logger.info(f"Registry exported to {export_path}")
            return 0

        elif args.summary:
            # Show registry summary
            summary = registry.get_collection_summary()

            print("\nDriver Registry Summary:")
            print(f"  Total Drivers: {summary['total_drivers']}")
            print(f"  Vendors: {summary['vendors']}")
            print(f"  Categories: {summary['categories']}")
            print(f"  Total Size: {summary['total_size_mb']:.1f} MB")
            print(f"  Last Updated: {summary['last_updated']}")

            print("\nStatus Breakdown:")
            for status, count in summary['by_status'].items():
                print(f"  {status}: {count}")

            return 0

        elif args.cleanup:
            # Cleanup registry
            if args.dry_run:
                self.logger.info("DRY RUN: Would cleanup failed downloads")
                return 0

            cleaned = registry.cleanup_failed_downloads()
            self.logger.info(f"Cleaned up {cleaned} failed downloads")
            return 0

        else:
            self.logger.error("Registry command requires --export, --summary, or --cleanup")
            return 1

    async def _handle_status(self, args: argparse.Namespace) -> int:
        """Handle status command."""
        status = self.harvester.get_operation_status()

        print("\nOperation Status:")
        if status["operation_start"]:
            print(f"  Started: {status['operation_start']}")
        print(f"  Current Time: {status['current_time']}")

        registry_summary = status["registry_summary"]
        print("\nRegistry Status:")
        print(f"  Total Drivers: {registry_summary['total_drivers']}")
        print(f"  Vendors: {registry_summary['vendors']}")
        print(f"  Categories: {registry_summary['categories']}")

        if args.detailed:
            print("\nDetailed Status:")
            print(f"  By Status: {registry_summary['by_status']}")

            if status.get("current_search_batch"):
                batch = status["current_search_batch"]
                print(f"  Current Search: {batch['batch_id']} ({batch['progress']:.1f}%)")

            if status.get("current_download_batch"):
                batch = status["current_download_batch"]
                print(f"  Current Download: {batch['batch_id']} ({batch['progress']:.1f}%)")

        return 0

    async def _handle_validate(self, args: argparse.Namespace) -> int:
        """Handle validate command."""
        validation = await self.harvester.validate_configuration()

        print("\nValidation Results:")
        print(f"  Valid: {'✓' if validation['valid'] else '✗'}")

        print("\nDependencies:")
        for dep, available in validation["dependencies"].items():
            print(f"  {dep}: {'✓' if available else '✗'}")

        if validation["errors"]:
            print("\nErrors:")
            for error in validation["errors"]:
                print(f"  - {error}")

        if validation["warnings"]:
            print("\nWarnings:")
            for warning in validation["warnings"]:
                print(f"  - {warning}")

        if args.fix and validation["errors"]:
            self.logger.info("Fix option not yet implemented")

        return 0 if validation["valid"] else 1

    async def _handle_download(self, args: argparse.Namespace) -> int:
        """Handle download command to fetch URLs and download discovered drivers."""
        # Validate and prepare download targets
        drivers_without_urls, drivers_with_urls = validate_download_targets(
            self.harvester.registry, args, self.logger
        )

        # Check dry-run mode
        if check_dry_run(args, self.logger,
                       f"Would fetch URLs for {len(drivers_without_urls)} drivers and "
                       f"download {len(drivers_with_urls)} drivers"):
            return 0

        # Skip URL fetching for now - we already have URLs from the harvest!
        if drivers_without_urls and args.fetch_urls_only:
            self.logger.info(f"Skipping {len(drivers_without_urls)} drivers without URLs (use harvest to get URLs)")
            self.logger.info("The harvest command already fetches URLs during search!")

        # Download drivers if not fetch-only mode
        if not args.fetch_urls_only and drivers_with_urls:
            self.logger.info(f"Starting download of {len(drivers_with_urls)} drivers...")

            # Download the specific drivers we identified (not scanning for new ones)
            # _download_drivers() handles the already-discovered drivers with URLs
            download_batches = await self.harvester._download_drivers(drivers_with_urls, batch_num=1)

            # Show download statistics
            if download_batches:
                success_count = len([r for r in download_batches.results if r.is_successful()])
                self.logger.info(f"Downloaded {success_count}/{len(drivers_with_urls)} drivers successfully")

            self.logger.info(f"Download complete. Check {self.settings.download.base_directory} for files.")

        return 0


async def main(args: list[str] | None = None) -> int:
    """Main CLI entry point."""
    cli = EnterpriseCLI()
    return await cli.run(args)


def cli_main():
    """Synchronous entry point for setuptools."""
    return asyncio.run(main())


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
