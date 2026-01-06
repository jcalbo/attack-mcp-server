#!/usr/bin/env python3
"""
Test Script for MCP Server in STDIO Mode

This script tests the MCP server when running in stdio (standard input/output) mode,
which is the default mode and the one used by Cursor's MCP integration.

In stdio mode:
- The server reads JSON-RPC messages from stdin
- The server writes responses to stdout
- Communication is line-delimited JSON

Usage:
    # Make sure the server is NOT already running
    python3 test_stdio_mode.py

How it works:
1. Spawns the server as a subprocess with python main.py
2. Communicates via stdin/stdout pipes
3. Sends JSON-RPC requests and reads responses
4. Tests all available tools
5. Cleanly shuts down the server

Requirements:
    - Server must not be running already
    - Python 3.7+ 
    - All dependencies installed (uv pip install -r requirements.txt)
"""

import subprocess
import json
import sys
import time
import os
from pathlib import Path

# ANSI color codes for pretty output
GREEN = '\033[0;32m'
RED = '\033[0;31m'
YELLOW = '\033[1;33m'
BLUE = '\033[0;34m'
NC = '\033[0m'  # No Color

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

class MCPStdioClient:
    """
    Simple MCP client that communicates via stdio.
    
    This client spawns the MCP server as a subprocess and communicates
    with it by sending JSON-RPC messages to stdin and reading responses
    from stdout.
    """
    
    def __init__(self, server_script="main.py"):
        """Initialize the client and start the server process"""
        self.server_script = server_script
        self.process = None
        self.message_id = 0
        
    def start(self):
        """Start the MCP server process"""
        print_header("Starting MCP Server in STDIO Mode")
        
        # Check if main.py exists
        if not os.path.exists(self.server_script):
            print_error(f"Server script '{self.server_script}' not found!")
            return False
            
        try:
            # Start the server process
            # stdin=PIPE allows us to send data to the server
            # stdout=PIPE allows us to read data from the server
            # stderr=PIPE allows us to capture error messages
            # text=True means we work with strings, not bytes
            # bufsize=1 means line buffered
            self.process = subprocess.Popen(
                [sys.executable, self.server_script],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
            
            # Give the server a moment to initialize
            time.sleep(1)
            
            # Check if process started successfully
            if self.process.poll() is None:
                print_success("Server process started successfully")
                return True
            else:
                print_error("Server process failed to start")
                stderr = self.process.stderr.read()
                if stderr:
                    print(f"Error: {stderr}")
                return False
                
        except Exception as e:
            print_error(f"Failed to start server: {e}")
            return False
    
    def send_request(self, method, params=None):
        """
        Send a JSON-RPC request to the server.
        
        Args:
            method: The method name (e.g., "initialize", "tools/list")
            params: Optional parameters dictionary
            
        Returns:
            Response dictionary or None if error
        """
        self.message_id += 1
        
        # Build the JSON-RPC request
        request = {
            "jsonrpc": "2.0",
            "id": self.message_id,
            "method": method,
            "params": params or {}
        }
        
        try:
            # Send the request (must be single line, terminated with newline)
            request_json = json.dumps(request)
            self.process.stdin.write(request_json + "\n")
            self.process.stdin.flush()
            
            # Read the response (should be a single line)
            response_line = self.process.stdout.readline()
            
            if not response_line:
                print_error("No response from server")
                return None
                
            # Parse the JSON response
            response = json.loads(response_line)
            return response
            
        except json.JSONDecodeError as e:
            print_error(f"Invalid JSON response: {e}")
            print(f"Response: {response_line[:100]}...")
            return None

    def send_notification(self, method, params=None):
        """
        Send a JSON-RPC notification to the server.

        Notifications do NOT expect a response, so we only write the message
        to stdin and do not attempt to read anything from stdout.

        This is important for methods like 'notifications/initialized', which
        are defined as notifications in the MCP protocol. Waiting for a
        response here would cause the client to hang indefinitely.
        """
        # Build the JSON-RPC notification (no "id" field)
        notification = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params or {}
        }

        try:
            notification_json = json.dumps(notification)
            self.process.stdin.write(notification_json + "\n")
            self.process.stdin.flush()
        except Exception as e:
            print_warning(f"Failed to send notification '{method}': {e}")
        except Exception as e:
            print_error(f"Error communicating with server: {e}")
            return None
    
    def stop(self):
        """Stop the MCP server process"""
        print_header("Stopping MCP Server")
        
        if self.process:
            try:
                # Close stdin to signal the server to shut down
                self.process.stdin.close()
                
                # Wait for the process to terminate (max 5 seconds)
                self.process.wait(timeout=5)
                print_success("Server stopped gracefully")
                
            except subprocess.TimeoutExpired:
                print_warning("Server didn't stop gracefully, terminating...")
                self.process.terminate()
                try:
                    self.process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    print_warning("Force killing server...")
                    self.process.kill()
            
            self.process = None


def test_initialize(client):
    """Test server initialization"""
    print_header("Test 1: Initialize Server")
    
    response = client.send_request("initialize", {
        "protocolVersion": "2024-11-05",
        "capabilities": {},
        "clientInfo": {
            "name": "test-stdio-client",
            "version": "1.0.0"
        }
    })
    
    if response and "result" in response:
        print_success("Server initialized successfully")
        result = response["result"]
        print(f"  Protocol Version: {result.get('protocolVersion')}")
        print(f"  Server Name: {result.get('serverInfo', {}).get('name')}")
        print(f"  Server Version: {result.get('serverInfo', {}).get('version')}")
        
        # Send initialized notification as a fire-and-forget notification.
        # In MCP this method does not produce a response, so we MUST NOT wait
        # for one; otherwise the client will block here.
        client.send_notification("notifications/initialized")
        
        return True
    else:
        print_error("Initialization failed")
        print(f"  Response: {response}")
        return False


def test_list_tools(client):
    """Test listing available tools"""
    print_header("Test 2: List Available Tools")
    
    response = client.send_request("tools/list")
    
    if response and "result" in response:
        tools = response["result"].get("tools", [])
        print_success(f"Found {len(tools)} tools")
        
        for tool in tools:
            print(f"\n  • {tool['name']}")
            print(f"    {tool['description'][:80]}...")
            
        return True
    else:
        print_error("Failed to list tools")
        return False


def test_list_tactics(client):
    """Test the list_tactics tool"""
    print_header("Test 3: List ATT&CK Tactics")
    
    response = client.send_request("tools/call", {
        "name": "list_tactics",
        "arguments": {}
    })
    
    if response and "result" in response:
        # MCP wraps tool results in content; the text field may be either a JSON
        # string or a human-readable representation. We try to parse JSON first
        # and gracefully fall back to printing the raw text if parsing fails.
        content = response["result"]["content"][0]["text"]

        try:
            tactics = json.loads(content)
            print_success(f"Found {len(tactics)} ATT&CK tactics")

            for tactic in tactics[:5]:
                print(f"  • {tactic.get('id', '?')}: {tactic.get('name', '')}")

            if len(tactics) > 5:
                print(f"  ... and {len(tactics) - 5} more")
        except json.JSONDecodeError:
            print_warning("Tactics response is not JSON; showing raw content")
            print(content[:500])

        return True
    else:
        print_error("Failed to list tactics")
        return False


def test_query_technique_by_name(client):
    """Test querying techniques by name (fuzzy search)"""
    print_header("Test 4: Query Techniques by Name (phishing)")
    
    response = client.send_request("tools/call", {
        "name": "query_technique",
        "arguments": {
            "tech_name": "phishing"
        }
    })
    
    if response and "result" in response:
        content = response["result"]["content"][0]["text"]

        try:
            data = json.loads(content)

            if "count" in data and "results" in data:
                print_success(f"Found {data['count']} phishing-related techniques")

                for tech in data["results"][:3]:
                    print(f"\n  • {tech.get('id', '?')}: {tech.get('name', '')}")
                    desc = tech.get("description", "")
                    if desc:
                        print(f"    {desc[:100]}...")

                if data["count"] > 3:
                    print(f"\n  ... and {data['count'] - 3} more techniques")
            else:
                print_warning("Unexpected data format; showing raw JSON")
                print(json.dumps(data, indent=2)[:500])
        except json.JSONDecodeError:
            print_warning("Query-by-name response is not JSON; showing raw content")
            print(content[:500])

        return True
    else:
        print_error("Failed to query techniques")
        return False


def test_query_technique_by_id(client):
    """Test querying a specific technique by ID"""
    print_header("Test 5: Query Technique by ID (T1566)")
    
    response = client.send_request("tools/call", {
        "name": "query_technique",
        "arguments": {
            "technique_id": "T1566"
        }
    })
    
    if response and "result" in response:
        content = response["result"]["content"][0]["text"]

        try:
            technique = json.loads(content)

            print_success(f"Retrieved technique: {technique.get('name', '')}")
            print(f"  ID: {technique.get('id', '?')}")

            platforms = technique.get("platforms") or []
            if platforms:
                print(f"  Platforms: {', '.join(platforms)}")

            kill_chain = technique.get("kill_chain") or []
            if kill_chain:
                print(f"  Kill Chain: {', '.join(kill_chain)}")

            subtechniques = technique.get("subtechniques") or []
            if subtechniques:
                print(f"  Subtechniques: {len(subtechniques)}")
                for sub in subtechniques[:3]:
                    print(f"    - {sub.get('id', '?')}: {sub.get('name', '')}")
        except json.JSONDecodeError:
            print_warning("Query-by-ID response is not JSON; showing raw content")
            print(content[:500])

        return True
    else:
        print_error("Failed to query technique by ID")
        return False


def test_query_mitigations(client):
    """Test querying mitigations for a technique"""
    print_header("Test 6: Query Mitigations (T1566)")
    
    response = client.send_request("tools/call", {
        "name": "query_mitigations",
        "arguments": {
            "technique_id": "T1566"
        }
    })
    
    if response and "result" in response:
        content = response["result"]["content"][0]["text"]

        try:
            mitigations = json.loads(content)

            print_success(f"Found {len(mitigations)} mitigations")

            for mitigation in mitigations[:3]:
                print(f"\n  • {mitigation.get('id', '?')}: {mitigation.get('name', '')}")
                desc = mitigation.get("description", "")
                if desc:
                    print(f"    {desc[:80]}...")

            if len(mitigations) > 3:
                print(f"\n  ... and {len(mitigations) - 3} more mitigations")
        except json.JSONDecodeError:
            print_warning("Mitigations response is not JSON; showing raw content")
            print(content[:500])

        return True
    else:
        print_error("Failed to query mitigations")
        return False


def test_server_info(client):
    """Test getting server information"""
    print_header("Test 7: Get Server Information")
    
    response = client.send_request("tools/call", {
        "name": "server_info",
        "arguments": {}
    })
    
    if response and "result" in response:
        content = response["result"]["content"][0]["text"]
        info = json.loads(content)
        
        print_success("Server information retrieved")
        print(f"  Project: {info['project']['name']} v{info['project']['version']}")
        print(f"  MCP Library: v{info['mcp']['library_version']}")
        
        if "attack_dataset" in info:
            dataset = info["attack_dataset"]
            if "attack_spec_version" in dataset:
                print(f"  ATT&CK Dataset: v{dataset['attack_spec_version']}")
            if "spec_version" in dataset:
                print(f"  STIX Version: {dataset['spec_version']}")
                
        if "git" in info and "commit_id" in info["git"]:
            print(f"  Git Commit: {info['git']['commit_id'][:8]}")
            
        return True
    else:
        print_error("Failed to get server info")
        return False


def main():
    """Main test execution"""
    print_header("MCP Server STDIO Mode Test Suite")
    print("This script tests the MCP server running in stdio mode")
    print("(the default mode used by Cursor's MCP integration)")
    
    # Initialize client and start server
    client = MCPStdioClient()
    
    if not client.start():
        print_error("Failed to start server. Exiting.")
        sys.exit(1)
    
    # Track test results
    tests_passed = 0
    tests_failed = 0
    
    # Run all tests
    tests = [
        ("Initialize", test_initialize),
        ("List Tools", test_list_tools),
        ("List Tactics", test_list_tactics),
        ("Query by Name", test_query_technique_by_name),
        ("Query by ID", test_query_technique_by_id),
        ("Query Mitigations", test_query_mitigations),
        ("Server Info", test_server_info),
    ]
    
    for test_name, test_func in tests:
        try:
            if test_func(client):
                tests_passed += 1
            else:
                tests_failed += 1
        except Exception as e:
            print_error(f"Test '{test_name}' raised exception: {e}")
            tests_failed += 1
            import traceback
            traceback.print_exc()
    
    # Stop the server
    client.stop()
    
    # Print summary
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
        print_success("All tests passed! 🎉")
        print("\nThe MCP server is working correctly in stdio mode.")
        print("You can now use it with Cursor's MCP integration!")
        sys.exit(0)
    else:
        print_error(f"{tests_failed} test(s) failed")
        print("\nPlease check the errors above and fix any issues.")
        sys.exit(1)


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

