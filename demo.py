#!/usr/bin/env python
"""
Quick demo of Windows Update Catalog Downloader functionality.

Shows how to search for drivers and extract download URLs.
"""

import asyncio
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from windows_update_catalog_downloader.enterprise.services.playwright_search_service import PlaywrightSearchService
from windows_update_catalog_downloader.enterprise.config.settings import EnterpriseSettings
from windows_update_catalog_downloader.enterprise.constants.defaults import get_default_config


async def demo():
    """Run a simple demo of the driver search functionality."""
    print("🚀 Windows Update Catalog Downloader Demo")
    print("=" * 50)
    print()
    
    # Setup configuration
    config = get_default_config("development")
    settings = EnterpriseSettings.model_validate(config)
    
    print("📍 Searching for Intel USB drivers...")
    
    try:
        async with PlaywrightSearchService(settings) as service:
            # Search for drivers
            drivers = await service._search_catalog_browser("Intel USB")
            
            if drivers:
                print(f"✅ Found {len(drivers)} drivers\n")
                
                # Show first 3 drivers
                for i, driver in enumerate(drivers[:3], 1):
                    print(f"{i}. {driver.title}")
                    print(f"   Vendor: {driver.vendor}")
                    print(f"   Category: {driver.category}")
                    print(f"   Size: {driver.size}")
                    print(f"   Update ID: {driver.update_id}")
                    print()
                
                # Try to get download URL for first driver
                print("📍 Getting download URL for first driver...")
                first_driver = drivers[0]
                download_url = await service._get_download_url(first_driver.update_id)
                
                if download_url:
                    print(f"✅ Download URL: {download_url[:80]}...")
                    print()
                    print("💡 You can download this driver with:")
                    print(f"   wget '{download_url}' -O driver.cab")
                    print("   7z x driver.cab -oextracted/")
                    print("   ls extracted/*.sys")
                else:
                    print("⚠️  Could not extract download URL (may require manual intervention)")
            else:
                print("❌ No drivers found")
                
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    
    print()
    print("✅ Demo complete!")
    print()
    print("To use the full CLI, run:")
    print("  PYTHONPATH=src python -m windows_update_catalog_downloader --help")
    
    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(demo())
    sys.exit(exit_code)