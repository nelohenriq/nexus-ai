"""Tool Registry - Dynamic tool loading, registration, and execution."""

import asyncio
import logging
from typing import Optional, Dict, Any, Callable, Awaitable, List
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class ToolPermission(Enum):
    """Tool permission levels."""

    NONE = "none"
    READ = "read"
    WRITE = "write"
    EXECUTE = "execute"
    ADMIN = "admin"


@dataclass
class ToolSpec:
    """Specification for a tool."""

    name: str
    description: str
    parameters: Dict[str, Any]
    permission: ToolPermission = ToolPermission.EXECUTE
    timeout: float = 30.0


@dataclass
class ToolResult:
    """Result from tool execution."""

    success: bool
    result: Any = None
    error: Optional[str] = None
    execution_time_ms: float = 0.0


class ToolRegistry:
    """Tool registry for dynamic tool loading, registration, and execution."""

    def __init__(self, sandbox_enabled: bool = False):
        self._tools: Dict[str, ToolSpec] = {}
        self._handlers: Dict[str, Callable] = {}
        self.sandbox_enabled = sandbox_enabled
        self._sandbox = None

    def register_tool(self, spec: ToolSpec) -> None:
        """Register a tool."""
        self._tools[spec.name] = spec
        logger.info(f"Registered tool: {spec.name}")

    def register_handler(
        self,
        tool_name: str,
        handler: Callable[..., Awaitable[Any]],
    ) -> None:
        """Register a handler for a tool."""
        self._handlers[tool_name] = handler

    def unregister_tool(self, tool_name: str) -> bool:
        """Unregister a tool."""
        if tool_name in self._tools:
            del self._tools[tool_name]
            self._handlers.pop(tool_name, None)
            return True
        return False

    def get_tool_spec(self, tool_name: str) -> Optional[ToolSpec]:
        """Get tool specification."""
        return self._tools.get(tool_name)

    def get_tools_json(self) -> List[Dict[str, Any]]:
        """Get all tools as JSON Schema for LLM."""
        tools = []
        for name, spec in self._tools.items():
            tools.append(
                {
                    "type": "function",
                    "function": {
                        "name": name,
                        "description": spec.description,
                        "parameters": spec.parameters,
                    },
                }
            )
        return tools

    async def execute(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        user_permission: ToolPermission = ToolPermission.EXECUTE,
    ) -> ToolResult:
        """Execute a tool."""
        import time

        start_time = time.time()

        spec = self._tools.get(tool_name)
        if not spec:
            return ToolResult(success=False, error=f"Tool not found: {tool_name}")

        if user_permission.value < spec.permission.value:
            return ToolResult(success=False, error=f"Permission denied for tool: {tool_name}")

        handler = self._handlers.get(tool_name)
        if not handler:
            return ToolResult(success=False, error=f"No handler for tool: {tool_name}")

        try:
            if asyncio.iscoroutinefunction(handler):
                result = await handler(**arguments)
            else:
                result = handler(**arguments)

            execution_time = (time.time() - start_time) * 1000

            return ToolResult(
                success=True,
                result=result,
                execution_time_ms=execution_time,
            )

        except asyncio.TimeoutError:
            return ToolResult(
                success=False,
                error=f"Tool execution timed out after {spec.timeout}s",
                execution_time_ms=(time.time() - start_time) * 1000,
            )
        except Exception as e:
            logger.error(f"Tool execution failed: {e}")
            return ToolResult(
                success=False,
                error=str(e),
                execution_time_ms=(time.time() - start_time) * 1000,
            )

    def list_tools(self) -> List[str]:
        """List all registered tool names."""
        return list(self._tools.keys())


def create_builtin_tools() -> ToolRegistry:
    """Create registry with built-in tools."""
    registry = ToolRegistry()

    # Handlers
    async def echo_handler(message: str = "") -> str:
        return f"Echo: {message}"

    async def calculate_handler(expression: str) -> str:
        try:
            import json

            result = eval(expression, {"__builtins__": {}, "json": json}, {})
            return str(result)
        except Exception as e:
            return f"Error: {str(e)}"

    async def time_handler() -> str:
        from datetime import datetime

        return datetime.now().isoformat()

    async def read_file_handler(path: str) -> str:
        try:
            from pathlib import Path

            file_path = Path(path).expanduser()
            if not file_path.exists():
                return f"Error: File not found: {path}"
            content = file_path.read_text(encoding="utf-8")
            if len(content) > 5000:
                return content[:5000] + "\n... (truncated)"
            return content
        except Exception as e:
            return f"Error reading file: {str(e)}"

    async def list_directory_handler(path: str = ".") -> str:
        try:
            from pathlib import Path

            dir_path = Path(path).expanduser()
            if not dir_path.exists():
                return f"Error: Directory not found: {path}"
            if not dir_path.is_dir():
                return f"Error: Not a directory: {path}"
            items = []
            for item in dir_path.iterdir():
                item_type = "dir" if item.is_dir() else "file"
                items.append(f"{item.name} ({item_type})")
            return "\n".join(items) if items else "Empty directory"
        except Exception as e:
            return f"Error listing directory: {str(e)}"

    async def search_web_handler(query: str, limit: int = 5) -> str:
        """Search the web using Tavily or DuckDuckGo."""
        import aiohttp
        import urllib.parse
        import re
        import os

        tavily_key = os.environ.get("TAVILY_API_KEY", "")

        # Check .env file if not in env
        if not tavily_key:
            from pathlib import Path

            env_path = Path.home() / ".nexus" / ".env"
            if env_path.exists():
                for line in env_path.read_text().splitlines():
                    if "TAVILY_API_KEY" in line:
                        tavily_key = line.split("=")[1].strip()

        if tavily_key:
            # Use Tavily API
            url = "https://api.tavily.com/search"
            headers = {"Content-Type": "application/json"}
            data = {"api_key": tavily_key, "query": query, "max_results": limit}

            try:
                async with aiohttp.ClientSession() as session:
                    async with session.post(
                        url, json=data, timeout=aiohttp.ClientTimeout(total=15), headers=headers
                    ) as resp:
                        if resp.status == 200:
                            result = await resp.json()
                            results = result.get("results", [])
                            if results:
                                output = [f"Search results for '{query}' (Tavily):"]
                                for i, r in enumerate(results[:limit], 1):
                                    title = r.get("title", "No title")
                                    content = r.get("content", "No content")
                                    url = r.get("url", "")
                                    output.append(f"{i}. {title}")
                                    output.append(f"   {content[:150]}...")
                                    output.append(f"   {url}")
                                return "\n".join(output)
            except Exception as e:
                pass

        # Fallback: DuckDuckGo HTML
        encoded_query = urllib.parse.quote(query)
        url = f"https://html.duckduckgo.com/html/?q={encoded_query}"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Encoding": "gzip, deflate",
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    url, timeout=aiohttp.ClientTimeout(total=15), headers=headers
                ) as resp:
                    if resp.status != 200:
                        return f"Search failed with status {resp.status}"

                    try:
                        text = await resp.text()
                    except Exception:
                        body = await resp.read()
                        text = body.decode("utf-8", errors="replace")

                    results = []
                    title_pattern = r'<a class="result__a"[^>]*>([^<]+)</a>'
                    titles = re.findall(title_pattern, text)
                    snippet_pattern = r'<a class="result__snippet"[^>]*>([^<]+)</a>'
                    snippets = re.findall(snippet_pattern, text)

                    for i, (title, snippet) in enumerate(zip(titles[:limit], snippets[:limit])):
                        results.append(f"{i + 1}. {title.strip()}")
                        if snippet.strip():
                            results.append(f"   {snippet.strip()[:100]}")

                    if results:
                        return f"Search results for '{query}':\n" + "\n".join(results)

                    clean = re.sub(r"<[^>]+>", " ", text)
                    clean = re.sub(r"\s+", " ", clean).strip()
                    split_lines = clean.split(".")
                    lines = [
                        l.strip()
                        for l in split_lines
                        if query.lower() in l.lower() and 30 < len(l) < 200
                    ]

                    if lines:
                        return f"Results for '{query}':\n" + "\n".join(
                            [f"• {l[:120]}" for l in lines[:limit]]
                        )

                    return f"No results found for '{query}'"

        except aiohttp.ClientError as e:
            return f"Connection error: {str(e)}"
        except Exception as e:
            return f"Search error: {str(e)}"

    async def http_request_handler(
        url: str, method: str = "GET", data: str = None, headers: str = None
    ) -> str:
        """Make an HTTP request."""
        import aiohttp
        import json

        try:
            req_headers = {}
            if headers:
                try:
                    req_headers = json.loads(headers)
                except:
                    req_headers = {"Content-Type": "application/json"}

            async with aiohttp.ClientSession() as session:
                if method == "GET":
                    async with session.get(
                        url, timeout=aiohttp.ClientTimeout(total=30), headers=req_headers
                    ) as resp:
                        text = await resp.text()
                        return f"Status: {resp.status}\n\n{text[:2000]}"
                elif method == "POST":
                    async with session.post(
                        url,
                        json=json.loads(data) if data else {},
                        timeout=aiohttp.ClientTimeout(total=30),
                        headers=req_headers,
                    ) as resp:
                        text = await resp.text()
                        return f"Status: {resp.status}\n\n{text[:2000]}"
                else:
                    return f"Unsupported method: {method}"
        except Exception as e:
            return f"HTTP error: {str(e)}"

    async def git_handler(
        operation: str, repo: str = ".", message: str = None, file: str = None
    ) -> str:
        """Run git operations."""
        import subprocess
        import os
        from pathlib import Path

        try:
            repo_path = Path(repo).expanduser()
            if not repo_path.exists():
                return f"Error: Repository not found: {repo}"

            if operation == "status":
                result = subprocess.run(
                    ["git", "status", "-s"], cwd=repo_path, capture_output=True, text=True
                )
                return result.stdout or "No changes"

            elif operation == "log":
                result = subprocess.run(
                    ["git", "log", "--oneline", "-10"],
                    cwd=repo_path,
                    capture_output=True,
                    text=True,
                )
                return result.stdout or "No commits"

            elif operation == "diff" and file:
                result = subprocess.run(
                    ["git", "diff", file], cwd=repo_path, capture_output=True, text=True
                )
                return result.stdout[:2000] or "No changes"

            elif operation == "commit" and message:
                # Stage all
                subprocess.run(["git", "add", "-A"], cwd=repo_path, capture_output=True)
                result = subprocess.run(
                    ["git", "commit", "-m", message], cwd=repo_path, capture_output=True, text=True
                )
                return result.stdout or result.stderr or "Committed"

            elif operation == "push":
                result = subprocess.run(
                    ["git", "push"], cwd=repo_path, capture_output=True, text=True
                )
                return result.stdout or result.stderr or "Pushed"

            elif operation == "pull":
                result = subprocess.run(
                    ["git", "pull"], cwd=repo_path, capture_output=True, text=True
                )
                return result.stdout or result.stderr or "Pulled"

            else:
                return f"Unsupported operation: {operation}. Use: status, log, diff, commit, push, pull"

        except FileNotFoundError:
            return "Error: git not installed"
        except Exception as e:
            return f"Git error: {str(e)}"

    # Register handlers
    registry.register_handler("echo", echo_handler)
    registry.register_handler("calculate", calculate_handler)
    registry.register_handler("time", time_handler)
    registry.register_handler("read_file", read_file_handler)
    registry.register_handler("list_directory", list_directory_handler)
    registry.register_handler("search_web", search_web_handler)
    registry.register_handler("http_request", http_request_handler)
    registry.register_handler("git", git_handler)

    # Register tool specs
    registry.register_tool(
        ToolSpec(
            name="echo",
            description="Echo back the input message",
            parameters={
                "type": "object",
                "properties": {"message": {"type": "string", "description": "Message to echo"}},
                "required": ["message"],
            },
        )
    )

    registry.register_tool(
        ToolSpec(
            name="calculate",
            description="Calculate a mathematical expression",
            parameters={
                "type": "object",
                "properties": {"expression": {"type": "string", "description": "Math expression"}},
                "required": ["expression"],
            },
        )
    )

    registry.register_tool(
        ToolSpec(
            name="time",
            description="Get current date and time",
            parameters={"type": "object", "properties": {}},
        )
    )

    registry.register_tool(
        ToolSpec(
            name="read_file",
            description="Read contents of a file",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Path to the file"}},
                "required": ["path"],
            },
        )
    )

    registry.register_tool(
        ToolSpec(
            name="list_directory",
            description="List files in a directory",
            parameters={
                "type": "object",
                "properties": {"path": {"type": "string", "description": "Directory path"}},
            },
        )
    )

    registry.register_tool(
        ToolSpec(
            name="search_web",
            description="Search the web for information",
            parameters={
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Search query"},
                    "limit": {"type": "integer", "description": "Max results"},
                },
                "required": ["query"],
            },
        )
    )

    registry.register_tool(
        ToolSpec(
            name="http_request",
            description="Make HTTP requests (GET, POST)",
            parameters={
                "type": "object",
                "properties": {
                    "url": {"type": "string", "description": "URL to request"},
                    "method": {"type": "string", "description": "HTTP method (GET, POST)"},
                    "data": {"type": "string", "description": "JSON body for POST"},
                    "headers": {"type": "string", "description": "JSON headers"},
                },
                "required": ["url"],
            },
        )
    )

    registry.register_tool(
        ToolSpec(
            name="git",
            description="Run git operations (status, log, diff, commit, push, pull)",
            parameters={
                "type": "object",
                "properties": {
                    "operation": {
                        "type": "string",
                        "description": "Operation: status, log, diff, commit, push, pull",
                    },
                    "repo": {"type": "string", "description": "Repository path"},
                    "message": {"type": "string", "description": "Commit message"},
                    "file": {"type": "string", "description": "File to diff"},
                },
                "required": ["operation"],
            },
        )
    )

    return registry
