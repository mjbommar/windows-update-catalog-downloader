"""
Download service for driver files.

Handles downloading CAB/MSU files, extraction, and file organization.
"""

import asyncio
import hashlib
import shutil
from asyncio import subprocess
from pathlib import Path
from typing import Any

import aiofiles
import httpx

from ..config.settings import EnterpriseSettings
from ..models.download import DownloadBatch, DownloadRequest, DownloadResult, DownloadStatus
from ..models.driver import DriverInfo, DriverType


class DownloadService:
    """Service for downloading and extracting driver files."""

    def __init__(self, settings: EnterpriseSettings):
        self.settings = settings
        self.session: httpx.AsyncClient | None = None
        self._download_semaphore = asyncio.Semaphore(settings.download.max_concurrent)

        # Ensure download directory exists
        self.base_download_dir = Path(settings.download.base_directory)
        self.base_download_dir.mkdir(parents=True, exist_ok=True)

    async def __aenter__(self):
        """Async context manager entry."""
        timeout = httpx.Timeout(
            connect=30.0,
            read=self.settings.download.timeout_seconds,
            write=30.0,
            pool=30.0
        )

        self.session = httpx.AsyncClient(
            timeout=timeout,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            },
            follow_redirects=True
        )
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        if self.session:
            await self.session.aclose()

    async def download_driver(self, request: DownloadRequest) -> DownloadResult:
        """Download a single driver."""
        if not self.session:
            raise RuntimeError("DownloadService must be used as async context manager")

        result = DownloadResult(request=request)

        try:
            # Skip if file already exists and not overwriting
            download_path = self._get_download_path(request.driver_info)
            if download_path.exists() and not request.overwrite_existing:
                result.status = DownloadStatus.SKIPPED
                result.downloaded_file = download_path
                result.file_size_bytes = download_path.stat().st_size
                return result

            async with self._download_semaphore:
                result.mark_download_started()

                # Download the file (convert HttpUrl to string)
                url = str(request.driver_info.download_url) if request.driver_info.download_url else None
                if not url:
                    raise ValueError("No download URL provided")

                downloaded_file = await self._download_file(
                    url,
                    download_path
                )

                if downloaded_file:
                    result.mark_download_completed(downloaded_file, downloaded_file.stat().st_size)

                    # Extract if CAB file and extraction enabled
                    if request.extract_cab and request.driver_info.driver_type == DriverType.CAB:
                        print(f"[DEBUG] Extracting CAB file: {result.downloaded_file}")
                        await self._extract_cab_file(result)
                    elif request.extract_cab and request.driver_info.driver_type == DriverType.MSU:
                        print(f"[DEBUG] Extracting MSU file: {result.downloaded_file}")
                        await self._extract_msu_file(result)
                    else:
                        print(f"[DEBUG] Not extracting: extract_cab={request.extract_cab}, type={request.driver_info.driver_type}")

                    # Verify download if enabled
                    if request.verify_download:
                        await self._verify_download(result)

                else:
                    result.mark_download_failed("Download failed")

        except Exception as e:
            result.mark_download_failed(str(e))

        return result

    async def download_batch(self, batch: DownloadBatch) -> DownloadBatch:
        """Download a batch of drivers."""
        batch.start_batch()

        try:
            # Create download tasks
            tasks = []
            for request in batch.requests:
                task = asyncio.create_task(self.download_driver(request))
                tasks.append(task)

            # Execute downloads with progress tracking
            for task in asyncio.as_completed(tasks):
                result = await task
                batch.add_result(result)

            batch.complete_batch()
            return batch

        except Exception as e:
            batch.complete_batch()
            raise e

    def _get_download_path(self, driver_info: DriverInfo) -> Path:
        """Get organized download path for driver."""
        # Create vendor/category directory structure
        vendor_dir = self.base_download_dir / self._sanitize_filename(driver_info.vendor)
        category_dir = vendor_dir / self._sanitize_filename(driver_info.category)

        # Create directories
        category_dir.mkdir(parents=True, exist_ok=True)

        # Determine file extension
        if driver_info.driver_type == DriverType.CAB:
            extension = ".cab"
        elif driver_info.driver_type == DriverType.MSU:
            extension = ".msu"
        elif driver_info.driver_type == DriverType.EXE:
            extension = ".exe"
        else:
            extension = ".bin"

        # Use driver hash as filename for deduplication
        filename = f"{driver_info.driver_hash}{extension}"
        return category_dir / filename

    def _sanitize_filename(self, name: str) -> str:
        """Sanitize name for use as filename."""
        import re
        # Replace invalid characters with underscores
        sanitized = re.sub(r'[<>:"/\\|?*]', '_', name)
        # Remove multiple underscores
        sanitized = re.sub(r'_+', '_', sanitized)
        # Trim and limit length
        return sanitized.strip('_')[:50]

    async def _download_file(self, url: str, file_path: Path) -> Path | None:
        """Download file from URL to local path."""
        try:
            file_path.parent.mkdir(parents=True, exist_ok=True)

            async with self.session.stream("GET", url) as response:
                response.raise_for_status()

                # Check content length
                content_length = response.headers.get("content-length")
                if content_length and int(content_length) > self.settings.download.max_file_size_mb * 1024 * 1024:
                    raise ValueError(f"File too large: {content_length} bytes")

                # Download with progress tracking
                total_size = int(content_length) if content_length else 0
                downloaded = 0
                filename = file_path.name

                async with aiofiles.open(file_path, "wb") as f:
                    async for chunk in response.aiter_bytes(chunk_size=8192):
                        await f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            percent = (downloaded / total_size) * 100
                            if int(percent) % 10 == 0 and int(percent) != int((downloaded - len(chunk)) / total_size * 100):
                                print(f"    💾 Downloading {filename}: {percent:.0f}%")

                return file_path

        except Exception as e:
            # Clean up partial download
            if file_path.exists():
                file_path.unlink()
            raise e

    async def _extract_cab_file(self, result: DownloadResult) -> None:
        """Extract CAB file and categorize contents."""
        if not result.downloaded_file:
            return

        result.mark_extraction_started()

        try:
            # Create extraction directory
            extract_dir = result.downloaded_file.parent / f"{result.downloaded_file.stem}_extracted"
            extract_dir.mkdir(exist_ok=True)

            # Extract using expand command (Windows) or 7z (Linux)
            if shutil.which("expand"):
                # Windows expand command
                cmd = ["expand", "-F:*", str(result.downloaded_file), str(extract_dir)]
            elif shutil.which("7z"):
                # 7-Zip command
                cmd = ["7z", "x", str(result.downloaded_file), f"-o{extract_dir}", "-y"]
            else:
                raise RuntimeError("No extraction tool available (expand or 7z)")

            # Run extraction
            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                raise RuntimeError(f"Extraction failed: {stderr.decode()}")

            # List extracted files
            extracted_files = []
            for file_path in extract_dir.rglob("*"):
                if file_path.is_file():
                    extracted_files.append(file_path.name)

            result.mark_extraction_completed(extract_dir, extracted_files)

        except Exception as e:
            result.mark_extraction_failed(str(e))

    async def _extract_msu_file(self, result: DownloadResult) -> None:
        """Extract MSU file to find CAB files, then extract those."""
        if not result.downloaded_file:
            return

        result.mark_extraction_started()

        try:
            # Create extraction directory
            extract_dir = result.downloaded_file.parent / f"{result.downloaded_file.stem}_extracted"
            extract_dir.mkdir(exist_ok=True)

            # Extract MSU using expand or 7z
            if shutil.which("expand"):
                cmd = ["expand", "-F:*", str(result.downloaded_file), str(extract_dir)]
            elif shutil.which("7z"):
                cmd = ["7z", "x", str(result.downloaded_file), f"-o{extract_dir}", "-y"]
            else:
                raise RuntimeError("No extraction tool available")

            process = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            stdout, stderr = await process.communicate()

            if process.returncode != 0:
                raise RuntimeError(f"MSU extraction failed: {stderr.decode()}")

            # Find and extract CAB files within MSU
            cab_files = list(extract_dir.glob("*.cab"))
            all_extracted_files = []

            for cab_file in cab_files:
                cab_extract_dir = extract_dir / f"{cab_file.stem}_cab"
                cab_extract_dir.mkdir(exist_ok=True)

                # Extract CAB
                if shutil.which("expand"):
                    cab_cmd = ["expand", "-F:*", str(cab_file), str(cab_extract_dir)]
                else:
                    cab_cmd = ["7z", "x", str(cab_file), f"-o{cab_extract_dir}", "-y"]

                cab_process = await asyncio.create_subprocess_exec(
                    *cab_cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE
                )

                await cab_process.communicate()

                # Collect extracted files
                for file_path in cab_extract_dir.rglob("*"):
                    if file_path.is_file():
                        all_extracted_files.append(file_path.name)

            result.mark_extraction_completed(extract_dir, all_extracted_files)

        except Exception as e:
            result.mark_extraction_failed(str(e))

    async def _verify_download(self, result: DownloadResult) -> None:
        """Verify downloaded file integrity."""
        if not result.downloaded_file or not result.downloaded_file.exists():
            return

        try:
            # Calculate file hash (using SHA-256 for integrity)
            hash_sha256 = hashlib.sha256()
            async with aiofiles.open(result.downloaded_file, "rb") as f:
                async for chunk in f:
                    hash_sha256.update(chunk)

            result.file_hash = hash_sha256.hexdigest()
            result.verified = True

        except Exception:
            result.verified = False

    def get_download_statistics(self, results: list[DownloadResult]) -> dict[str, Any]:
        """Get download statistics from results."""
        successful = [r for r in results if r.status == DownloadStatus.COMPLETED]
        failed = [r for r in results if r.status == DownloadStatus.FAILED]

        total_size = sum(r.file_size_bytes or 0 for r in successful)
        total_duration = sum(r.download_duration_seconds or 0 for r in successful)

        avg_speed = 0.0
        if successful:
            speeds = [r.download_speed_mbps for r in successful if r.download_speed_mbps]
            if speeds:
                avg_speed = sum(speeds) / len(speeds)

        return {
            "total_downloads": len(results),
            "successful_downloads": len(successful),
            "failed_downloads": len(failed),
            "success_rate": (len(successful) / len(results) * 100) if results else 0,
            "total_size_mb": total_size / (1024 * 1024),
            "total_duration_minutes": total_duration / 60,
            "average_speed_mbps": avg_speed,
            "total_driver_files": sum(len(r.sys_files) for r in successful)
        }
