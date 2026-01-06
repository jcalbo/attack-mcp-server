# attAck-mcp-server

This project is an MCP (Model Context Protocol) server for querying ATT&CK (Adversarial Tactics, Techniques, and Common Knowledge) techniques and tactics. It provides a way to access and retrieve information about various attack techniques and tactics used by adversaries.

## Tools

The server provides the following tools:

*   **query\_technique:**  This tool allows you to query ATT&CK techniques by ID or name.
    *   **Arguments:**
        *   `technique_id` (string, optional): The ID of the technique to query.
        *   `tech_name` (string, optional): The name (or partial name) of the technique to query. Supports fuzzy name search.
    *   **Example:**
        - Query by ID:
        ```json
        {
          "technique_id": "T1059.001"
        }
        ```
        - Fuzzy search by name:
        ```json
        {
          "tech_name": "phishing"
        }
        ```
*   **search\_technique\_full:**  Query all detailed information about attack techniques by technique ID or name. The returned data includes ID, name, description, applicable platforms, Kill Chain phases, references, sub-techniques, and mitigations. Name search returns a dictionary in the format `{ "results": [...], "count": N }`, where `results` is a list of complete data for matching techniques.
    *   **Arguments:**
        *   `technique_id` (string, optional): The technique ID to query.
        *   `tech_name` (string, optional): Technique name keyword, supports fuzzy matching.
    *   **Example:**
        - Query by ID:
        ```json
        {
          "technique_id": "T1059.001"
        }
        ```
        - Fuzzy search by name:
        ```json
        {
          "tech_name": "phishing"
        }
        ```
*   **query\_mitigations:** Query mitigations for a technique
    *   **Arguments:**
        *   `technique_id` (string, required): The technique ID to query
    *   **Example:**
        ```json
        {
          "technique_id": "T1059.001"
        }
        ```
*   **query\_detections:** Query detection methods for a technique
    *   **Arguments:**
        *   `technique_id` (string, required): The technique ID to query
    *   **Example:**
        ```json
        {
          "technique_id": "T1059.001"
        }
        ```
*   **list\_tactics:** This tool allows you to retrieve a list of all ATT&CK tactics.
    *   **Arguments:** None
*   **server_info:** Returns server and dataset version, maintainer, and Git information.
    *   **Arguments:** None
    *   **Example:**
        ```json
        {}
        ```

## Usage

To use this MCP server, you need to have an MCP client configured to connect to it. Once connected, you can use the provided tools to query ATT&CK techniques and tactics.

## MCP Client Configuration Guide

### 1. Local stdio method (recommended for Smithery/local integration)

- Run directly:
  ```bash
  python main.py
  ```
- The program will automatically select stdio mode (default or `ATTACK_MCP_MODE=stdio`), suitable for clients such as Smithery and Cursor that support local MCP stdio.
- Configure the MCP client service type as "local/stdio", no need to specify a port.
- Applicable scenarios: Smithery automation, CI/CD, local AI Agent integration.

### 2. HTTP/Streamable method (remote/development/debugging)

- Switch mode using CLI parameters:
  ```bash
  python main.py --mode http --host 0.0.0.0 --port 8081 --log-level info
  ```
- Or control via environment variables:
  ```bash
  export ATTACK_MCP_MODE=http
  export ATTACK_MCP_HOST=0.0.0.0   # Optional, defaults to 0.0.0.0 or $HOST
  export ATTACK_MCP_PORT=8081      # Optional, defaults to 8081 or $PORT
  export ATTACK_MCP_LOG_LEVEL=info # Optional, defaults to info
  python main.py
  ```
- After running, the service is exposed via streamable HTTP. Configure the client service type as "http", with an address like `http://127.0.0.1:8081/mcp`.
- Remote deployment (such as Smithery Cloud) typically provides `PORT` or `MCP_TRANSPORT` environment variables, and you can directly run `python main.py` to use HTTP. For runtime environments with values such as `streaming`, `streamable`, `streamable-http`, `streamable HTTP transport`, or `stdioNotSupported`, the program will automatically fall back to HTTP mode without additional configuration.
- Container platforms like Smithery communicate the listening port via `PORT` (default 8081); the program will automatically read this value and listen on `0.0.0.0:$PORT`.

- **Tool names**: `query_technique`, `search_technique_full`, `query_mitigations`, `query_detections`, `list_tactics`, `server_info`
- **Parameter examples**:
  - Query technique by ID:
    ```json
    {
      "technique_id": "T1059.001"
    }
    ```
  - Fuzzy search technique by name:
    ```json
    {
      "tech_name": "phishing"
    }
    ```
  - Use `search_technique_full` to get complete detailed information about a technique:
    ```json
    {
      "tech_name": "phishing"
    }
    ```
  - Query technique mitigations:
    ```json
    {
      "technique_id": "T1059.001"
    }
    ```
  - Query technique detection methods:
    ```json
    {
      "technique_id": "T1059.001"
    }
    ```
  - Query tactics list:
    ```json
    {}
    ```
  - Query server and dataset information:
    ```json
    {}
    ```

> For specific client configuration methods, please refer to your MCP client documentation and fill in the above service address and tool names in the corresponding locations.

## Installation

1.  Clone this repository.
2.  Install the required dependencies using `pip install -r requirements.txt`.
3.  Configure the MCP server in your MCP client.

## ATT&CK

ATT&CK is a curated knowledge base and model for cyber adversary behavior, reflecting the various phases of an adversary's attack lifecycle and the platforms they are known to target. ATT&CK is useful for understanding security risks against any specific technology or organization.

## Quick Start

### Method 1: Run directly with Python script (recommended for development/debugging)

1. Install dependencies (recommended in a virtual environment):
   ```bash
   pip install -r requirements.txt
   ```
2. Ensure the enterprise-attack.json dataset is in the project root directory.
3. Start the service (default stdio mode, suitable for local client integration):
   ```bash
   python main.py
   ```
4. If you need to provide the service via HTTP, explicitly select the mode:
   ```bash
   python main.py --mode http --host 127.0.0.1 --port 8081
   ```

### Method 2: Recommended for production (Docker deployment)

#### Docker
1. Build image:
   ```bash
   docker build -t attack-mcp-server .
   ```
2. Run container:
   ```bash
   docker run -p 8081:8081 attack-mcp-server
   ```

---

## API Description
- /query_technique - Query attack technique details by ID or name (supports fuzzy name search)
- /search_technique_full - Query complete detailed information about attack techniques by ID or name (name search returns a list of matching techniques, including sub-techniques and mitigations)
- /query_mitigations - Query mitigations for a specified technique
- /query_detections - Query detection methods for a specified technique
- /list_tactics - Get all ATT&CK tactic classifications
- /server_info - Returns service version, dataset version, and Git information

---

For any issues, please contact the maintainer.
