# ATT&CK Matrix Update Guide

This document provides comprehensive instructions for updating the MITRE ATT&CK Enterprise dataset (`enterprise-attack.json`) used by this MCP server.

## Table of Contents

- [Why Update?](#why-update)
- [Check Current Version](#check-current-version)
- [Update Methods](#update-methods)
  - [Method 1: Quick Update (Recommended)](#method-1-quick-update-recommended)
  - [Method 2: Manual Download](#method-2-manual-download)
  - [Method 3: Automated Script](#method-3-automated-script)
- [Verification](#verification)
- [Update Schedule](#update-schedule)
- [Troubleshooting](#troubleshooting)

---

## Why Update?

MITRE ATT&CK is a living knowledge base that is regularly updated with:
- **New techniques** discovered by security researchers
- **New sub-techniques** that provide more granular classification
- **Updated mitigations** based on new security controls
- **New detections** for identifying attack techniques
- **Refined descriptions** for better understanding
- **New platforms** as technology evolves

The `enterprise-attack.json` file in this project is a static snapshot. Regular updates ensure you have access to the latest threat intelligence.

---

## Check Current Version

### Option 1: Using the MCP Server

If your server is running and configured in Cursor, ask the AI:

```
"Use server_info to check the ATT&CK dataset version"
```

### Option 2: Using Command Line

```bash
# Check ATT&CK spec version
jq '.objects[0].x_mitre_attack_spec_version' enterprise-attack.json

# Check STIX spec version
jq '.spec_version' enterprise-attack.json

# Check file modification date
ls -lh enterprise-attack.json
```

### Option 3: Check File Properties

```bash
# View detailed metadata
stat enterprise-attack.json
```

---

## Update Methods

### Method 1: Quick Update (Recommended)

This is the fastest way to update your ATT&CK data:

```bash
# Navigate to project directory
cd /home/jorge/Desktop/attack_mcp_server/attAck-mcp-server

# Activate virtual environment
source .venv/bin/activate

# Create backup with timestamp
cp enterprise-attack.json "enterprise-attack.json.backup.$(date +%Y%m%d_%H%M%S)"

# Download latest version from MITRE's official repository
curl -L -o enterprise-attack.json \
  https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json

# Verify the download was successful
if [ $? -eq 0 ]; then
    echo "✅ Successfully downloaded latest ATT&CK data!"
    echo "File size: $(du -h enterprise-attack.json | cut -f1)"
    echo "Please restart your MCP server for changes to take effect."
else
    echo "❌ Download failed. Please check your internet connection."
fi
```

**After update, restart the MCP server:**
```bash
# If server is running, stop it with Ctrl+C
# Then restart:
python main.py
```

---

### Method 2: Manual Download

If you prefer to download via browser or need a specific version:

#### Step 1: Visit Official Sources

**Option A - Latest Version:**
- Go to: https://github.com/mitre-attack/attack-stix-data
- Navigate to: `enterprise-attack/enterprise-attack.json`
- Click "Raw" button and save the file

**Option B - Specific Version:**
- Visit: https://attack.mitre.org/resources/versions/
- Select the version you need
- Download the "STIX" bundle
- Extract `enterprise-attack.json`

#### Step 2: Replace the File

```bash
# Backup current file
cd /home/jorge/Desktop/attack_mcp_server/attAck-mcp-server
cp enterprise-attack.json enterprise-attack.json.backup

# Replace with downloaded file
# (assuming downloaded to ~/Downloads/)
cp ~/Downloads/enterprise-attack.json ./enterprise-attack.json

# Verify file size (should be ~25-30 MB)
ls -lh enterprise-attack.json
```

#### Step 3: Restart Server

```bash
source .venv/bin/activate
python main.py
```

---

### Method 3: Automated Script

Create a reusable update script for future updates.

#### Create the Update Script

Create a file named `update_attack_data.sh`:

```bash
#!/bin/bash
# update_attack_data.sh
# Automated script to update MITRE ATT&CK Enterprise data

set -e  # Exit on any error

# Configuration
PROJECT_DIR="/home/jorge/Desktop/attack_mcp_server/attAck-mcp-server"
DATA_FILE="enterprise-attack.json"
BACKUP_DIR="backups"
DOWNLOAD_URL="https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "=========================================="
echo "  MITRE ATT&CK Data Update Script"
echo "=========================================="
echo ""

# Navigate to project directory
cd "$PROJECT_DIR" || exit 1

# Create backup directory if it doesn't exist
mkdir -p "$BACKUP_DIR"

# Get current file info
if [ -f "$DATA_FILE" ]; then
    CURRENT_SIZE=$(stat -f%z "$DATA_FILE" 2>/dev/null || stat -c%s "$DATA_FILE" 2>/dev/null)
    CURRENT_VERSION=$(jq -r '.objects[0].x_mitre_attack_spec_version // "unknown"' "$DATA_FILE" 2>/dev/null)
    
    echo "Current ATT&CK version: $CURRENT_VERSION"
    echo "Current file size: $(numfmt --to=iec-i --suffix=B $CURRENT_SIZE 2>/dev/null || echo $CURRENT_SIZE bytes)"
    echo ""
fi

# Create backup
echo -e "${YELLOW}Creating backup...${NC}"
BACKUP_FILE="$BACKUP_DIR/${DATA_FILE%.json}_${TIMESTAMP}.json"
cp "$DATA_FILE" "$BACKUP_FILE"
echo -e "${GREEN}✓${NC} Backup created: $BACKUP_FILE"
echo ""

# Download new version
echo -e "${YELLOW}Downloading latest ATT&CK data...${NC}"
TEMP_FILE="${DATA_FILE}.tmp"

if curl -L -f -o "$TEMP_FILE" "$DOWNLOAD_URL"; then
    echo -e "${GREEN}✓${NC} Download successful"
    
    # Verify it's valid JSON
    if jq empty "$TEMP_FILE" 2>/dev/null; then
        echo -e "${GREEN}✓${NC} JSON validation passed"
        
        # Get new version info
        NEW_SIZE=$(stat -f%z "$TEMP_FILE" 2>/dev/null || stat -c%s "$TEMP_FILE" 2>/dev/null)
        NEW_VERSION=$(jq -r '.objects[0].x_mitre_attack_spec_version // "unknown"' "$TEMP_FILE" 2>/dev/null)
        
        # Replace old file with new
        mv "$TEMP_FILE" "$DATA_FILE"
        
        echo ""
        echo "=========================================="
        echo -e "${GREEN}✓ Update completed successfully!${NC}"
        echo "=========================================="
        echo "New ATT&CK version: $NEW_VERSION"
        echo "New file size: $(numfmt --to=iec-i --suffix=B $NEW_SIZE 2>/dev/null || echo $NEW_SIZE bytes)"
        echo ""
        echo -e "${YELLOW}⚠ IMPORTANT: Restart your MCP server for changes to take effect${NC}"
        echo ""
        echo "To restart:"
        echo "  1. Stop the current server (Ctrl+C)"
        echo "  2. Run: python main.py"
        echo ""
        
    else
        echo -e "${RED}✗${NC} Downloaded file is not valid JSON!"
        echo -e "${YELLOW}Restoring backup...${NC}"
        rm "$TEMP_FILE"
        echo -e "${GREEN}✓${NC} Backup restored. No changes made."
        exit 1
    fi
else
    echo -e "${RED}✗${NC} Download failed!"
    echo "Please check your internet connection and try again."
    rm -f "$TEMP_FILE"
    exit 1
fi

# Clean up old backups (keep last 5)
echo "Cleaning up old backups (keeping last 5)..."
cd "$BACKUP_DIR"
ls -t enterprise-attack_*.json 2>/dev/null | tail -n +6 | xargs -r rm --
cd "$PROJECT_DIR"

echo -e "${GREEN}Done!${NC}"
```

#### Make the Script Executable

```bash
chmod +x update_attack_data.sh
```

#### Run the Script

```bash
./update_attack_data.sh
```

#### Schedule Automatic Updates (Optional)

To check for updates monthly using cron:

```bash
# Open crontab editor
crontab -e

# Add this line to check on the 1st of every month at 2 AM
0 2 1 * * /home/jorge/Desktop/attack_mcp_server/attAck-mcp-server/update_attack_data.sh >> /tmp/attack_update.log 2>&1
```

---

## Verification

After updating, verify the update was successful:

### 1. Check File Integrity

```bash
# Verify it's valid JSON
jq empty enterprise-attack.json && echo "✅ Valid JSON" || echo "❌ Invalid JSON"

# Check file size (should be 25-30 MB typically)
ls -lh enterprise-attack.json
```

### 2. Verify Data Loading

Start the server and check if it loads successfully:

```bash
source .venv/bin/activate
python main.py
```

Look for these log messages:
```
INFO:__main__:Initializing MCP server...
INFO:__main__:Startup mode: stdio
INFO:__main__:Loading ATT&CK dataset for the first time, may take a few seconds...
INFO:__main__:Successfully loaded XXX technique entries
```

### 3. Test with MCP Client

If configured with Cursor, ask:
- "Use server_info to show the ATT&CK version"
- "List all ATT&CK tactics"
- "Search for techniques related to phishing"

All queries should work normally with the updated data.

---

## Update Schedule

### MITRE's Release Cycle

MITRE typically updates ATT&CK **quarterly**:
- **January** - Q1 release
- **April** - Q2 release
- **July** - Q3 release
- **October** - Q4 release

Additional updates may occur for critical additions or corrections.

### Recommended Update Strategy

**For Development/Testing:**
- Update after each major MITRE release
- Check for updates monthly

**For Production:**
- Update after each quarterly release
- Test in development first
- Schedule updates during maintenance windows
- Keep backups of previous versions

### Stay Informed

- **ATT&CK Blog**: https://medium.com/mitre-attack
- **Release Notes**: https://attack.mitre.org/resources/updates/
- **Twitter**: @MITREattack
- **Mailing List**: https://attack.mitre.org/resources/engage-with-attack/

---

## Troubleshooting

### Problem: Download Fails

**Symptoms:**
```
curl: (6) Could not resolve host
curl: (7) Failed to connect
```

**Solutions:**
1. Check internet connection
2. Verify the URL is correct and accessible
3. Try downloading manually from the browser
4. Check if a proxy is required

### Problem: Invalid JSON Error

**Symptoms:**
```
parse error: Invalid numeric literal
```

**Solutions:**
1. The download may have been interrupted - try again
2. Restore from backup: `cp enterprise-attack.json.backup enterprise-attack.json`
3. Verify file size matches expected (~25-30 MB)

### Problem: Server Won't Start After Update

**Symptoms:**
```
ERROR: Failed to load ATT&CK data
KeyError: 'external_references'
```

**Solutions:**
1. Restore backup: `cp backups/enterprise-attack_YYYYMMDD_HHMMSS.json enterprise-attack.json`
2. Check if `mitreattack-python` library needs updating:
   ```bash
   uv pip install --upgrade mitreattack-python
   ```
3. Report the issue to the repository maintainers

### Problem: Techniques Not Showing Up

**Symptoms:**
- Queries return fewer results than expected
- Recent techniques are missing

**Solutions:**
1. Verify the update actually completed: check file date and size
2. Ensure you restarted the server after updating
3. Clear any caching if applicable
4. Verify the downloaded file version

### Problem: File Too Large / Memory Issues

**Symptoms:**
```
MemoryError: Unable to allocate array
```

**Solutions:**
1. This is rare but can happen on systems with limited RAM
2. Close other applications
3. Consider using Docker with memory limits
4. Check if file is corrupted (should be ~25-30 MB, not larger)

---

## Rollback Procedure

If an update causes issues, rollback to a previous version:

```bash
# List available backups
ls -lh backups/

# Restore a specific backup
cp backups/enterprise-attack_20250106_120000.json enterprise-attack.json

# Or restore the most recent backup
cp backups/$(ls -t backups/ | head -1) enterprise-attack.json

# Restart server
python main.py
```

---

## Additional Resources

- **MITRE ATT&CK Website**: https://attack.mitre.org/
- **ATT&CK STIX Data Repository**: https://github.com/mitre-attack/attack-stix-data
- **ATT&CK Python Library**: https://github.com/mitre-attack/mitreattack-python
- **Version History**: https://attack.mitre.org/resources/versions/
- **Working with ATT&CK**: https://attack.mitre.org/resources/working-with-attack/

---

## Notes

- **Backup before updating**: Always create a backup before replacing the data file
- **Test after updating**: Verify the server starts and queries work correctly
- **Keep old versions**: Maintain backups for at least 3 previous versions
- **Document changes**: Note what version you're running and when you updated
- **Monitor MITRE announcements**: Subscribe to ATT&CK updates to know when new versions are released

---

**Last Updated**: 2025-01-06  
**Document Version**: 1.0

