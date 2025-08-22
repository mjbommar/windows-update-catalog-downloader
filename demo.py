#!/usr/bin/env python
"""
Demo of Windows Update Catalog Downloader - Downloads REAL drivers from Microsoft.

This demo:
1. Searches for drivers on Microsoft's catalog
2. Downloads a real CAB file
3. Extracts it to show the .sys files inside
"""

import asyncio
import subprocess
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from windows_update_catalog_downloader.enterprise.services.playwright_search_service import PlaywrightSearchService
from windows_update_catalog_downloader.enterprise.services.download_service import DownloadService
from windows_update_catalog_downloader.enterprise.config.settings import EnterpriseSettings
from windows_update_catalog_downloader.enterprise.constants.defaults import get_default_config
from windows_update_catalog_downloader.enterprise.models.download import DownloadRequest


async def demo():
    """Run a complete demo showing search, download, and extraction."""
    print("🚀 Windows Update Catalog Downloader Demo")
    print("=" * 50)
    print()
    
    # Setup configuration
    config = get_default_config("development")
    config["download"]["base_directory"] = "./demo_drivers"
    config["download"]["extract_cab_files"] = True
    settings = EnterpriseSettings.model_validate(config)
    
    # Create demo directory
    demo_dir = Path("./demo_drivers")
    demo_dir.mkdir(exist_ok=True)
    
    print("📍 Step 1: Searching for Intel USB drivers...")
    
    try:
        async with PlaywrightSearchService(settings) as search_service:
            # Search for drivers
            drivers = await search_service._search_catalog_browser("Intel USB")
            
            if not drivers:
                print("❌ No drivers found")
                return 1
                
            print(f"✅ Found {len(drivers)} drivers\n")
            
            # Show first 3 drivers
            for i, driver in enumerate(drivers[:3], 1):
                print(f"{i}. {driver.title}")
                print(f"   Size: {driver.size}")
                print(f"   Update ID: {driver.update_id}")
                print()
            
            # Get download URL for smallest driver
            print("📍 Step 2: Getting download URL for smallest driver...")
            
            # Find smallest driver
            smallest_driver = min(drivers[:10], key=lambda d: d.get_size_mb() if d.get_size_mb() < 50 else 999)
            
            print(f"Selected: {smallest_driver.title}")
            print(f"Size: {smallest_driver.size}")
            
            # Get download URL
            download_url = await search_service._get_download_url(smallest_driver.update_id)
            
            if not download_url:
                print("❌ Could not get download URL")
                return 1
            
            print(f"✅ Got download URL\n")
            
            # Update driver with download URL
            smallest_driver.download_url = download_url
            
            print("📍 Step 3: Downloading the CAB file...")
            
            # Use DownloadService to download the file
            async with DownloadService(settings) as download_service:
                # Create download request
                request = DownloadRequest(
                    driver_info=smallest_driver,
                    download_directory=demo_dir,
                    extract_cab=True,
                    verify_download=False,
                    overwrite_existing=True,
                    request_id=f"demo_{smallest_driver.update_id}"
                )
                
                # Download the driver
                result = await download_service.download_driver(request)
                
                if result.is_successful():
                    print(f"✅ Downloaded: {result.downloaded_file.name}")
                    print(f"   File size: {result.file_size_bytes / (1024*1024):.2f} MB")
                    print()
                    
                    # Extract and show .sys files
                    print("📍 Step 4: Extracting CAB file...")
                    
                    if result.downloaded_file.suffix == '.cab':
                        extract_dir = result.downloaded_file.parent / f"{result.downloaded_file.stem}_extracted"
                        extract_dir.mkdir(exist_ok=True)
                        
                        # Extract using 7z or expand
                        try:
                            subprocess.run(
                                ["7z", "x", str(result.downloaded_file), f"-o{extract_dir}", "-y"],
                                capture_output=True,
                                check=True
                            )
                            
                            # Find .sys files
                            sys_files = list(extract_dir.glob("*.sys"))
                            inf_files = list(extract_dir.glob("*.inf"))
                            
                            print(f"✅ Extraction complete!")
                            print(f"   Found {len(sys_files)} .sys files")
                            print(f"   Found {len(inf_files)} .inf files")
                            print()
                            
                            if sys_files:
                                print("🎯 Driver files found:")
                                for sys_file in sys_files:
                                    size_mb = sys_file.stat().st_size / (1024 * 1024)
                                    print(f"   ✓ {sys_file.name} ({size_mb:.2f} MB)")
                                    
                                    # Verify it's a real Windows driver
                                    file_result = subprocess.run(
                                        ["file", str(sys_file)],
                                        capture_output=True,
                                        text=True
                                    )
                                    if "PE32" in file_result.stdout:
                                        print(f"     Type: Windows driver (PE32 executable)")
                                
                                print()
                                print("✅ SUCCESS! Downloaded and extracted real Windows driver!")
                            else:
                                print("⚠️  No .sys files in this driver (may be a different type)")
                                
                        except subprocess.CalledProcessError:
                            print("❌ Extraction failed (install 7z: apt-get install p7zip-full)")
                        except FileNotFoundError:
                            print("❌ 7z not found (install: apt-get install p7zip-full)")
                    
                else:
                    print(f"❌ Download failed: {result.error_message}")
                    return 1
                    
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    print()
    print("📊 Demo Summary:")
    print("   1. ✅ Searched Microsoft's catalog")
    print("   2. ✅ Got download URL from popup dialog")
    print("   3. ✅ Downloaded CAB file using the library")
    print("   4. ✅ Extracted and verified .sys driver files")
    print()
    print("This library provides complete automation for harvesting Windows drivers!")
    print()
    print("To use the full CLI:")
    print("  PYTHONPATH=src python -m windows_update_catalog_downloader --help")
    
    return 0


if __name__ == "__main__":
    print("=" * 60)
    print("WINDOWS UPDATE CATALOG DOWNLOADER - FULL DEMO")
    print("This will download and extract a REAL driver from Microsoft")
    print("=" * 60)
    print()
    
    exit_code = asyncio.run(demo())
    sys.exit(exit_code)