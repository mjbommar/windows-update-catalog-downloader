# Driver Metadata and Binary Verification

## 1. Metadata Currently Retrieved

### From Microsoft Catalog Search Results
- **update_id**: Unique GUID from Microsoft (e.g., `e9e6ba31-f820-4c83-bc0f-a7e4142fe106`)
- **title**: Full driver name (e.g., "Intel Corporation - Bluetooth - 23.150.0.3")
- **products**: Supported Windows versions/products
- **classification**: Microsoft's classification (e.g., "Drivers", "Updates")
- **last_updated**: Date when driver was last modified
- **version**: Driver version number
- **size**: File size as string (e.g., "655 KB")

### Parsed/Derived Metadata
- **vendor**: Extracted from title (Intel, NVIDIA, Realtek, etc.)
- **category**: Device category (Graphics, Network, Audio, etc.)
- **driver_hash**: MD5 hash of `update_id + title` for deduplication
- **driver_type**: File type detection (CAB, MSU, EXE)
- **size_bytes**: Parsed numeric size in bytes
- **download_url**: Extracted from JavaScript popup dialogs

### Missing Metadata (Could Be Added)
- **Digital signatures**: Authenticode signatures from Microsoft
- **Certificate chain**: Full certificate validation chain
- **SHA256 hash**: Cryptographic hash of the actual file
- **WHQL certification**: Windows Hardware Quality Labs certification status
- **Support dates**: Start/end of support lifecycle
- **Architecture**: x86, x64, ARM64
- **Minimum OS version**: Minimum Windows version required

## 2. Python Libraries for Binary Verification

### A. pefile - PE File Analysis
```python
# pip install pefile
import pefile

def verify_driver_signature(driver_path):
    """Verify Windows driver signature and metadata."""
    pe = pefile.PE(driver_path)
    
    # Check if signed
    if hasattr(pe, 'DIRECTORY_ENTRY_SECURITY'):
        # Has embedded signature
        signature = pe.DIRECTORY_ENTRY_SECURITY
        print(f"Signed: Yes")
        print(f"Signature size: {len(signature)} bytes")
    
    # Get file info
    if hasattr(pe, 'FileInfo'):
        for file_info in pe.FileInfo:
            if file_info.Key == b'StringFileInfo':
                for string in file_info.StringTable:
                    print(f"Company: {string.get('CompanyName', b'').decode('utf-8', errors='ignore')}")
                    print(f"Product: {string.get('ProductName', b'').decode('utf-8', errors='ignore')}")
                    print(f"Version: {string.get('FileVersion', b'').decode('utf-8', errors='ignore')}")
                    print(f"Copyright: {string.get('LegalCopyright', b'').decode('utf-8', errors='ignore')}")
```

### B. pyasn1 + cryptography - Certificate Validation
```python
# pip install cryptography pyasn1
from cryptography import x509
from cryptography.hazmat.backends import default_backend
import subprocess

def extract_certificate(driver_path):
    """Extract and validate certificate from signed driver."""
    # Use osslsigncode or signtool to extract cert
    result = subprocess.run(
        ['osslsigncode', 'extract-signature', '-in', driver_path, '-out', 'signature.der'],
        capture_output=True
    )
    
    if result.returncode == 0:
        with open('signature.der', 'rb') as f:
            cert_data = f.read()
            cert = x509.load_der_x509_certificate(cert_data, default_backend())
            
            # Verify certificate details
            subject = cert.subject
            issuer = cert.issuer
            
            # Check if Microsoft signed
            for attribute in issuer:
                if attribute.oid._name == 'commonName':
                    if 'Microsoft' in attribute.value:
                        return True, cert
    
    return False, None
```

### C. python-magic - File Type Verification
```python
# pip install python-magic-bin (Windows) or python-magic (Linux)
import magic

def verify_file_type(file_path):
    """Verify file is actually a Windows driver."""
    file_type = magic.from_file(file_path)
    
    if "PE32" in file_type and "Windows" in file_type:
        if "driver" in file_type.lower() or ".sys" in str(file_path):
            return True, file_type
    
    return False, file_type
```

### D. wincert - Windows Certificate Verification (Windows only)
```python
# pip install wincert
import wincert

def verify_authenticode(file_path):
    """Verify Authenticode signature on Windows."""
    try:
        result = wincert.verify_file(file_path)
        if result.trusted:
            print(f"✅ Trusted signature from: {result.signer}")
            print(f"   Certificate chain valid: {result.chain_valid}")
            print(f"   Timestamp: {result.timestamp}")
            return True
    except Exception as e:
        print(f"❌ Signature verification failed: {e}")
    
    return False
```

### E. hashlib - Integrity Verification
```python
import hashlib

def calculate_hashes(file_path):
    """Calculate multiple hashes for integrity verification."""
    hashes = {}
    
    with open(file_path, 'rb') as f:
        content = f.read()
        
        hashes['md5'] = hashlib.md5(content).hexdigest()
        hashes['sha1'] = hashlib.sha1(content).hexdigest()
        hashes['sha256'] = hashlib.sha256(content).hexdigest()
        hashes['sha512'] = hashlib.sha512(content).hexdigest()
    
    return hashes
```

## 3. Proposed Enhanced Verification Module

```python
# src/windows_update_catalog_downloader/enterprise/services/verification_service.py

import hashlib
import subprocess
from pathlib import Path
from typing import Dict, Tuple, Optional
import pefile
from cryptography import x509
from cryptography.hazmat.backends import default_backend

class DriverVerificationService:
    """Service for verifying driver authenticity and integrity."""
    
    def __init__(self):
        self.trusted_vendors = {
            'Microsoft Corporation',
            'Microsoft Windows',
            'Intel Corporation',
            'NVIDIA Corporation',
            'Advanced Micro Devices',
            'Realtek Semiconductor Corp.',
        }
    
    async def verify_driver(self, driver_path: Path) -> Dict:
        """Comprehensive driver verification."""
        results = {
            'valid': False,
            'signed': False,
            'vendor': None,
            'certificate': None,
            'hashes': {},
            'warnings': [],
            'errors': []
        }
        
        # 1. Check file exists and is PE format
        if not driver_path.exists():
            results['errors'].append('File not found')
            return results
        
        try:
            pe = pefile.PE(str(driver_path))
            
            # 2. Check for digital signature
            if hasattr(pe, 'DIRECTORY_ENTRY_SECURITY'):
                results['signed'] = True
                
                # 3. Extract vendor information
                if hasattr(pe, 'FileInfo'):
                    for file_info in pe.FileInfo:
                        if file_info.Key == b'StringFileInfo':
                            for string in file_info.StringTable:
                                company = string.get('CompanyName', b'').decode('utf-8', errors='ignore')
                                results['vendor'] = company
                                
                                # 4. Verify trusted vendor
                                if not any(trusted in company for trusted in self.trusted_vendors):
                                    results['warnings'].append(f'Unknown vendor: {company}')
            else:
                results['warnings'].append('No digital signature found')
            
            # 5. Calculate hashes
            with open(driver_path, 'rb') as f:
                content = f.read()
                results['hashes'] = {
                    'sha256': hashlib.sha256(content).hexdigest(),
                    'sha1': hashlib.sha1(content).hexdigest(),
                    'md5': hashlib.md5(content).hexdigest()
                }
            
            # 6. Check file size
            size_mb = len(content) / (1024 * 1024)
            if size_mb > 100:
                results['warnings'].append(f'Large driver file: {size_mb:.2f} MB')
            
            # 7. Verify PE structure
            if pe.FILE_HEADER.Machine == 0x8664:
                results['architecture'] = 'x64'
            elif pe.FILE_HEADER.Machine == 0x14c:
                results['architecture'] = 'x86'
            else:
                results['warnings'].append('Unknown architecture')
            
            # Mark as valid if signed and no errors
            results['valid'] = results['signed'] and len(results['errors']) == 0
            
        except Exception as e:
            results['errors'].append(f'PE analysis failed: {e}')
        
        return results
    
    def verify_against_virustotal(self, file_hash: str) -> Optional[Dict]:
        """Check hash against VirusTotal (requires API key)."""
        # Implementation would require VT API key
        pass
    
    def extract_certificate_chain(self, driver_path: Path) -> Optional[list]:
        """Extract full certificate chain from signed driver."""
        try:
            # Use signtool or osslsigncode to extract
            result = subprocess.run(
                ['osslsigncode', 'extract-signature', '-in', str(driver_path), '-out', '-'],
                capture_output=True
            )
            
            if result.returncode == 0:
                # Parse certificate
                cert = x509.load_der_x509_certificate(result.stdout, default_backend())
                return [{
                    'subject': str(cert.subject),
                    'issuer': str(cert.issuer),
                    'serial': str(cert.serial_number),
                    'not_before': cert.not_valid_before,
                    'not_after': cert.not_valid_after
                }]
        except Exception:
            pass
        
        return None
```

## 4. Integration Example

```python
# Add to demo.py or harvester
from windows_update_catalog_downloader.enterprise.services.verification_service import DriverVerificationService

async def verify_downloaded_driver(driver_path):
    verifier = DriverVerificationService()
    results = await verifier.verify_driver(driver_path)
    
    if results['valid']:
        print(f"✅ Driver verified: {results['vendor']}")
        print(f"   SHA256: {results['hashes']['sha256']}")
    else:
        print(f"⚠️ Verification issues:")
        for warning in results['warnings']:
            print(f"   - {warning}")
```

## 5. Recommended Libraries to Add

```toml
# Add to pyproject.toml
[project.optional-dependencies]
verification = [
    "pefile>=2023.2.7",        # PE file analysis
    "cryptography>=41.0.0",    # Certificate handling
    "python-magic>=0.4.27",    # File type detection
    "yara-python>=4.3.0",      # Pattern matching for malware
]
```

## Security Best Practices

1. **Always verify signatures** before deployment
2. **Maintain allowlist** of trusted vendor certificates
3. **Check file hashes** against known-good databases
4. **Monitor file sizes** for anomalies
5. **Validate PE structure** for driver files
6. **Keep audit logs** of all verifications
7. **Use VirusTotal API** for additional validation
8. **Implement certificate pinning** for critical vendors

## Future Enhancements

- Integration with Windows Defender ATP API
- YARA rules for driver-specific malware patterns
- Machine learning model for anomaly detection
- Blockchain-based integrity verification
- Integration with MITRE ATT&CK framework for driver-based attacks