# 🚢 Enterprise Deployment Guide

> **Production deployment guidelines for enterprise environments**

## 📋 Table of Contents

- [System Requirements](#system-requirements)
- [Installation Methods](#installation-methods)
- [Configuration Management](#configuration-management)
- [Scaling Considerations](#scaling-considerations)
- [Monitoring & Logging](#monitoring--logging)
- [Backup & Recovery](#backup--recovery)
- [Security Hardening](#security-hardening)
- [Integration Patterns](#integration-patterns)

---

## System Requirements

### Hardware Requirements

| Component | Minimum | Recommended | Notes |
|-----------|---------|-------------|-------|
| **CPU** | 4 cores | 8+ cores | More cores improve concurrent operations |
| **RAM** | 8 GB | 16+ GB | Browser automation requires memory |
| **Storage** | 100 GB | 500+ GB SSD | Depends on driver collection size |
| **Network** | 10 Mbps | 100+ Mbps | Faster speeds for downloads |

### Software Requirements

```yaml
Operating System:
  - Ubuntu 20.04+ LTS
  - Windows Server 2019+
  - RHEL/CentOS 8+

Python:
  - Version: 3.10+
  - Virtual Environment: Recommended

Dependencies:
  - Playwright browsers (auto-installed)
  - 7-Zip or expand utility
  - Git (for updates)
```

### Network Requirements

- **Outbound HTTPS**: Port 443 to `*.microsoft.com`, `*.windowsupdate.com`
- **Proxy Support**: Configure via environment variables
- **Firewall**: Allow Playwright browser connections

---

## Installation Methods

### Method 1: Docker Deployment (Recommended)

```dockerfile
# Dockerfile
FROM python:3.10-slim

RUN apt-get update && apt-get install -y \
    wget \
    p7zip-full \
    && playwright install chromium \
    && playwright install-deps

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY src/ ./src/
COPY config/ ./config/

CMD ["python", "-m", "windows_update_catalog_downloader"]
```

```bash
# Build and run
docker build -t driver-harvester .
docker run -v /data:/data driver-harvester harvest --config /config/production.json
```

### Method 2: SystemD Service (Linux)

```ini
# /etc/systemd/system/driver-harvester.service
[Unit]
Description=Windows Driver Harvester Service
After=network.target

[Service]
Type=simple
User=harvester
Group=harvester
WorkingDirectory=/opt/driver-harvester
Environment="PYTHONPATH=/opt/driver-harvester/src"
ExecStart=/opt/driver-harvester/venv/bin/python -m windows_update_catalog_downloader harvest --config /etc/driver-harvester/config.json
Restart=on-failure
RestartSec=30

[Install]
WantedBy=multi-user.target
```

### Method 3: Kubernetes Deployment

```yaml
# deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: driver-harvester
spec:
  replicas: 3
  selector:
    matchLabels:
      app: driver-harvester
  template:
    metadata:
      labels:
        app: driver-harvester
    spec:
      containers:
      - name: harvester
        image: driver-harvester:latest
        resources:
          requests:
            memory: "4Gi"
            cpu: "2"
          limits:
            memory: "8Gi"
            cpu: "4"
        volumeMounts:
        - name: driver-storage
          mountPath: /data
        - name: config
          mountPath: /config
      volumes:
      - name: driver-storage
        persistentVolumeClaim:
          claimName: driver-pvc
      - name: config
        configMap:
          name: harvester-config
```

---

## Configuration Management

### Environment-Specific Configs

```python
# config/environments.py
CONFIGURATIONS = {
    "development": {
        "search": {"max_queries_per_batch": 10},
        "download": {"max_concurrent": 2}
    },
    "staging": {
        "search": {"max_queries_per_batch": 50},
        "download": {"max_concurrent": 5}
    },
    "production": {
        "search": {"max_queries_per_batch": 200},
        "download": {"max_concurrent": 10}
    }
}
```

### Secrets Management

```bash
# Using environment variables
export HARVESTER_PROXY_URL="http://proxy.company.com:8080"
export HARVESTER_PROXY_USERNAME="service_account"
export HARVESTER_PROXY_PASSWORD="$(vault kv get -field=password secret/harvester)"

# Using HashiCorp Vault
vault kv put secret/harvester \
    proxy_password="..." \
    api_key="..."
```

### Configuration Validation

```python
# validate_config.py
from pathlib import Path
from windows_update_catalog_downloader.enterprise.config import EnterpriseSettings

def validate_production_config():
    config_path = Path("/etc/harvester/config.json")
    
    try:
        settings = EnterpriseSettings.load_from_json(config_path)
        
        # Validate paths exist
        assert settings.harvesting.base_directory.exists()
        assert settings.organization.data_directory.exists()
        
        # Validate limits
        assert 1 <= settings.download.max_concurrent <= 20
        assert settings.search.rate_limit_delay >= 1.0
        
        print("✅ Configuration valid")
        return True
        
    except Exception as e:
        print(f"❌ Configuration invalid: {e}")
        return False
```

---

## Scaling Considerations

### Horizontal Scaling

```python
# distributed_harvester.py
import asyncio
from typing import List
import redis

class DistributedHarvester:
    """Distributed harvesting across multiple nodes."""
    
    def __init__(self, redis_url: str):
        self.redis = redis.from_url(redis_url)
        self.work_queue = "harvester:queries"
        self.results_queue = "harvester:results"
    
    async def distribute_work(self, queries: List[str]):
        """Distribute queries across workers."""
        for query in queries:
            self.redis.lpush(self.work_queue, query)
    
    async def worker_process(self):
        """Worker process for distributed harvesting."""
        while True:
            # Get work from queue
            query = self.redis.brpop(self.work_queue, timeout=10)
            
            if query:
                # Process query
                result = await self.process_query(query[1].decode())
                
                # Store result
                self.redis.lpush(self.results_queue, json.dumps(result))
```

### Load Balancing

```nginx
# nginx.conf
upstream harvester_backend {
    least_conn;
    server harvester1.internal:8000;
    server harvester2.internal:8000;
    server harvester3.internal:8000;
}

server {
    listen 443 ssl;
    server_name harvester.company.com;
    
    location /api/ {
        proxy_pass http://harvester_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

### Database Optimization

```sql
-- PostgreSQL schema for large-scale deployment
CREATE TABLE drivers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    update_id VARCHAR(255) UNIQUE NOT NULL,
    vendor VARCHAR(100),
    category VARCHAR(100),
    version VARCHAR(50),
    driver_hash VARCHAR(64) UNIQUE,
    metadata JSONB,
    created_at TIMESTAMP DEFAULT NOW(),
    INDEX idx_vendor (vendor),
    INDEX idx_category (category),
    INDEX idx_created (created_at DESC)
);

CREATE TABLE download_queue (
    id SERIAL PRIMARY KEY,
    driver_id UUID REFERENCES drivers(id),
    status VARCHAR(20) DEFAULT 'pending',
    attempts INT DEFAULT 0,
    last_attempt TIMESTAMP,
    INDEX idx_status_attempts (status, attempts)
);
```

---

## Monitoring & Logging

### Prometheus Metrics

```python
# metrics.py
from prometheus_client import Counter, Histogram, Gauge

# Define metrics
search_queries_total = Counter(
    'harvester_search_queries_total',
    'Total number of search queries executed',
    ['status']
)

download_duration_seconds = Histogram(
    'harvester_download_duration_seconds',
    'Download duration in seconds',
    ['vendor', 'category']
)

active_downloads = Gauge(
    'harvester_active_downloads',
    'Number of active downloads'
)

# Use in code
search_queries_total.labels(status='success').inc()
```

### Structured Logging

```python
# logging_config.py
import structlog

structlog.configure(
    processors=[
        structlog.stdlib.filter_by_level,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.format_exc_info,
        structlog.processors.UnicodeDecoder(),
        structlog.processors.JSONRenderer()
    ],
    context_class=dict,
    logger_factory=structlog.stdlib.LoggerFactory(),
    cache_logger_on_first_use=True,
)

logger = structlog.get_logger()

# Usage
logger.info(
    "driver_downloaded",
    vendor="Intel",
    category="Graphics",
    size_mb=762.2,
    duration_seconds=45.3
)
```

### Health Checks

```python
# health.py
from fastapi import FastAPI
from datetime import datetime

app = FastAPI()

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "checks": {
            "database": await check_database(),
            "browser": await check_playwright(),
            "storage": await check_storage_space()
        }
    }

@app.get("/metrics")
async def metrics():
    return {
        "downloads_today": get_downloads_count(),
        "queue_size": get_queue_size(),
        "error_rate": get_error_rate()
    }
```

---

## Backup & Recovery

### Backup Strategy

```bash
#!/bin/bash
# backup.sh

BACKUP_DIR="/backup/harvester/$(date +%Y%m%d)"
mkdir -p $BACKUP_DIR

# Backup configuration
cp -r /etc/harvester $BACKUP_DIR/config

# Backup registry
cp -r /data/registry $BACKUP_DIR/registry

# Backup downloaded drivers (incremental)
rsync -av --link-dest=/backup/harvester/latest \
    /data/drivers $BACKUP_DIR/drivers

# Update latest link
rm -f /backup/harvester/latest
ln -s $BACKUP_DIR /backup/harvester/latest

# Upload to S3
aws s3 sync $BACKUP_DIR s3://backups/harvester/$(date +%Y%m%d)/
```

### Disaster Recovery

```python
# recovery.py
async def restore_from_backup(backup_date: str):
    """Restore harvester state from backup."""
    
    # Download backup from S3
    subprocess.run([
        "aws", "s3", "sync",
        f"s3://backups/harvester/{backup_date}/",
        "/restore/"
    ])
    
    # Restore registry
    shutil.copytree("/restore/registry", "/data/registry")
    
    # Restore configuration
    shutil.copytree("/restore/config", "/etc/harvester")
    
    # Verify integrity
    registry = RegistryService(settings)
    print(f"Restored {registry.driver_collection.total_count} drivers")
```

---

## Security Hardening

### Network Security

```yaml
# firewall-rules.yaml
firewall:
  ingress:
    - port: 443
      protocol: tcp
      source: 10.0.0.0/8  # Internal only
  egress:
    - port: 443
      protocol: tcp
      destination: catalog.update.microsoft.com
    - port: 443
      protocol: tcp
      destination: download.windowsupdate.com
```

### File System Security

```bash
# Secure permissions
chmod 750 /opt/harvester
chown -R harvester:harvester /opt/harvester

# Read-only mounts where possible
mount -o ro,noexec /opt/harvester/src

# SELinux context (RHEL/CentOS)
semanage fcontext -a -t harvester_exec_t '/opt/harvester/.*'
restorecon -Rv /opt/harvester
```

### Runtime Security

```python
# security.py
import os
import pwd

def drop_privileges():
    """Drop root privileges after binding ports."""
    if os.getuid() == 0:
        # Get harvester user
        pw = pwd.getpwnam('harvester')
        
        # Drop privileges
        os.setgroups([])
        os.setgid(pw.pw_gid)
        os.setuid(pw.pw_uid)
        
        # Verify
        assert os.getuid() != 0
```

---

## Integration Patterns

### REST API Wrapper

```python
# api.py
from fastapi import FastAPI, BackgroundTasks
from typing import Optional

app = FastAPI(title="Driver Harvester API")

@app.post("/harvest")
async def start_harvest(
    strategy: str,
    max_downloads: Optional[int] = None,
    background_tasks: BackgroundTasks = BackgroundTasks()
):
    """Start harvesting operation."""
    task_id = str(uuid.uuid4())
    
    background_tasks.add_task(
        run_harvest,
        task_id=task_id,
        strategy=strategy,
        max_downloads=max_downloads
    )
    
    return {"task_id": task_id, "status": "started"}

@app.get("/status/{task_id}")
async def get_status(task_id: str):
    """Get harvest operation status."""
    return get_task_status(task_id)
```

### Message Queue Integration

```python
# celery_tasks.py
from celery import Celery

app = Celery('harvester', broker='redis://localhost:6379')

@app.task
def harvest_driver(update_id: str):
    """Celery task for harvesting single driver."""
    settings = EnterpriseSettings.from_defaults()
    
    async def _harvest():
        async with DownloadService(settings) as service:
            # Download driver
            pass
    
    asyncio.run(_harvest())
    return {"status": "completed", "update_id": update_id}
```

---

*[← Back to Index](INDEX.md) | [Next: Troubleshooting →](TROUBLESHOOTING.md)*