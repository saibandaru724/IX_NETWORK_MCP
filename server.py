#!/usr/bin/env python3
"""
IxNetwork MCP Server - exposes IxNetwork operations as MCP tools.
Uses stdio transport for VS Code integration.
"""

import json
import logging
import os
import sys
from typing import Optional

from mcp.server.fastmcp import FastMCP
from ixnet_client import IxNetClient

# ---------------------------------------------------------------------------
# Logging - write to file only, keep stderr clean for stdio transport
# ---------------------------------------------------------------------------
# When running as a PyInstaller binary, __file__ points inside a temp dir;
# fall back to /tmp so the log is always writable.
_base_dir = os.path.dirname(os.path.abspath(__file__))
if getattr(sys, "frozen", False):
    _base_dir = os.environ.get("MCP_LOG_DIR", "/tmp")
_log_file = os.path.join(_base_dir, "mcp_server.log")
logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
    filename=_log_file,
    filemode="a",
)
logger = logging.getLogger("ixnetwork_mcp")

# ---------------------------------------------------------------------------
# MCP Server & shared client
# ---------------------------------------------------------------------------
mcp = FastMCP(
    "ixnetwork",
    instructions=(
        "IxNetwork MCP Server - control Keysight IxNetwork traffic generators. "
        "Connect first with 'connect_ixnetwork', then load configs, assign ports, "
        "create traffic, and collect statistics."
    ),
)
client = IxNetClient()


def _json(obj) -> str:
    return json.dumps(obj, indent=2, default=str)


# ===========================================================================
# Session Tools
# ===========================================================================

@mcp.tool()
def connect_ixnetwork(
    host: Optional[str] = None,
    port: Optional[int] = None,
    version: Optional[str] = None,
) -> str:
    """Connect to an IxNetwork API server.

    Args:
        host: IxNetwork API server IP (default: IX_NETWORK_HOST env or 10.225.75.170)
        port: IxNetwork TCL port (default: IX_NETWORK_PORT env or 8009)
        version: IxNetwork version string (default: IX_NETWORK_VERSION env or 9.00)
    """
    try:
        return client.connect(host=host, port=port, version=version)
    except Exception as e:
        return f"ERROR connecting: {e}"


@mcp.tool()
def disconnect_ixnetwork() -> str:
    """Disconnect from the current IxNetwork session."""
    try:
        return client.disconnect()
    except Exception as e:
        return f"ERROR disconnecting: {e}"


@mcp.tool()
def get_session_info() -> str:
    """Get current IxNetwork session info (connection state, vports, topologies, traffic items)."""
    try:
        return _json(client.get_session_info())
    except Exception as e:
        return f"ERROR: {e}"


# ===========================================================================
# Config Tools
# ===========================================================================

@mcp.tool()
def load_config(config_path: str) -> str:
    """Load an IxNetwork .ixncfg configuration file.

    Args:
        config_path: Absolute path to the .ixncfg file.
    """
    try:
        return client.load_config(config_path)
    except Exception as e:
        return f"ERROR loading config: {e}"


@mcp.tool()
def save_config(config_path: str) -> str:
    """Save the current IxNetwork configuration to a .ixncfg file.

    Args:
        config_path: Absolute path where the config file will be saved.
    """
    try:
        return client.save_config(config_path)
    except Exception as e:
        return f"ERROR saving config: {e}"


@mcp.tool()
def new_config() -> str:
    """Clear existing configuration and start fresh."""
    try:
        return client.new_config()
    except Exception as e:
        return f"ERROR: {e}"


# ===========================================================================
# Port Tools
# ===========================================================================

@mcp.tool()
def assign_ports(chassis_ip: str, port_list: list[str], force: bool = True) -> str:
    """Assign physical Ixia chassis ports to virtual ports.

    Args:
        chassis_ip: IP address of the Ixia chassis (e.g. "10.225.75.200")
        port_list: List of port strings like ["7/8", "10/16"] (card/port format)
        force: Force port ownership if already owned by another user (default True)
    """
    try:
        return client.assign_ports(chassis_ip, port_list, force=force)
    except Exception as e:
        return f"ERROR assigning ports: {e}"


@mcp.tool()
def get_vports() -> str:
    """List all virtual ports and their state."""
    try:
        return _json(client.get_vports())
    except Exception as e:
        return f"ERROR: {e}"


# ===========================================================================
# Topology Tools
# ===========================================================================

@mcp.tool()
def get_topologies() -> str:
    """List all topologies, their vports, and device groups."""
    try:
        return _json(client.get_topologies())
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def create_topology(name: str, vport_index: int = 0) -> str:
    """Create a new topology attached to a virtual port.

    Args:
        name: Name for the new topology
        vport_index: Index of the vport to attach (0-based, default 0)
    """
    try:
        return client.create_topology(name, vport_index)
    except Exception as e:
        return f"ERROR creating topology: {e}"


@mcp.tool()
def create_device_group(topology_name: str, name: str, multiplier: int = 1) -> str:
    """Create a device group inside an existing topology.

    Args:
        topology_name: Name of the parent topology
        name: Name for the new device group
        multiplier: Number of simulated devices (default 1)
    """
    try:
        topos = client.get_topologies()
        href = None
        for t in topos:
            if t["name"] == topology_name:
                href = t["href"]
                break
        if not href:
            return f"Topology '{topology_name}' not found. Available: {[t['name'] for t in topos]}"
        return client.create_device_group(href, name, multiplier)
    except Exception as e:
        return f"ERROR creating device group: {e}"


# ===========================================================================
# IPv4 Configuration Tools
# ===========================================================================

@mcp.tool()
def configure_ipv4(
    topology_name: str,
    ip_address: str,
    gateway: str,
    prefix: int = 24,
    device_group_name: str = "",
) -> str:
    """Configure IPv4 on a device group using a single IP (all devices get same IP).

    Args:
        topology_name: Name of the parent topology
        ip_address: IPv4 address (e.g. "10.1.1.1")
        gateway: Gateway IPv4 address (e.g. "10.1.1.2")
        prefix: Subnet prefix length (default 24)
        device_group_name: Device group name (default: first device group in topology)
    """
    try:
        dg_href = client._resolve_device_group(topology_name, device_group_name)
        return client.configure_ipv4(dg_href, ip_address, gateway, prefix)
    except Exception as e:
        return f"ERROR configuring IPv4: {e}"


@mcp.tool()
def configure_ipv4_counter(
    topology_name: str,
    ip_start: str,
    ip_step: str,
    gateway: str,
    prefix: int = 24,
    device_group_name: str = "",
) -> str:
    """Configure IPv4 using counter pattern for scaled device groups (incrementing IPs).

    Args:
        topology_name: Name of the parent topology
        ip_start: Starting IPv4 address (e.g. "10.1.1.2")
        ip_step: Address increment step (e.g. "0.0.0.1")
        gateway: Gateway IPv4 address - same for all devices (e.g. "10.1.1.1")
        prefix: Subnet prefix length (default 24)
        device_group_name: Device group name (default: first device group in topology)
    """
    try:
        dg_href = client._resolve_device_group(topology_name, device_group_name)
        return client.configure_ipv4_counter(dg_href, ip_start, ip_step, gateway, prefix)
    except Exception as e:
        return f"ERROR configuring IPv4 counter: {e}"


# ===========================================================================
# VLAN Configuration Tools
# ===========================================================================

@mcp.tool()
def configure_vlan(
    topology_name: str,
    vlan_id: int,
    vlan_priority: int = 0,
    device_group_name: str = "",
) -> str:
    """Enable and configure VLAN on a device group's ethernet layer.

    Args:
        topology_name: Name of the parent topology
        vlan_id: VLAN ID (1-4094)
        vlan_priority: VLAN priority (0-7, default 0)
        device_group_name: Device group name (default: first device group in topology)
    """
    try:
        dg_href = client._resolve_device_group(topology_name, device_group_name)
        return client.configure_vlan(dg_href, vlan_id, vlan_priority)
    except Exception as e:
        return f"ERROR configuring VLAN: {e}"


# ===========================================================================
# Protocol Tools
# ===========================================================================

@mcp.tool()
def start_all_protocols() -> str:
    """Start all configured protocols on all topologies."""
    try:
        return client.start_all_protocols()
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def stop_all_protocols() -> str:
    """Stop all running protocols on all topologies."""
    try:
        return client.stop_all_protocols()
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def start_protocol(protocol_name: str) -> str:
    """Start a specific protocol on all device groups.

    Args:
        protocol_name: Protocol to start (e.g. "ipv4", "ipv6", "bgpIpv4Peer", "ospfv2")
    """
    try:
        return client.start_protocol(protocol_name)
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def stop_protocol(protocol_name: str) -> str:
    """Stop a specific protocol on all device groups.

    Args:
        protocol_name: Protocol to stop (e.g. "ipv4", "ipv6", "bgpIpv4Peer", "ospfv2")
    """
    try:
        return client.stop_protocol(protocol_name)
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def send_arp() -> str:
    """Send ARP from all IPv4 interfaces across all topologies to resolve MAC addresses."""
    try:
        return client.send_arp()
    except Exception as e:
        return f"ERROR sending ARP: {e}"


@mcp.tool()
def get_session_status() -> str:
    """Get protocol session status for all topologies (up/down counts per device group)."""
    try:
        return _json(client.get_session_status())
    except Exception as e:
        return f"ERROR: {e}"


# ===========================================================================
# Traffic Tools
# ===========================================================================

@mcp.tool()
def get_traffic_items() -> str:
    """List all traffic items (name, state, type)."""
    try:
        return _json(client.get_traffic_items())
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def create_traffic_item(
    name: str,
    traffic_type: str = "ipv4",
    src_endpoint: str = "",
    dst_endpoint: str = "",
    rate_fps: int = 1000,
    frame_size: int = 512,
    src_dest_mesh: str = "manyToMany",
    route_mesh: str = "fullMesh",
) -> str:
    """Create a new traffic item with endpoints, rate, and mesh settings.

    Args:
        name: Traffic item name
        traffic_type: "ipv4", "ipv6", "ethernetVlan", or "raw" (default "ipv4")
        src_endpoint: Source endpoint href (topology or IPv4 href). Leave empty to set later.
        dst_endpoint: Destination endpoint href. Leave empty to set later.
        rate_fps: Frame rate in frames per second (default 1000)
        frame_size: Frame size in bytes (default 512)
        src_dest_mesh: Source-dest mesh type: "oneToOne" or "manyToMany" (default "manyToMany")
        route_mesh: Route mesh: "oneToOne" or "fullMesh" (default "fullMesh")
    """
    try:
        return client.create_traffic_item(
            name=name, traffic_type=traffic_type,
            src_endpoint=src_endpoint, dst_endpoint=dst_endpoint,
            rate_fps=rate_fps, frame_size=frame_size,
            src_dest_mesh=src_dest_mesh, route_mesh=route_mesh,
        )
    except Exception as e:
        return f"ERROR creating traffic item: {e}"


@mcp.tool()
def modify_traffic_item(
    traffic_item_name: str,
    rate_fps: Optional[int] = None,
    frame_size: Optional[int] = None,
    src_dest_mesh: Optional[str] = None,
    route_mesh: Optional[str] = None,
) -> str:
    """Modify an existing traffic item's rate, frame size, or mesh settings.

    Args:
        traffic_item_name: Name of the traffic item to modify
        rate_fps: New frame rate in fps (None = keep current)
        frame_size: New frame size in bytes (None = keep current)
        src_dest_mesh: New src-dest mesh: "oneToOne" or "manyToMany" (None = keep current)
        route_mesh: New route mesh: "oneToOne" or "fullMesh" (None = keep current)
    """
    try:
        return client.modify_traffic_item(
            traffic_item_name, rate_fps=rate_fps, frame_size=frame_size,
            src_dest_mesh=src_dest_mesh, route_mesh=route_mesh,
        )
    except Exception as e:
        return f"ERROR modifying traffic item: {e}"


@mcp.tool()
def set_traffic_tracking(
    traffic_item_name: str,
    track_by: list[str],
) -> str:
    """Enable tracking on a traffic item for per-flow statistics visibility.

    Args:
        traffic_item_name: Name of the traffic item
        track_by: List of tracking items, e.g. ["trackingenabled0", "sourceDestValuePair0"]
    """
    try:
        return client.set_traffic_tracking(traffic_item_name, track_by)
    except Exception as e:
        return f"ERROR setting tracking: {e}"


@mcp.tool()
def generate_traffic() -> str:
    """Generate (regenerate) traffic for all traffic items. Call after modifying endpoints or mesh."""
    try:
        return client.generate_traffic()
    except Exception as e:
        return f"ERROR generating traffic: {e}"


@mcp.tool()
def apply_traffic() -> str:
    """Apply traffic configuration. Must be called before starting traffic after changes."""
    try:
        return client.apply_traffic()
    except Exception as e:
        return f"ERROR applying traffic: {e}"


@mcp.tool()
def start_traffic() -> str:
    """Start sending traffic. Call apply_traffic() first if you made changes."""
    try:
        return client.start_traffic()
    except Exception as e:
        return f"ERROR starting traffic: {e}"


@mcp.tool()
def stop_traffic() -> str:
    """Stop all running traffic."""
    try:
        return client.stop_traffic()
    except Exception as e:
        return f"ERROR stopping traffic: {e}"


# ===========================================================================
# Statistics Tools
# ===========================================================================

@mcp.tool()
def get_traffic_statistics(view_name: str = "Traffic Item Statistics") -> str:
    """Get traffic statistics from a named view.

    Args:
        view_name: Statistics view name (default "Traffic Item Statistics").
                   Common: "Traffic Item Statistics", "Flow Statistics", "Port Statistics"
    """
    try:
        return _json(client.get_traffic_statistics(view_name))
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def get_port_statistics() -> str:
    """Get port-level statistics (Tx/Rx frames, rate, errors)."""
    try:
        return _json(client.get_port_statistics())
    except Exception as e:
        return f"ERROR: {e}"


@mcp.tool()
def get_flow_statistics(max_flows: int = 50) -> str:
    """Get per-flow statistics (requires tracking enabled on traffic item).

    Args:
        max_flows: Maximum number of flows to return (default 50)
    """
    try:
        return _json(client.get_flow_statistics(max_flows))
    except Exception as e:
        return f"ERROR: {e}"


# ===========================================================================
# Entry Point
# ===========================================================================

def main():
    transport = "stdio"
    if "--transport" in sys.argv:
        idx = sys.argv.index("--transport")
        if idx + 1 < len(sys.argv):
            transport = sys.argv[idx + 1]

    if transport != "sse":
        sys.stderr = open(_log_file, "a")

    logger.info("Starting IxNetwork MCP server (transport=%s)", transport)

    if transport == "sse":
        mcp.run(transport="sse", sse_params={"host": "0.0.0.0", "port": 8080})
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
