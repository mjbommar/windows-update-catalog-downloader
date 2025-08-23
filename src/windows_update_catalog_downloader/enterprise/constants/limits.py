"""System limits and constants."""

# Timeouts (in milliseconds for browser, seconds for others)
BROWSER_NAVIGATION_TIMEOUT_MS = 10000
BROWSER_ELEMENT_TIMEOUT_MS = 5000
BROWSER_DIALOG_WAIT_MS = 2000
DEFAULT_TIMEOUT_SECONDS = 30
DOWNLOAD_TIMEOUT_SECONDS = 300

# Pagination and result limits
MAX_PAGES_PER_SEARCH = 100
MAX_RESULTS_PER_PAGE = 25
DEFAULT_HISTORY_LIMIT = 100

# File and memory limits
DOWNLOAD_CHUNK_SIZE = 8192  # bytes
MIN_DISK_SPACE_GB = 50
MAX_FILE_SIZE_MB = 1000

# Rate limiting
DEFAULT_RATE_LIMIT_DELAY = 0.5  # seconds
CHECKPOINT_INTERVAL = 100  # operations

# Retry settings
MAX_RETRY_ATTEMPTS = 3
RETRY_BACKOFF_SECONDS = 1.0

# User agent string (keep centralized)
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
