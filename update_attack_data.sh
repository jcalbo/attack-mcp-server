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
    CURRENT_SIZE=$(stat -c%s "$DATA_FILE" 2>/dev/null)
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
        NEW_SIZE=$(stat -c%s "$TEMP_FILE" 2>/dev/null)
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


