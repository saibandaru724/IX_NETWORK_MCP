# IxNetwork MCP Server — Complete Documentation

## Table of Contents

1. [Overview](#1-overview)
2. [What is MCP (Model Context Protocol)?](#2-what-is-mcp-model-context-protocol)
3. [Architecture](#3-architecture)
4. [How Copilot Integrates with the MCP Server](#4-how-copilot-integrates-with-the-mcp-server)
5. [How the MCP Server Communicates with IxNetwork](#5-how-the-mcp-server-communicates-with-ixnetwork)
6. [Project Structure](#6-project-structure)
7. [File-by-File Walkthrough](#7-file-by-file-walkthrough)
8. [Available MCP Tools (22 Tools)](#8-available-mcp-tools-22-tools)
9. [End-to-End Request Flow — Detailed Example](#9-end-to-end-request-flow--detailed-example)
10. [Setup & Installation](#10-setup--installation)
11. [Example Workflows](#11-example-workflows)

---

## 1. Overview

This project is an **MCP server** that acts as a bridge between **GitHub Copilot** (running inside VS Code) and **Keysight IxNetwork** (a network traffic generator/analyzer). It allows you to control IxNetwork using natural language in the Copilot chat — creating topologies, starting protocols, running traffic, and collecting statistics — without writing any API code yourself.

```
┌──────────────┐      ┌───────────────┐      ┌──────────────────┐      ┌─────────────┐
│  You (chat)  │ ───> │ GitHub Copilot│ ───> │  MCP Server      │ ───> │  IxNetwork  │
│  "start      │      │ (AI in VS     │      │  (server.py)     │      │  API Server │
│   traffic"   │      │  Code)        │      │                  │      │  10.225.75  │
│              │ <─── │               │ <─── │                  │ <─── │  .170:8009  │
│  "Traffic    │      │  Formats      │      │  Returns result  │      │             │
│   started"   │      │  response     │      │  string          │      │             │
└──────────────┘      └───────────────┘      └──────────────────┘      └─────────────┘
                         JSON-RPC              IxNetwork Legacy API
                        over stdin/stdout      over TCP (TclServer)
```

---

## 2. What is MCP (Model Context Protocol)?

**MCP** (Model Context Protocol) is an open standard created by Anthropic that defines how AI assistants communicate with external tools and data sources. Think of it like a USB port for AI — it provides a standard interface so any AI (like Copilot) can plug into any tool (like IxNetwork).

### Key Concepts

| Concept | Description |
|---------|-------------|
| **MCP Host** | The AI application (VS Code + Copilot) |
| **MCP Client** | Built into VS Code — handles protocol communication |
| **MCP Server** | Our `server.py` — exposes tools to the AI |
| **Tools** | Functions the AI can call (e.g., `start_traffic`) |
| **Transport** | How messages travel — **stdio** (stdin/stdout) or **SSE** (HTTP) |

### Protocol

MCP uses **JSON-RPC 2.0** over the chosen transport. The AI sends a request, the server executes the tool, and returns the result — all as structured JSON messages.

---

## 3. Architecture

### Component Diagram

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          VS Code Editor                                 │
│                                                                         │
│  ┌─────────────────┐     ┌──────────────────────────────────────┐      │
│  │  Copilot Chat   │     │  MCP Client (built into VS Code)     │      │
│  │  ┌───────────┐  │     │  ┌────────────────────────────┐      │      │
│  │  │ User types│──│────>│  │ Reads .vscode/mcp.json     │      │      │
│  │  │ "start    │  │     │  │ Launches python server.py  │      │      │
│  │  │  traffic" │  │     │  │ Sends JSON-RPC over stdin  │      │      │
│  │  └───────────┘  │     │  └─────────────┬──────────────┘      │      │
│  └─────────────────┘     └────────────────│─────────────────────┘      │
│                                           │                             │
│                                    stdin/stdout                         │
│                                           │                             │
│  ┌────────────────────────────────────────▼─────────────────────────┐  │
│  │  MCP Server Process (server.py)                                   │  │
│  │                                                                    │  │
│  │  ┌──────────────┐    ┌─────────────────────────────────────┐      │  │
│  │  │ FastMCP SDK  │    │  22 @mcp.tool() functions           │      │  │
│  │  │ (JSON-RPC    │───>│  connect_ixnetwork()                │      │  │
│  │  │  handler)    │    │  start_traffic()                    │      │  │
│  │  └──────────────┘    │  get_traffic_statistics()           │      │  │
│  │                       │  ...                                │      │  │
│  │                       └───────────────┬─────────────────────┘      │  │
│  │                                       │                             │  │
│  │                              calls IxNetClient                      │  │
│  │                                       │                             │  │
│  │  ┌───────────────────────────────────▼─────────────────────────┐  │  │
│  │  │  ixnet_client.py (IxNetClient class)                        │  │  │
│  │  │  Uses IxNetwork.IxNet() — Legacy Python API                 │  │  │
│  │  └───────────────────────────────────┬─────────────────────────┘  │  │
│  └──────────────────────────────────────│────────────────────────────┘  │
└─────────────────────────────────────────│──────────────────────────────┘
                                          │
                                   TCP (port 8009)
                                   IxNetwork TclServer Protocol
                                          │
                              ┌───────────▼───────────┐
                              │  IxNetwork API Server  │
                              │  10.225.75.170:8009    │
                              │                        │
                              │  Controls:             │
                              │  ┌──────────────────┐  │
                              │  │ Ixia Chassis     │  │
                              │  │ 10.225.75.200    │  │
                              │  │ Ports: 7/8,10/16 │  │
                              │  └──────────────────┘  │
                              └────────────────────────┘
```

### Three Layers

| Layer | File | Protocol | Role |
|-------|------|----------|------|
| **AI Interface** | `.vscode/mcp.json` | JSON-RPC over stdio | Copilot ↔ MCP Server |
| **Tool Logic** | `server.py` | Python function calls | Tool definitions & routing |
| **Network API** | `ixnet_client.py` | TCP (TclServer, port 8009) | MCP Server ↔ IxNetwork |

---

## 4. How Copilot Integrates with the MCP Server

### Step 1: Discovery — `.vscode/mcp.json`

When you open the workspace, VS Code reads this file to discover available MCP servers:

```json
{
    "servers": {
        "ixnetwork": {
            "type": "stdio",
            "command": "${workspaceFolder}/ixnetwork_mcp/.venv/bin/python",
            "args": ["server.py"],
            "cwd": "${workspaceFolder}/ixnetwork_mcp",
            "env": {
                "IX_NETWORK_HOST": "10.255.75.170",
                "IX_NETWORK_PORT": "8009",
                "IX_NETWORK_VERSION": "9.00"
            }
        }
    }
}
```

| Field | Purpose |
|-------|---------|
| `type: "stdio"` | Communication is over stdin/stdout (not HTTP) |
| `command` | Python interpreter path (our venv) |
| `args` | Script to run — `server.py` |
| `cwd` | Working directory for the process |
| `env` | Environment variables passed to the server |

### Step 2: Launch — VS Code starts the process

VS Code spawns `python server.py` as a child process. The MCP SDK inside `server.py` performs the handshake:

1. **Initialize**: VS Code sends `initialize` request → server returns its capabilities and the list of 22 tools
2. **Tool Discovery**: Each `@mcp.tool()` decorated function is advertised with its name, description (from the docstring), and parameter schema (from Python type hints)

### Step 3: Tool Invocation — User types in chat

When you type something like "start the traffic", Copilot:

1. **Reads all available tools** — including the 22 IxNetwork tools
2. **Matches intent to tool** — your words "start the traffic" match the `start_traffic` tool (whose docstring says "Start sending traffic on all traffic items")
3. **Sends JSON-RPC call** over stdin to `server.py`:
   ```json
   {
     "jsonrpc": "2.0",
     "method": "tools/call",
     "params": {
       "name": "start_traffic",
       "arguments": {}
     },
     "id": 1
   }
   ```
4. **server.py executes** the `start_traffic()` function → calls `client.start_traffic()` → calls IxNetwork API
5. **Returns result** over stdout:
   ```json
   {
     "jsonrpc": "2.0",
     "result": {
       "content": [{"type": "text", "text": "Traffic started"}]
     },
     "id": 1
   }
   ```
6. **Copilot displays** the result to you in chat

### How Copilot Decides Which Tool to Call

Copilot uses three pieces of information from each tool:

| Info | Source | Example |
|------|--------|---------|
| **Tool name** | Function name | `start_traffic` |
| **Description** | Docstring | "Start sending traffic on all traffic items" |
| **Parameters** | Type hints + Args docstring | `host: str`, `port: int` |

The AI matches your natural language against these to pick the right tool. If parameters are needed (e.g., `connect_ixnetwork(host="10.225.75.170")`), Copilot extracts them from your message or asks you.

---

## 5. How the MCP Server Communicates with IxNetwork

### The IxNetwork Legacy Python API

The MCP server uses the **IxNetwork Legacy API** — a Python package (`IxNetwork`) that communicates with the IxNetwork API server over TCP using a proprietary TclServer protocol on port 8009.

```
ixnet_client.py                    IxNetwork API Server
     │                                  │
     │  import IxNetwork                │
     │  ix = IxNetwork.IxNet()          │
     │                                  │
     │  ix.connect('10.225.75.170',     │
     │    '-port', '8009',         ────>│  TCP connection established
     │    '-version', '9.00')           │
     │                                  │
     │  ix.execute('startAllProtocols') │
     │                             ────>│  Sends TCL command
     │                             <────│  Returns result
     │                                  │
     │  ix.getAttribute(obj, '-name')   │
     │                             ────>│  Reads attribute
     │                             <────│  Returns value
     │                                  │
```

### Key API Patterns

**1. Object-Reference Model**

IxNetwork uses a tree of objects identified by string paths:

```
::ixNet::OBJ-/                                    ← root
  ├── vport:1                                      ← virtual port
  ├── vport:2
  ├── topology:1                                   ← topology
  │   └── deviceGroup:1                            ← device group
  │       └── ethernet:1                           ← Ethernet protocol
  │           └── ipv4:1                           ← IPv4 protocol
  └── traffic
      └── trafficItem:1                            ← traffic item
          ├── configElement:1                       ← config template
          │   ├── frameRate
          │   └── frameSize
          └── highLevelStream:1                    ← actual flow on wire
```

**2. Common API Methods**

| Method | Purpose | Example |
|--------|---------|---------|
| `ix.getRoot()` | Get root object | `::ixNet::OBJ-/` |
| `ix.getList(parent, child)` | List children | `ix.getList(root, 'topology')` |
| `ix.getAttribute(obj, attr)` | Read attribute | `ix.getAttribute(topo, '-name')` |
| `ix.setAttribute(obj, attr, val)` | Write attribute | `ix.setAttribute(obj, '-name', 'MyTopo')` |
| `ix.add(parent, child, ...)` | Create object | `ix.add(root, 'topology', '-name', 'T1')` |
| `ix.remove(obj)` | Delete object | `ix.remove(topology)` |
| `ix.execute(cmd, ...)` | Execute action | `ix.execute('startAllProtocols')` |
| `ix.commit()` | Apply pending changes | Required after add/setAttribute |

**3. Connection Details (our setup)**

| Parameter | Value |
|-----------|-------|
| API Server IP | `10.225.75.170` |
| API Server Port | `8009` (TclServer) |
| API Version | `9.00` |
| Ixia Chassis IP | `10.225.75.200` |
| Ixia Ports | `7/8` (vport:1), `10/16` (vport:2) |

---

## 6. Project Structure

```
ixnetwork_mcp/
├── server.py              # MCP server — registers 22 tools with @mcp.tool()
├── ixnet_client.py        # IxNetwork API wrapper (IxNetClient class)
├── requirements.txt       # Python dependencies: mcp, IxNetwork
├── .env.example           # Template for environment variables
├── README.md              # Quick-start documentation
├── MCP_IXNETWORK_DOCUMENTATION.md  # This document
└── .venv/                 # Python virtual environment
    └── bin/python         # Python 3.11 interpreter

.vscode/
└── mcp.json               # VS Code MCP server registration
```

---

## 7. File-by-File Walkthrough

### `.vscode/mcp.json` — Copilot ↔ MCP Server Registration

This is the **entry point** that connects Copilot to the MCP server. Without this file, Copilot doesn't know the server exists.

```json
{
    "servers": {
        "ixnetwork": {
            "type": "stdio",
            "command": "${workspaceFolder}/ixnetwork_mcp/.venv/bin/python",
            "args": ["server.py"],
            "cwd": "${workspaceFolder}/ixnetwork_mcp",
            "env": {
                "IX_NETWORK_HOST": "10.255.75.170",
                "IX_NETWORK_PORT": "8009",
                "IX_NETWORK_VERSION": "9.00"
            }
        }
    }
}
```

- **`type: "stdio"`** — The MCP client and server communicate through stdin/stdout of the Python process. No HTTP, no sockets — just piped text.
- **`command`** — Path to the Python interpreter in our virtual environment.
- **`env`** — These variables are read by `ixnet_client.py` as defaults for the IxNetwork connection.

### `server.py` — MCP Tool Definitions (22 Tools)

This is the **brain** of the integration. It:
1. Creates a `FastMCP` server instance
2. Creates a shared `IxNetClient` instance
3. Defines 22 functions decorated with `@mcp.tool()`
4. Starts the MCP event loop (stdio or SSE)

**How a tool is defined:**

```python
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("ixnetwork")       # Create MCP server named "ixnetwork"
client = IxNetClient()            # Shared IxNetwork client

@mcp.tool()                       # Register as an MCP tool
def start_traffic() -> str:       # Function name = tool name
    """Start sending traffic."""   # Docstring = tool description for AI
    return client.start_traffic()  # Calls IxNetwork wrapper
```

The `@mcp.tool()` decorator:
- Extracts the **function name** → becomes the tool name Copilot sees
- Extracts the **docstring** → becomes the description Copilot uses to match intent
- Extracts **type hints** → becomes the JSON schema for parameters
- Handles **JSON-RPC** routing automatically

### `ixnet_client.py` — IxNetwork API Wrapper

This is the **network layer**. The `IxNetClient` class wraps the raw IxNetwork Legacy API into clean methods:

```python
class IxNetClient:
    def connect(self, host, port, version):
        import IxNetwork
        self._ixnet = IxNetwork.IxNet()
        self._ixnet.connect(host, '-port', str(port), '-version', version)

    def start_traffic(self):
        ix = self.ixnet
        traffic = ix.getRoot() + 'traffic'
        ix.execute('start', traffic)
        return "Traffic started"

    def get_topologies(self):
        ix = self.ixnet
        # Walk the object tree and return structured data
        ...
```

**Key design decisions:**
- **Single shared session** — One `IxNetClient` instance is shared across all tool calls. This means all tools operate on the same IxNetwork session.
- **String returns** — All methods return human-readable strings so Copilot can display them directly.
- **Environment variable defaults** — Connection parameters default to env vars (`IX_NETWORK_HOST`, etc.) set in `mcp.json`.

---

## 8. Available MCP Tools (22 Tools)

### Session Management

| Tool | Parameters | Description |
|------|-----------|-------------|
| `connect_ixnetwork` | `host?`, `port?`, `version?` | Connect to IxNetwork API server |
| `disconnect_ixnetwork` | — | Disconnect current session |
| `get_session_info` | — | Get session overview (vports, topologies, traffic) |

### Configuration

| Tool | Parameters | Description |
|------|-----------|-------------|
| `load_config` | `config_path` | Load an `.ixncfg` config file |
| `save_config` | `config_path` | Save current config to file |

### Port Management

| Tool | Parameters | Description |
|------|-----------|-------------|
| `assign_ports` | `chassis_ip`, `port_list`, `force?` | Map physical chassis ports to virtual ports |
| `get_vports` | — | List all virtual ports and their state |

### Topology & Device Groups

| Tool | Parameters | Description |
|------|-----------|-------------|
| `get_topologies` | — | List topologies and device groups |
| `create_topology` | `name`, `vport_index?` | Create a new topology |
| `create_device_group` | `topology_name`, `name`, `multiplier?` | Create a device group in a topology |

### Protocols

| Tool | Parameters | Description |
|------|-----------|-------------|
| `start_all_protocols` | — | Start all protocols on all topologies |
| `stop_all_protocols` | — | Stop all running protocols |
| `start_protocol` | `protocol_name` | Start a specific protocol (ipv4, bgp, etc.) |
| `stop_protocol` | `protocol_name` | Stop a specific protocol |

### Traffic

| Tool | Parameters | Description |
|------|-----------|-------------|
| `get_traffic_items` | — | List all traffic items |
| `create_traffic_item` | `name`, `traffic_type?`, `src_endpoint?`, `dst_endpoint?`, `rate_percent?`, `frame_size?` | Create a traffic item |
| `modify_traffic_item` | `traffic_item_name`, `rate_percent?`, `frame_size?` | Modify rate/frame size |
| `apply_traffic` | — | Apply/regenerate traffic config |
| `start_traffic` | — | Start traffic |
| `stop_traffic` | — | Stop traffic |

### Statistics

| Tool | Parameters | Description |
|------|-----------|-------------|
| `get_traffic_statistics` | `view_name?` | Get flow/traffic item statistics |
| `get_port_statistics` | — | Get port-level Tx/Rx statistics |

---

## 9. End-to-End Request Flow — Detailed Example

### User says: "connect to IxNetwork at 10.225.75.170"

```
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 1: User Input                                                        │
│                                                                           │
│  You type in Copilot Chat:                                                │
│  "connect to IxNetwork at 10.225.75.170"                                  │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 2: Copilot AI Reasoning                                              │
│                                                                           │
│  Copilot sees 22 available tools from the MCP server.                     │
│  It reads:                                                                │
│    Tool: connect_ixnetwork                                                │
│    Desc: "Connect to an IxNetwork API server"                             │
│    Params: host (str), port (int), version (str)                          │
│                                                                           │
│  Decision: Call connect_ixnetwork(host="10.225.75.170")                   │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 3: JSON-RPC Request (VS Code → server.py via stdin)                  │
│                                                                           │
│  {                                                                        │
│    "jsonrpc": "2.0",                                                      │
│    "method": "tools/call",                                                │
│    "params": {                                                            │
│      "name": "connect_ixnetwork",                                         │
│      "arguments": { "host": "10.225.75.170" }                             │
│    },                                                                     │
│    "id": 1                                                                │
│  }                                                                        │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 4: server.py — MCP SDK Routes to Tool Function                       │
│                                                                           │
│  @mcp.tool()                                                              │
│  def connect_ixnetwork(host=None, port=None, version=None):               │
│      return client.connect(host=host, port=port, version=version)         │
│                                                                           │
│  Called with: host="10.225.75.170", port=None, version=None               │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 5: ixnet_client.py — Connects to IxNetwork                           │
│                                                                           │
│  def connect(self, host, port, version):                                  │
│      host = "10.225.75.170"          # from argument                      │
│      port = 8009                      # from env IX_NETWORK_PORT          │
│      version = "9.00"                 # from env IX_NETWORK_VERSION       │
│                                                                           │
│      import IxNetwork                                                     │
│      self._ixnet = IxNetwork.IxNet()                                      │
│      self._ixnet.connect("10.225.75.170", "-port", "8009",                │
│                           "-version", "9.00")                             │
│                                                                           │
│      # This opens a TCP connection to 10.225.75.170:8009                  │
│      # IxNetwork TclServer protocol handshake occurs                      │
│      # Session is now active                                              │
│                                                                           │
│      return "Connected to IxNetwork at 10.225.75.170:8009 (version 9.00)" │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 6: JSON-RPC Response (server.py → VS Code via stdout)                │
│                                                                           │
│  {                                                                        │
│    "jsonrpc": "2.0",                                                      │
│    "result": {                                                            │
│      "content": [{                                                        │
│        "type": "text",                                                    │
│        "text": "Connected to IxNetwork at 10.225.75.170:8009 (ver 9.00)"  │
│      }]                                                                   │
│    },                                                                     │
│    "id": 1                                                                │
│  }                                                                        │
└────────────────────────────────┬─────────────────────────────────────────┘
                                 │
                                 ▼
┌──────────────────────────────────────────────────────────────────────────┐
│ STEP 7: Copilot Displays Result                                           │
│                                                                           │
│  "Connected to IxNetwork at 10.225.75.170:8009 (version 9.00)"           │
└──────────────────────────────────────────────────────────────────────────┘
```

---

## 10. Setup & Installation

### Prerequisites

- Python 3.11+
- VS Code with GitHub Copilot extension
- Network access to IxNetwork API server (10.225.75.170:8009)
- Network access to Ixia chassis (10.225.75.200)

### Installation Steps

```bash
# 1. Navigate to the project
cd /ws/saisai-sjc/ixnetwork_mcp

# 2. Create Python virtual environment
/auto/smartdev/bin/python3.11 -m venv .venv

# 3. Activate venv
source .venv/bin/activate

# 4. Install dependencies
pip install mcp IxNetwork

# 5. Verify
python -c "from mcp.server.fastmcp import FastMCP; print('MCP SDK OK')"
python -c "import IxNetwork; print('IxNetwork OK')"
```

### VS Code Configuration

The `.vscode/mcp.json` file is already in the workspace. Once VS Code detects it:
1. Open Copilot Chat (Ctrl+Shift+I)
2. The MCP server starts automatically
3. You can now use natural language to control IxNetwork

You can verify the MCP server is running by looking for the tools icon in the Copilot chat — it should show "ixnetwork" with 22 tools available.

---

## 11. Example Workflows

### Basic Traffic Test

```
You:     "connect to IxNetwork at 10.225.75.170"
Copilot: → calls connect_ixnetwork(host="10.225.75.170")
         "Connected to IxNetwork at 10.225.75.170:8009"

You:     "load the config file /path/to/config.ixncfg"
Copilot: → calls load_config(config_path="/path/to/config.ixncfg")
         "Loaded config: /path/to/config.ixncfg"

You:     "assign ports 7/8 and 10/16 from chassis 10.225.75.200"
Copilot: → calls assign_ports(chassis_ip="10.225.75.200", port_list=["7/8","10/16"])
         "Assigned ports [7/8, 10/16] to 2 vport(s)"

You:     "start all protocols"
Copilot: → calls start_all_protocols()
         "Started all protocols"

You:     "start the traffic"
Copilot: → calls start_traffic()
         "Traffic started"

You:     "show me the traffic statistics"
Copilot: → calls get_traffic_statistics()
         Shows Tx/Rx frames, loss %, latency per flow

You:     "stop the traffic"
Copilot: → calls stop_traffic()
         "Traffic stopped"
```

### Create Topology from Scratch

```
You:     "create a topology called DUT-Link on port 7/8"
Copilot: → calls create_topology(name="DUT-Link", vport_index=0)
         "Created topology 'DUT-Link'"

You:     "add a device group with 1 device"
Copilot: → calls create_device_group(topology_name="DUT-Link", name="DG1", multiplier=1)
         "Created device group 'DG1' (multiplier=1)"
```

### Diagnose Traffic Loss

```
You:     "which flows have traffic loss?"
Copilot: → calls get_traffic_statistics(view_name="Traffic Item Statistics")
         Shows per-flow Tx, Rx, and Loss % in a table
```

---

## Summary

| Question | Answer |
|----------|--------|
| **What is the MCP server?** | A Python process (`server.py`) that translates Copilot's tool calls into IxNetwork API operations |
| **How does Copilot find it?** | Via `.vscode/mcp.json` which tells VS Code to launch the server |
| **How do they communicate?** | JSON-RPC 2.0 over stdin/stdout (stdio transport) |
| **How does it talk to IxNetwork?** | Via `IxNetwork.IxNet()` Legacy Python API over TCP port 8009 |
| **What can it do?** | 22 tools: connect, load config, assign ports, create topologies/traffic, start/stop protocols & traffic, collect statistics |
| **Where's the code?** | `server.py` (tool definitions), `ixnet_client.py` (IxNetwork wrapper), `.vscode/mcp.json` (registration) |
