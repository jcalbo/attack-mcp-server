# Testing Guide for ATT&CK MCP Server

This guide explains how to test the MCP server in both **stdio mode** and **HTTP/SSE mode**.

## Overview

The ATT&CK MCP server can run in two modes:

1. **STDIO Mode** (Default) - Used by Cursor and other MCP clients
2. **HTTP/SSE Mode** - For remote access and HTTP-based integrations

We provide two separate test scripts, one for each mode.

---

## Test Script 1: STDIO Mode Testing

### File: `test_stdio_mode.py`

Tests the server in stdio (standard input/output) mode, which is the default mode and the one used by Cursor.

### When to Use

- ✅ Testing the server as Cursor uses it
- ✅ Verifying all tools work correctly
- ✅ Automated testing in CI/CD
- ✅ Full end-to-end functionality testing

### How It Works

1. Spawns the server as a subprocess (`python main.py`)
2. Communicates via stdin/stdout pipes
3. Sends JSON-RPC requests to stdin
4. Reads JSON-RPC responses from stdout
5. Tests all 6 ATT&CK query tools
6. Cleanly shuts down the server

### Prerequisites

```bash
# Install dependencies
uv pip install -r requirements.txt

# Make sure server is NOT already running
# (the test script will start it automatically)
```

### Usage

```bash
# Simple: Just run it
python3 test_stdio_mode.py

# Or make it executable and run directly
chmod +x test_stdio_mode.py
./test_stdio_mode.py
```

### What It Tests

1. ✅ **Initialize** - Server startup and session establishment
2. ✅ **List Tools** - Tool discovery (6 tools)
3. ✅ **List Tactics** - Query all 14 ATT&CK tactics
4. ✅ **Query by Name** - Fuzzy search for "phishing" techniques
5. ✅ **Query by ID** - Get details for technique T1566
6. ✅ **Query Mitigations** - Get mitigations for T1566
7. ✅ **Server Info** - Get version and dataset information

### Expected Output

```
============================================================
MCP Server STDIO Mode Test Suite
============================================================

============================================================
Starting MCP Server in STDIO Mode
============================================================
✓ Server process started successfully

============================================================
Test 1: Initialize Server
============================================================
✓ Server initialized successfully
  Protocol Version: 2024-11-05
  Server Name: ATT&CK_Query_Service
  Server Version: 2.1

[... more tests ...]

============================================================
Test Summary
============================================================
Total Tests: 7
Passed: 7
Failed: 0

✓ All tests passed! 🎉

The MCP server is working correctly in stdio mode.
You can now use it with Cursor's MCP integration!
```

### Troubleshooting

**Problem: "Server script 'main.py' not found!"**
- Solution: Run the script from the project root directory

**Problem: "Server process failed to start"**
- Check that dependencies are installed
- Ensure Python 3.7+ is being used
- Check that `enterprise-attack.json` exists

**Problem: Tests timeout or hang**
- Make sure no other instance of the server is running
- Check if port conflicts exist
- Try restarting your terminal

---

## Test Script 2: HTTP/SSE Mode Testing

### File: `test_http_sse_mode.py`

Tests the server in HTTP mode with Server-Sent Events (SSE) support.

### When to Use

- ✅ Testing HTTP endpoint availability
- ✅ Verifying server can handle HTTP requests
- ✅ Checking discovery endpoints (initialize, tools/list, etc.)
- ✅ Understanding HTTP mode limitations

### How It Works

1. Connects to running HTTP server (must be started separately)
2. Tests HTTP/JSON-RPC endpoints
3. Verifies server responds correctly
4. Explains SSE architecture and limitations
5. Provides guidance for full implementation

### Prerequisites

```bash
# Install requests library
pip install requests

# Or use uv
uv pip install requests
```

### Usage

**Step 1: Start the server in HTTP mode**
```bash
# Terminal 1
python main.py --mode http --host 127.0.0.1 --port 8081
```

**Step 2: Run the test script**
```bash
# Terminal 2
python3 test_http_sse_mode.py

# Or
chmod +x test_http_sse_mode.py
./test_http_sse_mode.py
```

### What It Tests

1. ✅ **Server Connectivity** - Can we reach the HTTP server?
2. ✅ **Initialize Endpoint** - HTTP session establishment
3. ✅ **List Tools** - Discover available tools via HTTP
4. ✅ **List Resources** - Check resources endpoint
5. ✅ **List Prompts** - Check prompts endpoint

### What It Explains

- ⚠️ **SSE Architecture** - How SSE works for tool execution
- ⚠️ **Implementation Complexity** - Why SSE is complex
- ⚠️ **Tool Capabilities** - What each tool does
- ⚠️ **Recommendations** - Best approaches for different use cases

### Expected Output

```
============================================================
MCP Server HTTP/SSE Mode Test Suite
============================================================

============================================================
Test 0: Server Connectivity
============================================================
✓ Server is reachable at http://127.0.0.1:8081/
  Status code: 200

============================================================
Test 1: Initialize Endpoint
============================================================
✓ Server initialized successfully
  Protocol: 2024-11-05
  Server: ATT&CK_Query_Service v2.1

[... more tests ...]

============================================================
HTTP/SSE Mode Architecture
============================================================

[Detailed explanation of SSE architecture]

============================================================
Test Summary
============================================================
Total Tests: 5
Passed: 5
Failed: 0

✓ All HTTP endpoint tests passed! 🎉

The MCP server's HTTP mode is working correctly.
Basic discovery endpoints (initialize, tools/list, etc.) are functional.

⚠ Note: Tool execution requires SSE implementation or stdio mode
```

### Important Notes

#### HTTP Mode Limitations

The HTTP mode **does NOT** support direct tool execution via simple POST requests. 

**What Works:**
- ✅ Server discovery (`initialize`)
- ✅ Tool listing (`tools/list`)
- ✅ Resource listing (`resources/list`)
- ✅ Prompt listing (`prompts/list`)

**What Requires SSE:**
- ⚠️ Tool execution (`tools/call`)
- ⚠️ Resource reading (`resources/read`)
- ⚠️ Prompt retrieval (`prompts/get`)

#### Why SSE is Complex

Server-Sent Events require:
1. Maintaining long-lived HTTP connections
2. Handling event streams (`text/event-stream`)
3. Session management with `session_id`
4. Async request/response correlation
5. Connection recovery mechanisms

**This is why we recommend stdio mode for most use cases!**

---

## Comparison: STDIO vs HTTP/SSE Mode

| Feature | STDIO Mode | HTTP/SSE Mode |
|---------|-----------|---------------|
| **Setup** | Easy - just run | Moderate - need HTTP client |
| **Tool Execution** | ✅ Full support | ⚠️ Requires SSE |
| **Testing** | ✅ test_stdio_mode.py | ✅ test_http_sse_mode.py |
| **Cursor Integration** | ✅ Native support | ❌ Not supported |
| **Remote Access** | ❌ Local only | ✅ Network accessible |
| **Complexity** | Low | High (for tool calls) |
| **Use Case** | Local AI clients | Remote integrations |
| **Recommended For** | Cursor, local tools | Advanced users only |

---

## Quick Test Commands

### Test STDIO Mode (Recommended)
```bash
# One command - starts server and tests it
python3 test_stdio_mode.py
```

### Test HTTP Mode
```bash
# Terminal 1: Start server
python main.py --mode http --host 127.0.0.1 --port 8081

# Terminal 2: Test it
python3 test_http_sse_mode.py
```

---

## Troubleshooting Both Scripts

### Common Issues

**Import Error: No module named 'requests'**
```bash
pip install requests
# or
uv pip install requests
```

**Connection Refused**
- For stdio: Make sure no server is already running
- For HTTP: Make sure server is started with correct host/port

**JSON Decode Errors**
- Check server logs for errors
- Ensure `enterprise-attack.json` is valid
- Try restarting the server

**Tests Hang**
- Kill any stuck server processes: `pkill -f "python main.py"`
- Check for port conflicts: `lsof -i :8081`
- Restart your terminal

### Getting Help

If tests fail:
1. Check server logs (stdout/stderr)
2. Verify dependencies are installed
3. Ensure `enterprise-attack.json` exists and is valid
4. Try running server manually first
5. Check for firewall/network issues (HTTP mode only)

---

## CI/CD Integration

### STDIO Mode (Recommended for CI)

```yaml
# Example GitHub Actions
- name: Test MCP Server
  run: |
    pip install -r requirements.txt
    python3 test_stdio_mode.py
```

### HTTP Mode (For Integration Tests)

```yaml
# Example GitHub Actions
- name: Start MCP Server
  run: |
    python main.py --mode http --host 127.0.0.1 --port 8081 &
    sleep 5  # Wait for server to start
    
- name: Test HTTP Endpoints
  run: python3 test_http_sse_mode.py
```

---

## Next Steps

After successful testing:

1. **For Cursor Integration:**
   - Configure `~/.cursor/mcp.json` with stdio mode
   - Restart Cursor
   - Ask questions about ATT&CK techniques

2. **For Programmatic Use:**
   - Use `test_stdio_mode.py` as a template
   - Start server as subprocess
   - Send/receive JSON-RPC via stdin/stdout

3. **For HTTP Integration:**
   - Study SSE implementation requirements
   - Use MCP client library if available
   - Or stick with stdio mode (simpler!)

---

## Additional Resources

- **README.md** - General project information
- **UPDATE_ATTACK_MATRIX.md** - How to update ATT&CK data
- **main.py** - Server source code
- **MITRE ATT&CK** - https://attack.mitre.org/

---

**Happy Testing! 🎉**

If you encounter issues not covered here, please check the server logs and GitHub issues.

