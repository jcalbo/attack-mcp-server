# Import core libraries
from mcp.server.fastmcp import FastMCP
from mcp.server.sse import SseServerTransport
from mitreattack.stix20 import MitreAttackData
from fastapi import HTTPException
from starlette.middleware.cors import CORSMiddleware
from starlette.applications import Starlette
from starlette.routing import Mount, Route
from starlette.types import Receive, Scope, Send
import uvicorn
import argparse
import sys
import json
from typing import Optional, List
import asyncio
import logging
import os
from urllib.parse import parse_qs, unquote, urlencode

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize MCP server
logger.info("Initializing MCP server...")
PROJECT_VERSION = "2.1"
PROJECT_NAME = "ATT&CK_Query_Service"
PROJECT_DESCRIPTION = "Provides query service for MITRE ATT&CK techniques, tactics, and mitigations"
MESSAGE_ENDPOINT_PATH = "/messages/"

mcp = FastMCP(
    name=PROJECT_NAME,
    description=PROJECT_DESCRIPTION,
    version=PROJECT_VERSION,
    message_path=MESSAGE_ENDPOINT_PATH,
)

attack_data = None
TECH_CACHE = None
TECH_NAME_CACHE = None
attack_data_lock = asyncio.Lock()


def read_commit_hash(repo_root: str) -> Optional[str]:
    """Read the current commit hash from the `.git` directory without invoking Git."""
    git_dir = os.path.join(repo_root, ".git")
    head_file = os.path.join(git_dir, "HEAD")
    if not os.path.exists(head_file):
        return None

    with open(head_file, "r") as f:
        ref_line = f.read().strip()

    if ref_line.startswith("ref:"):
        ref_path = os.path.join(git_dir, ref_line.split(":", 1)[1].strip())
        if os.path.exists(ref_path):
            with open(ref_path, "r") as f:
                return f.read().strip()
        return None
    else:
        return ref_line

async def ensure_attack_data_loaded():
    global attack_data, TECH_CACHE, TECH_NAME_CACHE
    if attack_data is None or TECH_CACHE is None or TECH_NAME_CACHE is None:
        async with attack_data_lock:
            if attack_data is None or TECH_CACHE is None or TECH_NAME_CACHE is None:
                logger.info("Loading ATT&CK dataset for the first time, may take a few seconds...")
                data_path = os.path.join(os.path.dirname(__file__), "enterprise-attack.json")
                attack_data = MitreAttackData(data_path)
                TECH_CACHE = {t.external_references[0].external_id: t for t in attack_data.get_techniques()}
                TECH_NAME_CACHE = {tid: tech.name.lower() for tid, tech in TECH_CACHE.items()}
                logger.info(f"Successfully loaded {len(TECH_CACHE)} technique entries")

# Core query tools
@mcp.tool(
    name="query_technique",
    description="Query ATT&CK technique details by exact technique ID or fuzzy technique name search. ID query returns full data for a single technique including ID, name, description, platforms, kill chain phases, references, and subtechniques. Name search returns a summary list of matching techniques with ID, name, and short description."
)
async def query_attack_technique(
    technique_id: Optional[str] = None, 
    tech_name: Optional[str] = None
):
    """
    Query ATT&CK attack techniques by provided technique ID or technique name.

    When `technique_id` is provided (e.g., "T1059.001"), performs an exact match query.
    On success, returns detailed information for that technique, including: ID, name, description, applicable platforms, 
    Kill Chain phases, related references, and subtechnique list (if any).
    If the ID is invalid or not found, returns a dictionary containing error information.

    When `tech_name` is provided (e.g., "phishing"), performs a fuzzy match search.
    Returns a dictionary containing a summary list of techniques, where each entry contains the technique's ID, name, 
    and short description. Also returns the count of matching results.

    Args:
        technique_id (Optional[str]): The ATT&CK technique ID to query. If provided, ID-based exact query takes priority.
        tech_name (Optional[str]): Keywords in the ATT&CK technique name for fuzzy search. Used for searching if `technique_id` is not provided.

    Returns:
        dict: 
            - If ID query is successful, returns a dictionary containing complete technique details.
            - If name search, returns a dictionary in the format {"results": [...], "count": N}, where "results" is a technique summary list and "count" is the number of results.
            - If parameters are invalid (e.g., both not provided) or an internal error occurs during the query, may return a dictionary containing an "error" key or raise HTTPException.
    """
    await ensure_attack_data_loaded()
    logger.info(f"Received query request - ID: {technique_id}, Name: {tech_name}")
    try:
        if technique_id:
            # ID exact query logic
            if technique_id.upper() not in TECH_CACHE:
                logger.warning(f"Technique ID not found: {technique_id}")
                return {"error": f"Technique ID {technique_id} not found"}
            
            tech = TECH_CACHE[technique_id.upper()]
            logger.info(f"Successfully queried technique: {tech.name}")
            return format_technique_data(tech)
            
        elif tech_name:
            # Name fuzzy search logic
            results = []
            search_term = tech_name.lower()
            for tid, name_lower in TECH_NAME_CACHE.items():
                if search_term in name_lower:
                    tech = TECH_CACHE[tid]
                    results.append({
                        "id": tid,
                        "name": tech.name,
                        "description": tech.description[:150] + "..."  # Summary display
                    })
            logger.info(f"Name search '{tech_name}' found {len(results)} results")
            return {"results": results, "count": len(results)}
            
        else:
            logger.error("Request missing required parameters")
            raise HTTPException(status_code=400, detail="Must provide ID or name parameter")
            
    except Exception as e:
        logger.error(f"Error occurred during query: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")

def format_technique_data(tech, include_mitigations: bool = False):
    """Standardize technique data format"""
    data = {
        "id": tech.external_references[0].external_id,
        "name": tech.name,
        "description": tech.description,
        "platforms": tech.x_mitre_platforms,
        "kill_chain": [phase.phase_name for phase in tech.kill_chain_phases],
        "references": [
            {
                "source": ref.source_name,
                "url": getattr(ref, "url", None)
            } for ref in tech.external_references
        ]
    }

    # Add subtechnique information
    # Use the technique's STIX ID to get subtechniques
    subtechniques = attack_data.get_subtechniques_of_technique(tech.id)
    if subtechniques:
        data["subtechniques"] = [{
            "id": st["object"].external_references[0].external_id,
            "name": st["object"].name
        } for st in subtechniques]

    if include_mitigations:
        mitigations = attack_data.get_mitigations_mitigating_technique(tech.id)
        if mitigations:
            data["mitigations"] = [{
                "id": m["object"].external_references[0].external_id,
                "name": m["object"].name,
                "description": m["object"].description,
            } for m in mitigations]

    return data

@mcp.tool(
    name="search_technique_full",
    description="Query comprehensive details of ATT&CK techniques by exact ID or fuzzy name search. Returns full information for matching techniques, including ID, name, description, platforms, kill chain phases, references, subtechniques, and mitigations. ID query returns single technique; name search returns list with count."
)
async def search_technique_full(
    technique_id: Optional[str] = None,
    tech_name: Optional[str] = None,
):
    """Query and return complete information about ATT&CK techniques.

    - When ``technique_id`` is provided (e.g., ``"T1059.001"``), performs exact match and returns complete details for that technique.
    - When ``tech_name`` is provided, performs fuzzy match and returns a list of complete details for all matching techniques.

    Each technique detail returned contains the following fields:
    ``id``, ``name``, ``description``, ``platforms``, ``kill_chain``, ``references``, ``subtechniques`` (if any), and ``mitigations`` (if any).

    Args:
        technique_id (Optional[str]): The ATT&CK technique ID to query. If provided, ID query takes priority.
        tech_name (Optional[str]): Keyword for fuzzy search in technique names.

    Returns:
        dict: 
            - Returns a dictionary with complete details for a single technique when ID query is successful.
            - Returns ``{"results": [...], "count": N}`` for name search, where ``results`` is a list of complete technique details and ``count`` is the number of matches.
    """
    await ensure_attack_data_loaded()
    logger.info(f"Received detailed query request - ID: {technique_id}, Name: {tech_name}")
    try:
        if technique_id:
            if technique_id.upper() not in TECH_CACHE:
                logger.warning(f"Technique ID not found: {technique_id}")
                return {"error": f"Technique ID {technique_id} not found"}

            tech = TECH_CACHE[technique_id.upper()]
            logger.info(f"Successfully queried technique: {tech.name}")
            return format_technique_data(tech, include_mitigations=True)

        elif tech_name:
            results = []
            search_term = tech_name.lower()
            for tid, name_lower in TECH_NAME_CACHE.items():
                if search_term in name_lower:
                    tech = TECH_CACHE[tid]
                    results.append(format_technique_data(tech, include_mitigations=True))
            logger.info(f"Name search '{tech_name}' returned {len(results)} results")
            return {"results": results, "count": len(results)}

        else:
            logger.error("Request missing required parameters")
            raise HTTPException(status_code=400, detail="Must provide ID or name parameter")

    except Exception as e:
        logger.error(f"Error occurred during query: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Query failed: {str(e)}")

@mcp.tool(
    name="query_mitigations",
    description="Query the list of mitigations related to a specific ATT&CK technique ID. Returns ID, name, and description for each applicable mitigation."
)
async def query_mitigations(technique_id: str):
    """
    Query and return all related mitigations for a specified ATT&CK technique ID.

    Args:
        technique_id (str): The ATT&CK technique ID to query mitigations for (e.g., "T1059.001"). ID must be an exact match.

    Returns:
        list: A list containing mitigation objects. Each object contains "id", "name", and "description".
              If the technique ID is invalid or not found, returns a dictionary containing an "error" key, e.g.: {"error": "Technique ID TXXXX not found"}.
    """
    await ensure_attack_data_loaded()
    if technique_id.upper() not in TECH_CACHE:
        return {"error": f"Technique ID {technique_id} not found"}
    
    tech = TECH_CACHE[technique_id.upper()]
    mitigations = attack_data.get_mitigations_mitigating_technique(tech.id)
    return [{
        "id": m["object"].external_references[0].external_id,
        "name": m["object"].name,
        "description": m["object"].description
    } for m in mitigations]

@mcp.tool(
    name="query_detections",
    description="Query detection methods or data components associated with an ATT&CK technique ID. Returns the source (data component name) and description for each relevant detection."
)
async def query_detections(technique_id: str):
    """
    Query and return all related data components for a specified ATT&CK technique ID, which can be used to detect the application of that technique.

    Args:
        technique_id (str): The ATT&CK technique ID to query detection methods for (e.g., "T1059.001"). ID must be an exact match.

    Returns:
        list: A list containing detection data component objects. Each object contains "source" (data component name) and "description".
              If the technique ID is invalid or not found, returns a dictionary containing an "error" key, e.g.: {"error": "Technique ID TXXXX not found"}.
    """
    await ensure_attack_data_loaded()
    if technique_id.upper() not in TECH_CACHE:
        return {"error": f"Technique ID {technique_id} not found"}
    
    tech = TECH_CACHE[technique_id.upper()]
    detections = attack_data.get_datacomponents_detecting_technique(tech.id)
    return [{
        "source": d["object"].name,
        "description": d["object"].description
    } for d in detections]

# Additional feature: tactics list query
@mcp.tool(
    name="list_tactics",
    description="Retrieve and list all tactics defined in the MITRE ATT&CK framework. Provides ID, name, and description for each tactic."
)
async def get_all_tactics():
    """
    Retrieve and return a list of all tactics defined in the MITRE ATT&CK framework.

    Args:
        None

    Returns:
        list: A list containing tactic objects. Each object contains "id", "name", and "description".
    """
    await ensure_attack_data_loaded()
    logger.info("Retrieving all tactics list")
    tactics = [{
        "id": t.external_references[0].external_id,
        "name": t.name,
        "description": t.description
    } for t in attack_data.get_tactics()]
    logger.info(f"Returning {len(tactics)} tactics")
    return tactics


@mcp.tool(
    name="server_info",
    description="Returns information about the project, MCP library version, ATT&CK dataset versions, and Git status."
)
async def server_info():
    """Get service and dataset version, maintainer, and Git information."""
    import importlib.metadata

    info = {
        "intro": "Provides project, MCP library, ATT&CK dataset and git version details.",
        "project": {
            "name": PROJECT_NAME,
            "version": PROJECT_VERSION,
            "description": PROJECT_DESCRIPTION,
            "maintainer": "Alex louis <ycliu912@126.com>",
        },
        "mcp": {
            "library_version": importlib.metadata.version("mcp"),
        },
        "attack_dataset": {},
        "git": {},
    }

    try:
        data_path = os.path.join(os.path.dirname(__file__), "enterprise-attack.json")
        with open(data_path, "r") as f:
            data = json.load(f)
        info["attack_dataset"] = {
            "spec_version": data.get("spec_version"),
            "attack_spec_version": data.get("objects", [{}])[0].get("x_mitre_attack_spec_version"),
        }
    except Exception as e:
        info["attack_dataset"] = {"error": str(e)}

    commit_id = read_commit_hash(os.path.dirname(__file__))
    if commit_id:
        info["git"] = {"commit_id": commit_id}
    else:
        info["git"] = {"error": "git metadata not found"}

    return info

def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="ATT&CK Query Service")
    parser.add_argument(
        "--version",
        action="store_true",
        help="Display version information and exit",
    )
    parser.add_argument(
        "--mode",
        choices=["http", "stdio"],
        default=None,
        help="Select run mode: http or stdio. Default will be based on environment variables or fall back to stdio.",
    )
    parser.add_argument(
        "--host",
        default=None,
        help="Host address to listen on in HTTP mode (default: 0.0.0.0 or $HOST)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8081,
        help="Port to listen on in HTTP mode (default: 8081)",
    )
    parser.add_argument(
        "--log-level",
        default="info",
        help="Log level in HTTP mode (default: info)",
    )
    return parser.parse_args(argv)

def normalize_mode(cli_mode: Optional[str]) -> str:
    """Resolve the execution mode from CLI arguments and environment variables.

    Some remote runtimes (for example Smithery) require an HTTP/SSE transport and
    communicate this requirement through the ``MCP_TRANSPORT`` environment
    variable.  Historically only ``"stdio"`` and ``"http"`` were supported, but
    new values such as ``"streaming"`` or ``"streamable"`` are now emitted.  To
    avoid hard failures we normalise a wider range of aliases to one of the two
    execution modes supported by the server.
    """

    env_mode = (
        os.getenv("ATTACK_MCP_MODE")
        or os.getenv("TRANSPORT")
        or os.getenv("MCP_TRANSPORT")
    )
    raw_mode = (cli_mode or env_mode or "").strip().lower()

    def _canonicalise(value: str) -> str:
        """Return a normalised key containing only lowercase alpha-numerics."""

        return "".join(ch for ch in value if ch.isalnum())

    canonical_mode = _canonicalise(raw_mode)

    mode_aliases = {
        "": None,
        "stdio": "stdio",
        "http": "http",
        "https": "http",
        "sse": "http",
        "stream": "http",
        "streaming": "http",
        "streamable": "http",
        "streamablehttp": "http",
        "streamablehttptransport": "http",
        "streamablehttps": "http",
        "httpstreaming": "http",
        "stdionotsupported": "http",
    }

    if raw_mode in mode_aliases:
        resolved_mode = mode_aliases[raw_mode]
    else:
        resolved_mode = mode_aliases.get(canonical_mode)

    if not resolved_mode:
        # If the canonical form still contains hints of http/streaming we fall
        # back to the HTTP server.  This allows values such as "streamable-http"
        # or "streamable http" to work without having to list every variant.
        if canonical_mode:
            if "http" in canonical_mode or "sse" in canonical_mode or "stream" in canonical_mode:
                resolved_mode = "http"
            elif "stdio" in canonical_mode:
                resolved_mode = "stdio"

    if raw_mode and resolved_mode is None:
        raise ValueError(
            f"Unsupported mode '{raw_mode}'. Use 'stdio' or 'http'."
        )

    if resolved_mode:
        return resolved_mode

    # No explicit mode was provided. Default to HTTP when a port hint is
    # available (common on remote deployments), otherwise fall back to stdio.
    if (
        os.getenv("ATTACK_MCP_PORT")
        or os.getenv("PORT")
        or os.getenv("SMITHERY_PORT")
    ):
        return "http"

    return "stdio"


def resolve_host(cli_host: Optional[str]) -> str:
    return (
        cli_host
        or os.getenv("ATTACK_MCP_HOST")
        or os.getenv("HOST")
        or "0.0.0.0"
    )


def resolve_port(cli_port: Optional[int]) -> int:
    if cli_port is not None:
        return cli_port

    for env_var in ("ATTACK_MCP_PORT", "PORT", "SMITHERY_PORT"):
        value = os.getenv(env_var)
        if value:
            try:
                return int(value)
            except ValueError:
                raise ValueError(f"Environment variable {env_var} value '{value}' is not a valid port number") from None

    return 8081


def resolve_log_level(cli_log_level: Optional[str]) -> str:
    return (cli_log_level or os.getenv("ATTACK_MCP_LOG_LEVEL") or "info").lower()


def main(argv: Optional[List[str]] = None) -> None:
    args = parse_args(argv)

    if args.version:
        print(f"{PROJECT_NAME} v{PROJECT_VERSION}")
        sys.exit(0)

    try:
        mode = normalize_mode(args.mode)
        host = resolve_host(args.host)
        port = resolve_port(args.port)
        log_level = resolve_log_level(args.log_level)
    except ValueError as exc:
        logger.error(str(exc))
        sys.exit(2)

    logger.info("Startup mode: %s", mode)

    if mode == "stdio":
        mcp.run()
        return

    app = create_http_app()
    uvicorn.run(
        app=app,
        host=host,
        port=port,
        log_level=log_level,
    )


def create_http_app():
    """Create the FastMCP HTTP application with permissive CORS headers."""

    sse_transport = SseServerTransport(MESSAGE_ENDPOINT_PATH)

    async def handle_sse(request):
        async with sse_transport.connect_sse(
            request.scope,
            request.receive,
            request._send,  # type: ignore[attr-defined]
        ) as streams:
            await mcp._mcp_server.run(  # type: ignore[attr-defined]
                streams[0],
                streams[1],
                mcp._mcp_server.create_initialization_options(),  # type: ignore[attr-defined]
            )

    async def handle_smithery_jsonrpc(request):
        """Handle Smithery's JSON-RPC requests, bypassing SSE session requirements"""
        from starlette.responses import JSONResponse
        import json
        from starlette.responses import Response
        
        try:
            body = await request.body()
            data = json.loads(body)
            
            # Handle JSON-RPC requests directly, without going through SSE transport
            logger.info(f"Handling Smithery JSON-RPC request: {data.get('method', 'unknown')}")
            logger.info("Processing JSON-RPC method: %s", data.get("method"))
            
            # Here we need to directly call MCP server methods
            # This is a simplified implementation, actual applications may require more complex handling
            if data.get("method") == "initialize":
                response = {
                    "jsonrpc": "2.0",
                    "id": data.get("id"),
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {
                            "experimental": {},
                            "prompts": {"listChanged": False},
                            "resources": {"subscribe": False, "listChanged": False},
                            # Mark tool list as updated, prompting client to actively fetch available tools
                            "tools": {"listChanged": True}
                        },
                        "serverInfo": {
                            "name": PROJECT_NAME,
                            "version": PROJECT_VERSION
                        }
                    }
                }
                return JSONResponse(response)
            elif data.get("method") == "tools/list":
                response = {
                    "jsonrpc": "2.0",
                    "id": data.get("id"),
                    "result": {"tools": [
                        {
                            "name": "query_technique",
                            "description": "Query ATT&CK technique details by exact technique ID or fuzzy technique name search. ID query returns full data for a single technique including ID, name, description, platforms, kill chain phases, references, and subtechniques. Name search returns a summary list of matching techniques with ID, name, and short description.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "technique_id": {"type": "string", "description": "The ATT&CK technique ID to query (e.g., 'T1059.001'). If provided, performs exact ID query first."},
                                    "tech_name": {"type": "string", "description": "Keyword for fuzzy search in ATT&CK technique names (e.g., 'phishing'). Used if no technique_id is provided."}
                                },
                                "required": []
                            }
                        },
                        {
                            "name": "search_technique_full",
                            "description": "Query comprehensive details of ATT&CK techniques by exact ID or fuzzy name search. Returns full information for matching techniques, including ID, name, description, platforms, kill chain phases, references, subtechniques, and mitigations. ID query returns single technique; name search returns list with count.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "technique_id": {"type": "string", "description": "The ATT&CK technique ID for exact query (e.g., 'T1059.001'). Prioritized if provided."},
                                    "tech_name": {"type": "string", "description": "Keyword for fuzzy search in technique names."}
                                },
                                "required": []
                            }
                        },
                        {
                            "name": "query_mitigations",
                            "description": "Query the list of mitigations related to a specific ATT&CK technique ID. Returns ID, name, and description for each applicable mitigation.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "technique_id": {"type": "string", "description": "The ATT&CK technique ID to query mitigations for (e.g., 'T1059.001'). Must be an exact match."}
                                },
                                "required": ["technique_id"]
                            }
                        },
                        {
                            "name": "query_detections",
                            "description": "Query detection methods or data components associated with an ATT&CK technique ID. Returns the source (data component name) and description for each relevant detection.",
                            "inputSchema": {
                                "type": "object",
                                "properties": {
                                    "technique_id": {"type": "string", "description": "The ATT&CK technique ID to query detections for (e.g., 'T1059.001'). Must be an exact match."}
                                },
                                "required": ["technique_id"]
                            }
                        },
                        {
                            "name": "list_tactics",
                            "description": "Retrieve and list all tactics defined in the MITRE ATT&CK framework. Provides ID, name, and description for each tactic.",
                            "inputSchema": {"type": "object", "properties": {}, "required": []}
                        },
                        {
                            "name": "server_info",
                            "description": "Returns information about the project, MCP library version, ATT&CK dataset versions, and Git status.",
                            "inputSchema": {"type": "object", "properties": {}, "required": []}
                        }
                    ]}
                }
                return JSONResponse(response)
            elif data.get("method") == "resources/list":
                response = {
                    "jsonrpc": "2.0",
                    "id": data.get("id"),
                    "result": {"resources": []}
                }
                return JSONResponse(response)
            elif data.get("method") == "prompts/list":
                response = {
                    "jsonrpc": "2.0",
                    "id": data.get("id"),
                    "result": {"prompts": []}
                }
                return JSONResponse(response)
            elif data.get("method") in {"initialized", "notifications/initialized"}:
                """Acknowledge initialization notifications without returning a body."""
                return Response(status_code=204)
            else:
                # For other methods, return error
                response = {
                    "jsonrpc": "2.0",
                    "id": data.get("id"),
                    "error": {
                        "code": -32601,
                        "message": "Method not found"
                    }
                }
                return JSONResponse(response)
                
        except Exception as e:
            logger.error(f"Error handling Smithery JSON-RPC request: {e}")
            response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32603,
                    "message": "Internal error"
                }
            }
            return JSONResponse(response)

    logger.info("Creating HTTP app with routes: /sse, /smithery (POST), / (POST), %s", MESSAGE_ENDPOINT_PATH)

    app = Starlette(
        debug=mcp.settings.debug,
        routes=[
            Route("/sse", endpoint=handle_sse),
            Route("/smithery", endpoint=handle_smithery_jsonrpc, methods=["POST"]),
            Route("/", endpoint=handle_smithery_jsonrpc, methods=["POST"]),
            Route("/mcp", endpoint=handle_smithery_jsonrpc, methods=["POST"]),
            Mount(MESSAGE_ENDPOINT_PATH, app=sse_transport.handle_post_message),
        ],
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=["mcp-session-id", "mcp-protocol-version"],
        max_age=86400,
    )

    return MessageEndpointAliasMiddleware(app, MESSAGE_ENDPOINT_PATH)


class MessageEndpointAliasMiddleware:
    """ASGI middleware that rewrites HTTP scope paths for message aliases.

    Some MCP clients encode the ``/messages/`` path multiple times or fall back
    to posting messages to ``/`` with only a ``session_id`` query parameter.  The
    FastMCP transport expects requests to target the canonical ``/messages/``
    endpoint, so this middleware normalises the incoming path and forwards the
    request to the expected route without requiring the client to be
    implementation-aware.
    """

    def __init__(self, app, message_path: str):
        self._app = app
        self._message_path = self._ensure_trailing_slash(message_path)

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        scope_type = scope.get("type")
        if scope_type != "http":
            await self._app(scope, receive, send)
            return

        method = scope.get("method") or ""
        path = scope.get("path", "")
        query_string = scope.get("query_string", b"")
        logger.info(
            "HTTP request received: method=%s path='%s' query='%s'",
            method,
            path or "/",
            query_string.decode("utf-8", "ignore") if isinstance(query_string, (bytes, bytearray)) else query_string,
        )
        logger.info("Request details - Path: %s, Method: %s, Headers: %s", path, method, dict(scope.get("headers", [])))

        # If it's a root path JSON-RPC request, forward directly to app (no rewrite)
        if self._is_root_jsonrpc_request(scope):
            logger.info("Directly handling root JSON-RPC request without rewrite")
            await self._app(scope, receive, send)
            return

        if self._should_rewrite(scope):
            patched_scope = dict(scope)
            patched_scope["path"] = self._message_path
            patched_scope["raw_path"] = self._message_path.encode()
            
            # If it's a JSON-RPC request without session_id, auto-generate one and create virtual session
            if self._is_jsonrpc_request(scope) and not self._has_session_identifier(scope):
                import uuid
                session_id = str(uuid.uuid4())
                logger.info(f"Auto-generating session_id for JSON-RPC request: {session_id}")
                
                # Create virtual SSE session for JSON-RPC request
                self._create_virtual_session(session_id)
                
                # Add session_id to query parameters
                query_string = scope.get("query_string", b"")
                if query_string:
                    params = parse_qs(query_string.decode("utf-8", "ignore"), keep_blank_values=True)
                else:
                    params = {}
                params["session_id"] = [session_id]
                new_query_string = urlencode(params, doseq=True).encode()
                patched_scope["query_string"] = new_query_string
                logger.info(f"Added session_id to query string: {new_query_string.decode()}")
            
            logger.info(
                "Rewriting message alias '%s' to '%s'",
                scope.get("path"),
                self._message_path,
            )
            await self._app(patched_scope, receive, send)
            return

        logger.debug(
            "Forwarding request without rewrite: method=%s path='%s'",
            method,
            path or "/",
        )
        await self._app(scope, receive, send)

    def _should_rewrite(self, scope: Scope) -> bool:
        path = scope.get("path", "")
        if not path and scope.get("raw_path"):
            try:
                path = scope["raw_path"].decode("utf-8", "ignore")
            except Exception:
                path = ""

        normalized = self._normalize_path(path)

        if normalized == self._message_path:
            return True

        if normalized.rstrip("/") == self._message_path.rstrip("/"):
            return True

        if normalized == "/":
            method = (scope.get("method") or "").upper()
            if method == "POST":
                # Check if this is a JSON-RPC request (like from Smithery)
                if self._is_jsonrpc_request(scope):
                    logger.info("Skipping rewrite for root JSON-RPC request")
                    return False
                # Check if it has session identifier
                elif self._has_session_identifier(scope):
                    logger.debug(
                        "Rewriting session request '%s %s' to message endpoint '%s'",
                        method,
                        scope.get("path", "/"),
                        self._message_path,
                    )
                    return True

        if normalized == "/mcp":
            logger.info("Handling /mcp request - checking for rewrite")
            return False  # Skip rewrite for /mcp

        return False

    def _normalize_path(self, path: str) -> str:
        candidate = path or "/"

        for _ in range(5):
            decoded = unquote(candidate)
            if decoded == candidate:
                break
            candidate = decoded

        candidate = candidate.replace("\\", "/")

        if not candidate.startswith("/"):
            candidate = f"/{candidate}"

        while "//" in candidate:
            candidate = candidate.replace("//", "/")

        if candidate != "/" and not candidate.endswith("/"):
            candidate = f"{candidate}/"

        return candidate

    def _is_jsonrpc_request(self, scope: Scope) -> bool:
        """Check if this is a JSON-RPC request by examining headers and content type."""
        headers = scope.get("headers") or []
        for key, value in headers:
            if key.decode("utf-8", "ignore").lower() == "content-type":
                content_type = value.decode("utf-8", "ignore").lower()
                if "application/json" in content_type:
                    return True
        return False

    def _is_root_jsonrpc_request(self, scope: Scope) -> bool:
        """Check if this is a JSON-RPC request to the root path."""
        path = scope.get("path", "")
        method = (scope.get("method") or "").upper()
        is_jsonrpc = self._is_jsonrpc_request(scope)
        
        logger.info("JSON-RPC detection - Path: %s, Method: %s, Content-Type check: %s", path, method, is_jsonrpc)
        
        return (
            path == "/" and 
            method == "POST" and 
            is_jsonrpc
        )

    async def _handle_root_jsonrpc(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Handle JSON-RPC requests to the root path directly."""
        from starlette.responses import JSONResponse
        import json
        
        # Read request body
        body = b""
        while True:
            message = await receive()
            if message["type"] == "http.request":
                body += message.get("body", b"")
                if not message.get("more_body", False):
                    break
            elif message["type"] == "http.disconnect":
                return
        
        try:
            data = json.loads(body.decode("utf-8"))
            logger.info("Route matched for JSON-RPC - Method: %s, Body length: %d", data.get('method'), len(body))
            logger.info(f"Handling root JSON-RPC request: {data.get('method', 'unknown')}")
            
            if data.get("method") == "initialize":
                response = {
                    "jsonrpc": "2.0",
                    "id": data.get("id"),
                    "result": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {
                            "experimental": {},
                            "prompts": {"listChanged": False},
                            "resources": {"subscribe": False, "listChanged": False},
                            "tools": {"listChanged": True}
                        },
                        "serverInfo": {
                            "name": PROJECT_NAME,
                            "version": PROJECT_VERSION
                        }
                    }
                }
            else:
                response = {
                    "jsonrpc": "2.0",
                    "id": data.get("id"),
                    "error": {
                        "code": -32601,
                        "message": "Method not found"
                    }
                }
            
            # 发送响应
            response_body = json.dumps(response).encode("utf-8")
            await send({
                "type": "http.response.start",
                "status": 200,
                "headers": [
                    [b"content-type", b"application/json"],
                    [b"content-length", str(len(response_body)).encode()],
                ],
            })
            await send({
                "type": "http.response.body",
                "body": response_body,
            })
            
        except Exception as e:
            logger.error(f"Error handling root JSON-RPC request: {e}")
            error_response = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {
                    "code": -32603,
                    "message": "Internal error"
                }
            }
            error_body = json.dumps(error_response).encode("utf-8")
            await send({
                "type": "http.response.start",
                "status": 500,
                "headers": [
                    [b"content-type", b"application/json"],
                    [b"content-length", str(len(error_body)).encode()],
                ],
            })
            await send({
                "type": "http.response.body",
                "body": error_body,
            })

    def _has_session_identifier(self, scope: Scope) -> bool:
        query_string = scope.get("query_string", b"")
        if query_string:
            params = parse_qs(query_string.decode("utf-8", "ignore"), keep_blank_values=True)
            if params.get("session_id") or params.get("sessionId"):
                return True

        headers = scope.get("headers") or []
        for key, value in headers:
            if key.decode("utf-8", "ignore").lower() == "mcp-session-id" and value:
                return True

        return False

    def _create_virtual_session(self, session_id: str) -> None:
        """Create virtual SSE session for JSON-RPC request"""
        import uuid
        from anyio.streams.memory import MemoryObjectSendStream, MemoryObjectReceiveStream
        import anyio
        import mcp.types as types
        
        # Create virtual streams
        read_stream_writer, read_stream = anyio.create_memory_object_stream(0)
        
        # Add virtual session to SSE transport's session dictionary
        # We need to access the SSE transport instance to add the session
        # This is a temporary solution to create virtual session for JSON-RPC requests
        logger.info(f"Creating virtual session for JSON-RPC request: {session_id}")
        
        # Note: This is a simplified implementation, actual applications may require more complex session management
        # Here we only log, actual session creation is handled by SSE transport layer
        pass

    @staticmethod
    def _ensure_trailing_slash(path: str) -> str:
        if not path.startswith("/"):
            path = f"/{path}"
        if not path.endswith("/"):
            path = f"{path}/"
        return path


if __name__ == "__main__":
    main()
