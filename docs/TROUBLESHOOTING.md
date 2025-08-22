# 🔧 Troubleshooting Guide

> **Common issues and solutions for Windows Update Catalog Downloader**

## 📋 Table of Contents

- [Installation Issues](#installation-issues)
- [Search Problems](#search-problems)
- [Download Failures](#download-failures)
- [Extraction Errors](#extraction-errors)
- [Performance Issues](#performance-issues)
- [Network & Connectivity](#network--connectivity)
- [Debug Techniques](#debug-techniques)

---

## Installation Issues

### Problem: ModuleNotFoundError: No module named 'windows_update_catalog_downloader'

**Cause**: Python path not set correctly.

**Solution**:
```bash
# Set PYTHONPATH when running
PYTHONPATH=src python -m windows_update_catalog_downloader harvest

# Or install in development mode
pip install -e .
```

### Problem: Playwright browsers not installed

**Error**: `playwright._impl._api_types.Error: Executable doesn't exist`

**Solution**:
```bash
# Install Playwright browsers
playwright install chromium

# Install system dependencies
playwright install-deps

# For Docker
apt-get update && apt-get install -y \
    libnss3 libnspr4 libatk1.0-0 libatk-bridge2.0-0 \
    libcups2 libdrm2 libxkbcommon0 libxcomposite1 \
    libxdamage1 libxfixes3 libxrandr2 libgbm1 libgtk-3-0
```

### Problem: Permission denied errors

**Solution**:
```bash
# Fix permissions
sudo chown -R $USER:$USER /path/to/harvester
chmod -R 755 /path/to/harvester

# Create directories with proper permissions
mkdir -p ~/harvester_data
chmod 755 ~/harvester_data
```

---

## Search Problems

### Problem: Empty search results

**Symptoms**: Search returns 0 results for valid queries.

**Debugging**:
```python
# Enable debug mode
import logging
logging.basicConfig(level=logging.DEBUG)

# Check page content
async def debug_search(page):
    content = await page.content()
    with open("debug_page.html", "w") as f:
        f.write(content)
    
    # Take screenshot
    await page.screenshot(path="debug_search.png")
```

**Common Causes**:
1. JavaScript not executing (wait for network idle)
2. Rate limiting (increase delay between queries)
3. Invalid query format (check special characters)

### Problem: TimeoutError during search

**Solution**:
```python
# Increase timeout in settings
settings.search.timeout_seconds = 120.0  # 2 minutes

# Or in Playwright directly
await page.goto(url, timeout=120000, wait_until='domcontentloaded')
```

### Problem: "Access Denied" or 403 errors

**Solution**:
```python
# Update user agent
await page.set_extra_http_headers({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36"
})

# Add random delays
import random
await page.wait_for_timeout(random.randint(2000, 5000))
```

---

## Download Failures

### Problem: SSL certificate verification failed

**Error**: `httpx.ConnectError: SSL: CERTIFICATE_VERIFY_FAILED`

**Solution**:
```python
# For testing only - not recommended for production
import httpx
client = httpx.AsyncClient(verify=False)

# Better solution - update certificates
sudo apt-get update && sudo apt-get install ca-certificates

# Or specify certificate bundle
client = httpx.AsyncClient(verify="/path/to/cacert.pem")
```

### Problem: Downloads timing out

**Solution**:
```python
# Increase download timeout
settings.download.timeout_seconds = 600.0  # 10 minutes

# Reduce concurrent downloads
settings.download.max_concurrent = 2  # Instead of 5

# Add retry logic
settings.download.retry_attempts = 5
settings.download.retry_delay = 10.0
```

### Problem: Disk space issues

**Monitoring**:
```python
import shutil

def check_disk_space(path: Path) -> dict:
    usage = shutil.disk_usage(path)
    return {
        "total_gb": usage.total / (1024**3),
        "used_gb": usage.used / (1024**3),
        "free_gb": usage.free / (1024**3),
        "percent_used": (usage.used / usage.total) * 100
    }

# Check before downloading
space = check_disk_space(settings.download.base_directory)
if space["free_gb"] < 10:
    raise Exception("Insufficient disk space")
```

---

## Extraction Errors

### Problem: CAB extraction fails

**Error**: `Extraction failed: expand returned non-zero exit code`

**Solutions**:

1. **Install extraction tools**:
```bash
# Windows
# expand.exe is built-in

# Linux
sudo apt-get install p7zip-full
# or
sudo apt-get install cabextract

# macOS
brew install p7zip
```

2. **Use alternative extraction method**:
```python
# Try different tools in order
tools = ["expand", "7z", "cabextract"]
for tool in tools:
    if shutil.which(tool):
        if tool == "expand":
            cmd = ["expand", "-F:*", str(cab_file), str(extract_dir)]
        elif tool == "7z":
            cmd = ["7z", "x", str(cab_file), f"-o{extract_dir}", "-y"]
        elif tool == "cabextract":
            cmd = ["cabextract", "-d", str(extract_dir), str(cab_file)]
        
        result = subprocess.run(cmd, capture_output=True)
        if result.returncode == 0:
            break
```

### Problem: Corrupted CAB files

**Detection**:
```python
def verify_cab_file(cab_path: Path) -> bool:
    """Verify CAB file integrity."""
    with open(cab_path, 'rb') as f:
        header = f.read(4)
        # CAB files start with MSCF
        return header == b'MSCF'

# Verify after download
if not verify_cab_file(downloaded_file):
    os.remove(downloaded_file)
    # Retry download
```

---

## Performance Issues

### Problem: Slow search operations

**Optimizations**:
```python
# 1. Reuse browser context
class OptimizedSearchService:
    def __init__(self):
        self.browser = None
        self.page = None
    
    async def __aenter__(self):
        if not self.browser:
            self.playwright = await async_playwright().start()
            self.browser = await self.playwright.chromium.launch(
                headless=True,
                args=['--disable-gpu', '--no-sandbox']
            )
        return self

# 2. Disable images and CSS
await page.route("**/*.{png,jpg,jpeg,gif,css}", lambda route: route.abort())

# 3. Use page pool
class PagePool:
    def __init__(self, size: int = 5):
        self.pages = []
        self.available = asyncio.Queue()
    
    async def get_page(self):
        return await self.available.get()
    
    async def return_page(self, page):
        await self.available.put(page)
```

### Problem: High memory usage

**Solutions**:
```python
# 1. Close pages after use
await page.close()

# 2. Limit browser cache
browser = await playwright.chromium.launch(
    args=['--max_old_space_size=4096']  # Limit to 4GB
)

# 3. Process in batches
def process_in_batches(items, batch_size=10):
    for i in range(0, len(items), batch_size):
        batch = items[i:i + batch_size]
        yield batch
        # Force garbage collection
        import gc
        gc.collect()
```

---

## Network & Connectivity

### Problem: Proxy configuration

**Solution**:
```python
# Configure proxy for Playwright
proxy_settings = {
    "server": "http://proxy.company.com:8080",
    "username": "user",
    "password": "pass"
}

browser = await playwright.chromium.launch(
    proxy=proxy_settings
)

# Configure proxy for httpx
proxies = {
    "http://": "http://proxy.company.com:8080",
    "https://": "http://proxy.company.com:8080"
}

client = httpx.AsyncClient(proxies=proxies)
```

### Problem: DNS resolution failures

**Solution**:
```python
# Use IP addresses directly
import socket

def resolve_hostname(hostname: str) -> str:
    try:
        return socket.gethostbyname(hostname)
    except socket.gaierror:
        # Fallback to public DNS
        import dns.resolver
        resolver = dns.resolver.Resolver()
        resolver.nameservers = ['8.8.8.8', '1.1.1.1']
        answers = resolver.resolve(hostname, 'A')
        return str(answers[0])
```

### Problem: Rate limiting (429 errors)

**Solution**:
```python
# Implement exponential backoff
async def download_with_backoff(url: str, max_retries: int = 5):
    for attempt in range(max_retries):
        try:
            response = await client.get(url)
            if response.status_code == 429:
                retry_after = int(response.headers.get('Retry-After', 60))
                await asyncio.sleep(retry_after)
                continue
            return response
        except Exception as e:
            if attempt < max_retries - 1:
                wait_time = (2 ** attempt) + random.uniform(0, 1)
                await asyncio.sleep(wait_time)
            else:
                raise
```

---

## Debug Techniques

### Enable Verbose Logging

```python
# logging_debug.py
import logging
import sys

# Configure detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('debug.log'),
        logging.StreamHandler(sys.stdout)
    ]
)

# Enable httpx debugging
import httpx
httpx_logger = logging.getLogger("httpx")
httpx_logger.setLevel(logging.DEBUG)

# Enable Playwright debugging
os.environ['DEBUG'] = 'pw:api'
```

### Capture Network Traffic

```python
# network_debug.py
async def capture_network_traffic(page):
    requests = []
    responses = []
    
    page.on('request', lambda req: requests.append({
        'url': req.url,
        'method': req.method,
        'headers': req.headers
    }))
    
    page.on('response', lambda res: responses.append({
        'url': res.url,
        'status': res.status,
        'headers': res.headers
    }))
    
    # After navigation
    with open('network_log.json', 'w') as f:
        json.dump({
            'requests': requests,
            'responses': responses
        }, f, indent=2)
```

### Interactive Debugging

```python
# debug_interactive.py
import asyncio
from playwright.async_api import async_playwright

async def interactive_debug():
    """Launch browser in headed mode for debugging."""
    playwright = await async_playwright().start()
    
    # Launch with GUI
    browser = await playwright.chromium.launch(
        headless=False,
        slow_mo=1000,  # Slow down by 1 second
        devtools=True  # Open DevTools
    )
    
    page = await browser.new_page()
    
    # Enable console logging
    page.on('console', lambda msg: print(f'PAGE LOG: {msg.text}'))
    
    # Navigate and pause for inspection
    await page.goto('https://catalog.update.microsoft.com')
    
    # Pause here - interact with browser manually
    await page.pause()
    
    await browser.close()
    await playwright.stop()

# Run interactive debug
asyncio.run(interactive_debug())
```

### Common Debug Commands

```bash
# Check Python path
python -c "import sys; print(sys.path)"

# List installed packages
pip list | grep -E "(playwright|httpx|pydantic)"

# Test Playwright installation
playwright --version
playwright show-trace trace.zip

# Check system resources
df -h  # Disk space
free -h  # Memory
top -n 1  # CPU usage

# Network diagnostics
curl -I https://catalog.update.microsoft.com
nslookup catalog.update.microsoft.com
traceroute catalog.update.microsoft.com

# Test CAB extraction
file driver.cab  # Check file type
cabextract -l driver.cab  # List contents
7z l driver.cab  # Alternative list
```

### Performance Profiling

```python
# profile_performance.py
import cProfile
import pstats
from io import StringIO

def profile_function(func):
    """Decorator to profile function performance."""
    def wrapper(*args, **kwargs):
        profiler = cProfile.Profile()
        profiler.enable()
        
        result = func(*args, **kwargs)
        
        profiler.disable()
        
        # Print stats
        s = StringIO()
        ps = pstats.Stats(profiler, stream=s).sort_stats('cumulative')
        ps.print_stats(10)  # Top 10 functions
        print(s.getvalue())
        
        return result
    return wrapper

# Usage
@profile_function
async def slow_operation():
    # Your code here
    pass
```

---

## Quick Fixes Reference

| Issue | Quick Fix |
|-------|----------|
| Module not found | `PYTHONPATH=src python -m ...` |
| Playwright not installed | `playwright install chromium` |
| SSL errors | Update certificates: `apt-get install ca-certificates` |
| Timeout errors | Increase timeout: `timeout_seconds = 300` |
| Rate limiting | Add delay: `asyncio.sleep(5)` |
| Memory issues | Close pages: `await page.close()` |
| Extraction fails | Install 7zip: `apt-get install p7zip-full` |
| Permission denied | Fix ownership: `chown -R $USER:$USER .` |

---

*[← Back to Index](INDEX.md) | [Next: Contributing →](CONTRIBUTING.md)*