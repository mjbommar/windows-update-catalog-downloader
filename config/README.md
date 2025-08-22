# Configuration Files

This directory contains example configuration files for the Windows Update Catalog Downloader.

## Available Configurations

- **`example_config.json`**: Basic example configuration with sensible defaults
- **`production_config.json`**: Production-ready configuration for enterprise use

## Usage

### From CLI

```bash
# Use custom config file
PYTHONPATH=src python -m windows_update_catalog_downloader harvest \
    --config config/production_config.json

# Generate default config
PYTHONPATH=src python -m windows_update_catalog_downloader config generate \
    --output my_config.json
```

### From Python

```python
from pathlib import Path
from windows_update_catalog_downloader.enterprise.config import EnterpriseSettings

# Load from file
settings = EnterpriseSettings.load_from_json(Path("config/production_config.json"))

# Or use defaults
settings = EnterpriseSettings.from_defaults()

# Or create custom
settings = EnterpriseSettings(
    organization={
        "name": "My Company",
        "data_directory": "./data"
    },
    download={
        "max_concurrent": 10,
        "extract_cab_files": True
    }
)
```

## Configuration Schema

See the [API Reference](../docs/API_REFERENCE.md#configuration) for complete configuration options.

### Key Settings

- **`organization.data_directory`**: Where to store registry and metadata
- **`harvesting.base_directory`**: Where to store downloaded drivers
- **`search.rate_limit_delay`**: Seconds between search queries (be respectful!)
- **`download.max_concurrent`**: Number of parallel downloads (1-20)
- **`security.verify_signatures`**: Whether to verify driver signatures

## Environment Variables

You can override any setting with environment variables:

```bash
export HARVESTER_ORGANIZATION__NAME="My Company"
export HARVESTER_DOWNLOAD__MAX_CONCURRENT=10
export HARVESTER_SEARCH__RATE_LIMIT_DELAY=5.0
```

## Best Practices

1. **Development**: Use low concurrency and high delays
2. **Production**: Balance performance with respectful rate limiting
3. **Security**: Enable signature verification for production
4. **Storage**: Use absolute paths for production deployments