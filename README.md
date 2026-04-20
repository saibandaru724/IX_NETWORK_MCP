# IxNetwork MCP Server

MCP server that exposes Keysight IxNetwork operations as tools via the [Model Context Protocol](https://modelcontextprotocol.io/).  
Uses the **Legacy IxNetwork Python API** (`IxNetwork.IxNet`).

## Tools

| Tool | Description |
|------|-------------|
| `connect_ixnetwork` | Connect to IxNetwork API server |
| `disconnect_ixnetwork` | Disconnect session |
| `get_session_info` | Session status overview |
| `load_config` | Load `.ixncfg` config file |
| `save_config` | Save current config |
| `assign_ports` | Map chassis ports to virtual ports |
| `get_vports` | List virtual ports |
| `get_topologies` | List topologies & device groups |
| `create_topology` | Create a topology |
| `create_device_group` | Create a device group in a topology |
| `start_all_protocols` | Start all protocols |
| `stop_all_protocols` | Stop all protocols |
| `start_protocol` | Start a specific protocol |
| `stop_protocol` | Stop a specific protocol |
| `get_traffic_items` | List traffic items |
| `create_traffic_item` | Create a traffic item |
| `modify_traffic_item` | Modify traffic rate / frame size |
| `apply_traffic` | Apply / regenerate traffic |
| `start_traffic` | Start traffic |
| `stop_traffic` | Stop traffic |
| `get_traffic_statistics` | Get flow / custom statistics |
| `get_port_statistics` | Get port-level statistics |

## Setup

```bash
cd ixnetwork_mcp
pip install -r requirements.txt

# Copy and edit env vars
cp .env.example .env
```

## Running

**stdio transport** (for VS Code / Claude Desktop):
```bash
python server.py
```

**SSE transport** (HTTP on port 8080):
```bash
python server.py --transport sse
```

## VS Code Integration

Add to `.vscode/mcp.json`:
```json
{
  "servers": {
    "ixnetwork": {
      "type": "stdio",
      "command": "python",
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

## Example Workflow

1. **Connect** → `connect_ixnetwork(host="10.255.75.170")`  
2. **Load config** → `load_config("/path/to/config.ixncfg")`  
3. **Assign ports** → `assign_ports(chassis_ip="10.225.75.200", port_list=["7/8", "10/16"])`  
4. **Start protocols** → `start_all_protocols()`  
5. **Create traffic** → `create_traffic_item(name="Flow1", rate_percent=50)`  
6. **Apply & start** → `apply_traffic()` then `start_traffic()`  
7. **Check stats** → `get_traffic_statistics()`  
8. **Stop** → `stop_traffic()` then `stop_all_protocols()`  
9. **Disconnect** → `disconnect_ixnetwork()`
