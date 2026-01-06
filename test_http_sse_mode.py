#!/usr/bin/env python3
"""
Test Script for MCP Server in HTTP/SSE Mode

This script tests the MCP server when running in HTTP mode with Server-Sent Events (SSE).

In HTTP/SSE mode:
- The server listens on an HTTP port (default: 8081)
- Discovery endpoints use simple HTTP POST with JSON-RPC
- Tool execution requires:
  1. Establishing an SSE connection at /sse
  2. Sending messages via POST to /messages/
  3. Receiving responses via the SSE stream

Usage:
    # Terminal 1: Start the server in HTTP mode
    python main.py --mode http --host 127.0.0.1 --port 8081
    
    # Terminal 2: Run this test script
    python3 test_http_sse_mode.py

How it works:
1. Tests basic HTTP/JSON-RPC endpoints (initialize, tools/list, etc.)
2. These work with simple POST requests
3. Explains SSE endpoint limitations for tool execution
4. Provides guidance for full SSE implementation

Requirements:
    - Server must be running in HTTP mode
    - Python 3.7+
    - requests library (pip install requests)
"""

import requests
import json
import sys
import time

# ANSI color codes for pretty output
GREEN = '\033[0;32m'
RED = '\033[0;31m'
YELLOW = '\033[1;33m'
BLUE = '\033[0;34m'
NC = '\033[0m'  # No Color

# Configuration
BASE_URL = "http://127.0.0.1:8081/"
SSE_URL = "http://127.0.0.1:8081/sse"
MESSAGES_URL = "http://127.0.0.1:8081/messages/"

def print_header(text):
    """Print a formatted header"""
    print(f"\n{BLUE}{'=' * 60}{NC}")
    print(f"{BLUE}{text}{NC}")
    print(f"{BLUE}{'=' * 60}{NC}")

def print_success(text):
    """Print success message"""
    print(f"{GREEN}✓{NC} {text}")

def print_error(text):
    """Print error message"""
    print(f"{RED}✗{NC} {text}")

def print_warning(text):
    """Print warning message"""
    print(f"{YELLOW}⚠{NC} {text}")

def print_info(text):
    """Print info message"""
    print(f"  {text}")


def test_server_reachable():
    """Test if the server is running and reachable"""
    print_header("Test 0: Server Connectivity")
    
    try:
        # Try to connect to the base URL
        response = requests.get(BASE_URL, timeout=2)
        print_success(f"Server is reachable at {BASE_URL}")
        print_info(f"Status code: {response.status_code}")
        return True
    except requests.exceptions.ConnectionError:
        print_error(f"Cannot connect to server at {BASE_URL}")
        print_info("Make sure the server is running with:")
        print_info("  python main.py --mode http --host 127.0.0.1 --port 8081")
        return False
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        return False


def test_initialize():
    """
    Test the initialize endpoint.
    
    This establishes the MCP session and returns server capabilities.
    This works with simple HTTP POST requests.
    """
    print_header("Test 1: Initialize Endpoint")
    
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2024-11-05",
            "capabilities": {},
            "clientInfo": {
                "name": "test-http-client",
                "version": "1.0.0"
            }
        }
    }
    
    try:
        response = requests.post(BASE_URL, json=payload, timeout=5)
        result = response.json()
        
        if "result" in result:
            print_success("Server initialized successfully")
            server_info = result["result"]
            print_info(f"Protocol: {server_info.get('protocolVersion')}")
            print_info(f"Server: {server_info.get('serverInfo', {}).get('name')} "
                      f"v{server_info.get('serverInfo', {}).get('version')}")
            
            # Check capabilities
            capabilities = server_info.get('capabilities', {})
            print_info(f"Capabilities: {list(capabilities.keys())}")
            
            return True
        else:
            print_error("Initialize failed")
            print_info(f"Response: {result}")
            return False
            
    except Exception as e:
        print_error(f"Request failed: {e}")
        return False


def test_list_tools():
    """
    Test the tools/list endpoint.
    
    This returns all available tools (query functions).
    This works with simple HTTP POST requests.
    """
    print_header("Test 2: List Tools Endpoint")
    
    payload = {
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/list",
        "params": {}
    }
    
    try:
        response = requests.post(BASE_URL, json=payload, timeout=5)
        result = response.json()
        
        if "result" in result:
            tools = result["result"].get("tools", [])
            print_success(f"Found {len(tools)} tools")
            
            print_info("\nAvailable ATT&CK Query Tools:")
            for tool in tools:
                print(f"\n  • {GREEN}{tool['name']}{NC}")
                print(f"    {tool['description'][:70]}...")
                
                # Show required parameters
                schema = tool.get('inputSchema', {})
                required = schema.get('required', [])
                if required:
                    print(f"    Required params: {', '.join(required)}")
                else:
                    print(f"    Optional params: {', '.join(schema.get('properties', {}).keys())}")
            
            return True
        else:
            print_error("Failed to list tools")
            print_info(f"Response: {result}")
            return False
            
    except Exception as e:
        print_error(f"Request failed: {e}")
        return False


def test_resources_list():
    """
    Test the resources/list endpoint.
    
    Resources are additional data sources. This server doesn't define any,
    which is normal. This endpoint works with simple HTTP POST.
    """
    print_header("Test 3: List Resources Endpoint")
    
    payload = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "resources/list",
        "params": {}
    }
    
    try:
        response = requests.post(BASE_URL, json=payload, timeout=5)
        result = response.json()
        
        if "result" in result:
            resources = result["result"].get("resources", [])
            
            if resources:
                print_success(f"Found {len(resources)} resources")
                for res in resources:
                    print_info(f"  - {res.get('name')}: {res.get('uri')}")
            else:
                print_success("No resources defined (this is normal)")
                print_info("This server provides tools, not resources")
            
            return True
        else:
            print_error("Failed to list resources")
            return False
            
    except Exception as e:
        print_error(f"Request failed: {e}")
        return False


def test_prompts_list():
    """
    Test the prompts/list endpoint.
    
    Prompts are pre-defined prompt templates. This server doesn't define any,
    which is normal. This endpoint works with simple HTTP POST.
    """
    print_header("Test 4: List Prompts Endpoint")
    
    payload = {
        "jsonrpc": "2.0",
        "id": 4,
        "method": "prompts/list",
        "params": {}
    }
    
    try:
        response = requests.post(BASE_URL, json=payload, timeout=5)
        result = response.json()
        
        if "result" in result:
            prompts = result["result"].get("prompts", [])
            
            if prompts:
                print_success(f"Found {len(prompts)} prompts")
                for prompt in prompts:
                    print_info(f"  - {prompt.get('name')}: {prompt.get('description')}")
            else:
                print_success("No prompts defined (this is normal)")
                print_info("This server provides direct tool access")
            
            return True
        else:
            print_error("Failed to list prompts")
            return False
            
    except Exception as e:
        print_error(f"Request failed: {e}")
        return False


def explain_sse_limitations():
    """
    Explain the limitations and requirements for SSE tool execution.
    
    The HTTP mode supports discovery endpoints easily, but tool execution
    requires proper SSE (Server-Sent Events) handling which is complex.
    """
    print_header("HTTP/SSE Mode Architecture")
    
    print(f"""
{GREEN}What Works in HTTP Mode:{NC}

  ✓ Server connectivity checks
  ✓ initialize - Establish MCP session
  ✓ tools/list - Discover available tools
  ✓ resources/list - List resources
  ✓ prompts/list - List prompts

{YELLOW}What Requires SSE (Complex):{NC}

  ⚠ tools/call - Execute ATT&CK queries
  ⚠ resources/read - Read resource content
  ⚠ prompts/get - Get prompt content

{BLUE}SSE Architecture:{NC}

  1. Client establishes SSE connection: GET {SSE_URL}
  2. Server returns session_id in response headers
  3. Client sends messages: POST {MESSAGES_URL}?session_id=...
  4. Server sends responses via SSE stream
  5. Client must handle:
     - Keeping SSE connection alive
     - Correlating requests/responses
     - Handling connection drops

{YELLOW}Implementation Complexity:{NC}

  • SSE requires maintaining long-lived HTTP connections
  • Need to handle event streams (text/event-stream)
  • Must implement proper session management
  • Requires async/concurrent request handling
  • Complex error recovery mechanisms

{GREEN}Recommended Approach:{NC}

  For full ATT&CK querying capability:
  
  Option 1 (Easiest): Use STDIO mode
    • python main.py  (default stdio mode)
    • Connect via Cursor's MCP integration
    • All tools work seamlessly
    • No complex networking
  
  Option 2 (Advanced): Implement full SSE client
    • Use MCP client library (mcp package)
    • Handle SSE connection management
    • Good for programmatic integration
    
  Option 3 (Simple queries): Use stdio mode with subprocess
    • See test_stdio_mode.py for example
    • Start server, send JSON-RPC via stdin
    • Read responses from stdout
    • Simpler than SSE for automation

{BLUE}Example SSE Flow:{NC}

  # Simplified pseudo-code
  1. sse_conn = connect_sse('{SSE_URL}')
  2. session_id = get_session_id(sse_conn)
  3. post_message('{MESSAGES_URL}', session_id, request)
  4. response = read_from_sse_stream(sse_conn)
  5. keep connection alive...

""")


def explain_tool_capabilities():
    """Explain what each tool does and how to use them"""
    print_header("ATT&CK Query Tools Reference")
    
    print(f"""
{GREEN}1. query_technique{NC}
   Query techniques by ID or name (fuzzy search)
   
   By ID:
     {{"technique_id": "T1566"}}
   
   By Name:
     {{"tech_name": "phishing"}}
   
   Returns: Technique details with ID, name, description, platforms

{GREEN}2. search_technique_full{NC}
   Like query_technique but includes mitigations
   
   Usage: Same as query_technique
   Returns: Complete details including mitigations

{GREEN}3. query_mitigations{NC}
   Get mitigation strategies for a technique
   
   Usage:
     {{"technique_id": "T1566"}}
   
   Returns: List of mitigation IDs, names, descriptions

{GREEN}4. query_detections{NC}
   Get detection methods for a technique
   
   Usage:
     {{"technique_id": "T1566"}}
   
   Returns: Data sources and detection strategies

{GREEN}5. list_tactics{NC}
   List all 14 ATT&CK tactics
   
   Usage:
     {{}}  (no arguments)
   
   Returns: All tactics with IDs, names, descriptions

{GREEN}6. server_info{NC}
   Get server and dataset version information
   
   Usage:
     {{}}  (no arguments)
   
   Returns: Version info, dataset version, git commit

{BLUE}To actually use these tools:{NC}
  • Use stdio mode (test_stdio_mode.py)
  • Or use Cursor's MCP integration
  • Or implement full SSE client
""")


def print_summary(tests_passed, tests_failed):
    """Print test summary and recommendations"""
    print_header("Test Summary")
    
    total = tests_passed + tests_failed
    print(f"Total Tests: {total}")
    print(f"{GREEN}Passed: {tests_passed}{NC}")
    
    if tests_failed > 0:
        print(f"{RED}Failed: {tests_failed}{NC}")
    else:
        print(f"Failed: 0")
    
    print()
    
    if tests_failed == 0:
        print_success("All HTTP endpoint tests passed! 🎉")
        print()
        print("The MCP server's HTTP mode is working correctly.")
        print("Basic discovery endpoints (initialize, tools/list, etc.) are functional.")
        print()
        print_warning("Note: Tool execution requires SSE implementation or stdio mode")
        print()
        print("Next steps:")
        print("  • For full testing: Use test_stdio_mode.py")
        print("  • For production: Use stdio mode with Cursor")
        print("  • For HTTP integration: Implement SSE client")
    else:
        print_error(f"{tests_failed} test(s) failed")
        print()
        print("Please check:")
        print("  • Is the server running in HTTP mode?")
        print("  • Is it listening on 127.0.0.1:8081?")
        print("  • Check server logs for errors")


def main():
    """Main test execution"""
    print_header("MCP Server HTTP/SSE Mode Test Suite")
    print("This script tests the MCP server running in HTTP mode")
    print("with Server-Sent Events (SSE) support")
    print()
    print("Server should be started with:")
    print("  python main.py --mode http --host 127.0.0.1 --port 8081")
    
    # Track test results
    tests_passed = 0
    tests_failed = 0
    
    # Run connectivity test first
    if not test_server_reachable():
        print()
        print_error("Cannot reach server. Please start it first.")
        sys.exit(1)
    
    tests_passed += 1
    
    # Run HTTP endpoint tests
    tests = [
        ("Initialize", test_initialize),
        ("List Tools", test_list_tools),
        ("List Resources", test_resources_list),
        ("List Prompts", test_prompts_list),
    ]
    
    for test_name, test_func in tests:
        try:
            if test_func():
                tests_passed += 1
            else:
                tests_failed += 1
        except Exception as e:
            print_error(f"Test '{test_name}' raised exception: {e}")
            tests_failed += 1
            import traceback
            traceback.print_exc()
    
    # Explain SSE and tool capabilities
    explain_sse_limitations()
    explain_tool_capabilities()
    
    # Print summary
    print_summary(tests_passed, tests_failed)
    
    # Exit with appropriate code
    sys.exit(0 if tests_failed == 0 else 1)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nTest interrupted by user.")
        sys.exit(130)
    except Exception as e:
        print_error(f"Unexpected error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


