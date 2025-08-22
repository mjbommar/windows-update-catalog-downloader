# 👥 Contributing Guide

> **Development setup and contribution guidelines for Windows Update Catalog Downloader**

## 📋 Table of Contents

- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Code Style](#code-style)
- [Testing](#testing)
- [Pull Request Process](#pull-request-process)
- [Issue Reporting](#issue-reporting)
- [Feature Requests](#feature-requests)
- [Security Vulnerabilities](#security-vulnerabilities)

---

## Getting Started

Thank you for considering contributing to the Windows Update Catalog Downloader! This tool helps security researchers and IT professionals manage Windows drivers efficiently.

### Types of Contributions

- 🐛 **Bug fixes**: Help us squash bugs
- ✨ **Features**: Add new functionality
- 📚 **Documentation**: Improve docs and examples
- 🧪 **Tests**: Increase test coverage
- 🎨 **Refactoring**: Improve code quality
- 🌐 **Translations**: Help internationalize

---

## Development Setup

### Prerequisites

```bash
# Required software
- Python 3.10+
- Git
- 7-Zip or expand utility
- Modern browser (for Playwright)

# Recommended
- VSCode or PyCharm
- Docker (for testing)
- Pre-commit hooks
```

### Clone and Setup

```bash
# Clone repository
git clone https://github.com/yourusername/windows-update-catalog-downloader.git
cd windows-update-catalog-downloader

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e ".[dev]"

# Install Playwright browsers
playwright install chromium

# Install pre-commit hooks
pre-commit install
```

### Development Dependencies

```toml
# pyproject.toml
[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "pytest-asyncio>=0.21",
    "pytest-cov>=4.0",
    "black>=23.0",
    "ruff>=0.1",
    "mypy>=1.0",
    "pre-commit>=3.0",
    "ipython>=8.0",
]
```

---

## Code Style

### Python Style Guide

We follow PEP 8 with these additions:

```python
# Line length
max_line_length = 100  # Allows for descriptive names

# Imports
# Standard library
import os
import sys
from pathlib import Path
from typing import List, Optional

# Third-party
import httpx
from pydantic import BaseModel

# Local
from windows_update_catalog_downloader.enterprise.models import DriverInfo

# Docstrings (Google style)
def download_driver(url: str, timeout: int = 60) -> Path:
    """Download driver from Microsoft servers.
    
    Args:
        url: Download URL from catalog
        timeout: Timeout in seconds
        
    Returns:
        Path to downloaded file
        
    Raises:
        DownloadError: If download fails
    """
    pass

# Type hints required for public APIs
async def search_catalog(query: str) -> List[DriverInfo]:
    pass  # Type hints clarify interface

# F-strings preferred
message = f"Downloaded {driver.title} v{driver.version}"
```

### Linting and Formatting

```bash
# Format with black
black src/ tests/

# Lint with ruff
ruff check src/ tests/

# Type check with mypy
mypy src/

# All checks
make lint  # Runs all linters
```

### Pre-commit Configuration

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/psf/black
    rev: 23.11.0
    hooks:
      - id: black
        language_version: python3.10

  - repo: https://github.com/charliermarsh/ruff-pre-commit
    rev: v0.1.6
    hooks:
      - id: ruff
        args: [--fix]

  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.7.1
    hooks:
      - id: mypy
        additional_dependencies: [types-all]
```

---

## Testing

### Test Structure

```
tests/
├── unit/                 # Unit tests
│   ├── test_models.py
│   ├── test_parser.py
│   └── test_utils.py
├── integration/          # Integration tests
│   ├── test_search.py
│   ├── test_download.py
│   └── test_registry.py
├── e2e/                  # End-to-end tests
│   └── test_harvest.py
├── fixtures/             # Test data
│   ├── drivers.json
│   └── sample.cab
└── conftest.py          # Pytest configuration
```

### Writing Tests

```python
# tests/unit/test_driver.py
import pytest
from pathlib import Path
from windows_update_catalog_downloader.enterprise.models import DriverInfo

class TestDriverInfo:
    """Test DriverInfo model."""
    
    @pytest.fixture
    def sample_driver(self):
        """Sample driver for testing."""
        return DriverInfo(
            update_id="test-123",
            title="Test Driver",
            vendor="TestCorp",
            category="Graphics",
            driver_hash="abc123"
        )
    
    def test_driver_size_parsing(self, sample_driver):
        """Test size parsing from string."""
        sample_driver.size = "762.2 MB"
        assert sample_driver.get_size_mb() == 762.2
    
    @pytest.mark.asyncio
    async def test_driver_download(self, sample_driver, mock_download):
        """Test driver download functionality."""
        result = await download_driver(sample_driver)
        assert result.is_successful()
        mock_download.assert_called_once()
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=windows_update_catalog_downloader --cov-report=html

# Run specific test file
pytest tests/unit/test_models.py

# Run with verbose output
pytest -v

# Run only marked tests
pytest -m "not slow"  # Skip slow tests
pytest -m "integration"  # Only integration tests
```

### Test Markers

```python
# Mark slow tests
@pytest.mark.slow
async def test_full_harvest():
    pass

# Mark tests requiring network
@pytest.mark.network
async def test_catalog_search():
    pass

# Skip on certain platforms
@pytest.mark.skipif(sys.platform == "win32", reason="Linux only")
def test_linux_specific():
    pass
```

---

## Pull Request Process

### 1. Fork and Branch

```bash
# Fork on GitHub, then:
git clone https://github.com/yourusername/windows-update-catalog-downloader.git
cd windows-update-catalog-downloader

# Add upstream
git remote add upstream https://github.com/original/windows-update-catalog-downloader.git

# Create feature branch
git checkout -b feature/add-retry-logic
```

### 2. Make Changes

```bash
# Make your changes
edit src/...

# Run tests
pytest

# Check style
make lint

# Commit with descriptive message
git add .
git commit -m "feat: Add exponential backoff retry logic for downloads

- Implement retry with exponential backoff
- Add max_retries configuration option
- Handle rate limiting (429) responses
- Add tests for retry behavior

Closes #123"
```

### 3. Commit Message Format

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
type(scope): subject

body

footer
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Formatting
- `refactor`: Code restructuring
- `test`: Tests
- `chore`: Maintenance

**Examples:**
```
feat(search): Add support for hardware ID queries
fix(download): Handle SSL certificate errors properly
docs(api): Update SearchService documentation
test(registry): Add deduplication tests
```

### 4. Submit PR

```bash
# Push to your fork
git push origin feature/add-retry-logic

# Create PR on GitHub with:
# - Clear title
# - Description of changes
# - Link to related issue
# - Screenshots if UI changes
```

### 5. PR Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Tests pass locally
- [ ] Added new tests
- [ ] Coverage maintained/improved

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Documentation updated
- [ ] No new warnings
```

---

## Issue Reporting

### Bug Report Template

```markdown
**Describe the bug**
Clear description of the problem

**To Reproduce**
1. Run command '...'
2. Search for '...'
3. See error

**Expected behavior**
What should happen

**Actual behavior**
What actually happens

**Environment:**
- OS: [e.g., Ubuntu 22.04]
- Python: [e.g., 3.10.8]
- Version: [e.g., 1.0.0]

**Logs**
```
Error traceback here
```

**Additional context**
Any other relevant information
```

### Good Bug Report Example

```markdown
**Title**: SearchService fails with "TimeoutError" for queries > 100 results

**Description**: When searching for generic terms that return many results (e.g., "Intel"), 
the search times out after 60 seconds.

**Steps**:
1. `async with PlaywrightSearchService(settings) as service:`
2. `result = await service.execute_query(SearchQuery("Intel"))`
3. Timeout after 60 seconds

**Error**:
```
playwright._impl._api_types.TimeoutError: Timeout 60000ms exceeded
```

**Workaround**: Increase timeout in settings
```

---

## Feature Requests

### Feature Request Template

```markdown
**Problem Statement**
What problem does this solve?

**Proposed Solution**
How would you implement it?

**Alternatives Considered**
Other approaches?

**Additional Context**
Examples, mockups, etc.
```

### Good Feature Request Example

```markdown
**Title**: Add support for filtering drivers by date range

**Problem**: Cannot search for drivers released in specific timeframe

**Solution**: Add date_from/date_to parameters to SearchQuery

**Example Usage**:
```python
query = SearchQuery(
    query_string="Intel Graphics",
    date_from=datetime(2025, 1, 1),
    date_to=datetime(2025, 8, 1)
)
```

**Benefits**:
- Find recent drivers for security analysis
- Exclude outdated drivers
- Reduce download volume
```

---

## Security Vulnerabilities

### Reporting Security Issues

**DO NOT** create public issues for security vulnerabilities!

Instead:
1. Email: security@example.com
2. Use GitHub Security Advisories
3. Include:
   - Description of vulnerability
   - Steps to reproduce
   - Potential impact
   - Suggested fix (if any)

### Security Fix Process

1. Report received and acknowledged (24 hours)
2. Confirm vulnerability and assess impact
3. Develop and test fix
4. Release patch version
5. Public disclosure (after patch available)

---

## Development Tips

### Local Testing Against Real Catalog

```python
# test_live.py
import asyncio
from windows_update_catalog_downloader.enterprise.services import PlaywrightSearchService
from windows_update_catalog_downloader.enterprise.config import EnterpriseSettings

async def test_live_search():
    settings = EnterpriseSettings.from_defaults()
    settings.search.rate_limit_delay = 5.0  # Be respectful
    
    async with PlaywrightSearchService(settings) as service:
        # Test with small, specific query
        query = SearchQuery("Intel Bluetooth 23.10.0.1")
        result = await service.execute_query(query)
        print(f"Found {len(result.drivers)} drivers")

asyncio.run(test_live_search())
```

### Debugging with VSCode

```json
// .vscode/launch.json
{
    "version": "0.2.0",
    "configurations": [
        {
            "name": "Debug Harvest",
            "type": "python",
            "request": "launch",
            "module": "windows_update_catalog_downloader",
            "args": ["harvest", "--strategy", "targeted"],
            "env": {
                "PYTHONPATH": "${workspaceFolder}/src"
            },
            "console": "integratedTerminal"
        }
    ]
}
```

### Performance Profiling

```python
# profile_dev.py
import cProfile
import pstats

def profile_code():
    profiler = cProfile.Profile()
    profiler.enable()
    
    # Your code here
    asyncio.run(main())
    
    profiler.disable()
    stats = pstats.Stats(profiler)
    stats.sort_stats('cumulative')
    stats.print_stats(20)  # Top 20 functions
```

---

## Code of Conduct

### Our Standards

- Be respectful and inclusive
- Welcome newcomers
- Accept constructive criticism
- Focus on what's best for the community
- Show empathy

### Unacceptable Behavior

- Harassment or discrimination
- Trolling or insulting comments
- Publishing private information
- Other unprofessional conduct

---

## Recognition

Contributors are recognized in:
- [AUTHORS.md](AUTHORS.md) file
- Release notes
- Project documentation

Thank you for contributing! 🎉

---

*[← Back to Index](INDEX.md)*