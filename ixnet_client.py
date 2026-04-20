"""
IxNetwork Legacy API client wrapper.
Wraps IxNetwork.IxNet() with session management and helper methods.
"""

import os
import logging
import socket
import time
from typing import Optional

logger = logging.getLogger("ixnetwork_mcp")

_API_TIMEOUT = int(os.getenv("IX_NETWORK_TIMEOUT", "30"))


class IxNetClient:
    """Manages a single IxNetwork session using the Legacy Python API."""

    def __init__(self):
        self._ixnet = None
        self._connected = False
        self._server_host: Optional[str] = None
        self._server_port: Optional[int] = None
        self._version: Optional[str] = None

    @property
    def connected(self) -> bool:
        return self._connected

    @property
    def ixnet(self):
        if self._ixnet is None:
            raise RuntimeError("Not connected to IxNetwork. Call connect() first.")
        return self._ixnet

    # ===================================================================
    # Session Management
    # ===================================================================

    def connect(self, host=None, port=None, version=None) -> str:
        import IxNetwork
        host = host or os.getenv("IX_NETWORK_HOST", "10.225.75.170")
        port = port or int(os.getenv("IX_NETWORK_PORT", "8009"))
        version = version or os.getenv("IX_NETWORK_VERSION", "9.00")
        if self._connected:
            return f"Already connected to {self._server_host}:{self._server_port}"
        old_timeout = socket.getdefaulttimeout()
        socket.setdefaulttimeout(_API_TIMEOUT)
        try:
            self._ixnet = IxNetwork.IxNet()
            self._ixnet.connect(host, "-port", str(port), "-version", version)
        except Exception:
            socket.setdefaulttimeout(old_timeout)
            raise
        socket.setdefaulttimeout(old_timeout)
        self._connected = True
        self._server_host = host
        self._server_port = port
        self._version = version
        logger.info("Connected to IxNetwork at %s:%s (version %s)", host, port, version)
        return f"Connected to IxNetwork at {host}:{port} (version {version})"

    def disconnect(self) -> str:
        if not self._connected:
            return "Not connected."
        try:
            self._ixnet.disconnect()
        except Exception as e:
            logger.warning("Error during disconnect: %s", e)
        self._connected = False
        self._ixnet = None
        info = f"Disconnected from {self._server_host}:{self._server_port}"
        self._server_host = None
        self._server_port = None
        return info

    def get_root(self) -> str:
        return self.ixnet.getRoot()

    def get_session_info(self) -> dict:
        if not self._connected:
            return {"connected": False}
        ix = self.ixnet
        root = ix.getRoot()
        return {
            "connected": True,
            "server": f"{self._server_host}:{self._server_port}",
            "version": self._version,
            "vport_count": len(ix.getList(root, "vport")),
            "topology_count": len(ix.getList(root, "topology")),
            "traffic_item_count": len(ix.getList(root + "traffic", "trafficItem")),
        }

    # ===================================================================
    # Config Management
    # ===================================================================

    def load_config(self, config_path: str) -> str:
        ix = self.ixnet
        ix.execute("loadConfig", ix.readFrom(config_path))
        return f"Loaded config: {config_path}"

    def save_config(self, config_path: str) -> str:
        ix = self.ixnet
        ix.execute("saveConfig", ix.writeTo(config_path))
        return f"Saved config to: {config_path}"

    def new_config(self) -> str:
        self.ixnet.execute("newConfig")
        return "Config cleared"

    # ===================================================================
    # Port Management
    # ===================================================================

    def assign_ports(self, chassis_ip: str, port_list: list[str], force: bool = True) -> str:
        ix = self.ixnet
        root = ix.getRoot()
        vports = ix.getList(root, "vport")
        while len(vports) < len(port_list):
            ix.add(root, "vport")
            ix.commit()
            vports = ix.getList(root, "vport")
        chassis_ports = []
        for p in port_list:
            parts = p.strip().split("/")
            if len(parts) == 2:
                card, port = parts
                chassis_ports.append([chassis_ip, card, port])
            elif len(parts) == 3:
                _, card, port = parts
                chassis_ports.append([chassis_ip, card, port])
            else:
                return f"Invalid port format: {p}. Use 'card/port' or 'slot/card/port'."
        target_vports = vports[: len(chassis_ports)]
        ix.execute("assignPorts", chassis_ports, [], target_vports, force)
        return f"Assigned ports [{', '.join(port_list)}] from chassis {chassis_ip} to {len(target_vports)} vport(s)"

    def get_vports(self) -> list[dict]:
        ix = self.ixnet
        root = ix.getRoot()
        result = []
        for vp in ix.getList(root, "vport"):
            try:
                result.append({
                    "href": vp,
                    "name": ix.getAttribute(vp, "-name"),
                    "state": ix.getAttribute(vp, "-state"),
                    "assigned_to": ix.getAttribute(vp, "-assignedTo"),
                })
            except Exception:
                result.append({"href": vp, "name": "?", "state": "error", "assigned_to": ""})
        return result

    # ===================================================================
    # Topology / Device Group
    # ===================================================================

    def get_topologies(self) -> list[dict]:
        ix = self.ixnet
        root = ix.getRoot()
        result = []
        for topo in ix.getList(root, "topology"):
            try:
                name = ix.getAttribute(topo, "-name")
                vports = ix.getAttribute(topo, "-vports")
            except Exception:
                continue
            dgs = []
            for dg in ix.getList(topo, "deviceGroup"):
                try:
                    dg_name = ix.getAttribute(dg, "-name")
                    dg_mult = ix.getAttribute(dg, "-multiplier")
                except Exception:
                    dg_name = "?"
                    dg_mult = "?"
                dgs.append({"href": dg, "name": dg_name, "multiplier": dg_mult})
            result.append({"href": topo, "name": name, "vports": vports, "device_groups": dgs})
        return result

    def create_topology(self, name: str, vport_index: int = 0) -> str:
        ix = self.ixnet
        root = ix.getRoot()
        vports = ix.getList(root, "vport")
        if vport_index >= len(vports):
            return f"vport index {vport_index} out of range (have {len(vports)} vports)"
        ix.add(root, "topology", "-name", name, "-vports", vports[vport_index])
        ix.commit()
        new_topo = ix.getList(root, "topology")[-1]
        return f"Created topology '{name}' -> {new_topo}"

    def create_device_group(self, topology_href: str, name: str, multiplier: int = 1) -> str:
        ix = self.ixnet
        ix.add(topology_href, "deviceGroup", "-name", name, "-multiplier", str(multiplier))
        ix.commit()
        new_dg = ix.getList(topology_href, "deviceGroup")[-1]
        return f"Created device group '{name}' (multiplier={multiplier}) -> {new_dg}"

    def _resolve_device_group(self, topology_name: str, device_group_name: str = "") -> str:
        ix = self.ixnet
        root = ix.getRoot()
        for topo in ix.getList(root, "topology"):
            if ix.getAttribute(topo, "-name") == topology_name:
                dgs = ix.getList(topo, "deviceGroup")
                if not dgs:
                    raise ValueError(f"No device groups in topology '{topology_name}'")
                if not device_group_name:
                    return dgs[0]
                for dg in dgs:
                    if ix.getAttribute(dg, "-name") == device_group_name:
                        return dg
                raise ValueError(
                    f"Device group '{device_group_name}' not found in '{topology_name}'. "
                    f"Available: {[ix.getAttribute(d, '-name') for d in dgs]}"
                )
        topos = [ix.getAttribute(t, "-name") for t in ix.getList(root, "topology")]
        raise ValueError(f"Topology '{topology_name}' not found. Available: {topos}")

    # ===================================================================
    # IPv4 Configuration
    # ===================================================================

    def configure_ipv4(self, device_group_href: str, ip_address: str, gateway: str,
                       prefix: int = 24) -> str:
        ix = self.ixnet
        eth_list = ix.getList(device_group_href, "ethernet")
        if not eth_list:
            ix.add(device_group_href, "ethernet")
            ix.commit()
            eth_list = ix.getList(device_group_href, "ethernet")
        eth = eth_list[0]
        ipv4_list = ix.getList(eth, "ipv4")
        if not ipv4_list:
            ix.add(eth, "ipv4")
            ix.commit()
            ipv4_list = ix.getList(eth, "ipv4")
        ipv4 = ipv4_list[0]
        addr_mv = ix.getAttribute(ipv4, "-address")
        ix.setAttribute(addr_mv + "/singleValue", "-value", ip_address)
        gw_mv = ix.getAttribute(ipv4, "-gatewayIp")
        ix.setAttribute(gw_mv + "/singleValue", "-value", gateway)
        prefix_mv = ix.getAttribute(ipv4, "-prefix")
        ix.setAttribute(prefix_mv + "/singleValue", "-value", str(prefix))
        ix.commit()
        return f"Configured IPv4: ip={ip_address}, gateway={gateway}, prefix={prefix}"

    def configure_ipv4_counter(self, device_group_href: str, ip_start: str, ip_step: str,
                               gateway: str, prefix: int = 24) -> str:
        ix = self.ixnet
        eth_list = ix.getList(device_group_href, "ethernet")
        if not eth_list:
            ix.add(device_group_href, "ethernet")
            ix.commit()
            eth_list = ix.getList(device_group_href, "ethernet")
        eth = eth_list[0]
        ipv4_list = ix.getList(eth, "ipv4")
        if not ipv4_list:
            ix.add(eth, "ipv4")
            ix.commit()
            ipv4_list = ix.getList(eth, "ipv4")
        ipv4 = ipv4_list[0]
        addr_mv = ix.getAttribute(ipv4, "-address")
        ix.setAttribute(addr_mv, "-pattern", "counter")
        ix.setAttribute(addr_mv + "/counter", "-start", ip_start)
        ix.setAttribute(addr_mv + "/counter", "-step", ip_step)
        ix.setAttribute(addr_mv + "/counter", "-direction", "increment")
        gw_mv = ix.getAttribute(ipv4, "-gatewayIp")
        ix.setAttribute(gw_mv + "/singleValue", "-value", gateway)
        prefix_mv = ix.getAttribute(ipv4, "-prefix")
        ix.setAttribute(prefix_mv + "/singleValue", "-value", str(prefix))
        ix.commit()
        return f"Configured IPv4 counter: start={ip_start}, step={ip_step}, gateway={gateway}, prefix={prefix}"

    # ===================================================================
    # VLAN Configuration
    # ===================================================================

    def configure_vlan(self, device_group_href: str, vlan_id: int, vlan_priority: int = 0) -> str:
        ix = self.ixnet
        eth_list = ix.getList(device_group_href, "ethernet")
        if not eth_list:
            ix.add(device_group_href, "ethernet")
            ix.commit()
            eth_list = ix.getList(device_group_href, "ethernet")
        eth = eth_list[0]
        ix.setAttribute(eth, "-useVlans", "true")
        ix.setAttribute(eth, "-vlanCount", "1")
        ix.commit()
        vlan_list = ix.getList(eth, "vlan")
        if vlan_list:
            vlan = vlan_list[0]
            vlan_id_mv = ix.getAttribute(vlan, "-vlanId")
            ix.setAttribute(vlan_id_mv + "/singleValue", "-value", str(vlan_id))
            if vlan_priority:
                prio_mv = ix.getAttribute(vlan, "-priority")
                ix.setAttribute(prio_mv + "/singleValue", "-value", str(vlan_priority))
            ix.commit()
        return f"Configured VLAN ID={vlan_id} (priority={vlan_priority})"

    # ===================================================================
    # Protocol Management
    # ===================================================================

    def start_all_protocols(self) -> str:
        self.ixnet.execute("startAllProtocols")
        return "Started all protocols"

    def stop_all_protocols(self) -> str:
        self.ixnet.execute("stopAllProtocols")
        return "Stopped all protocols"

    def start_protocol(self, protocol_name: str) -> str:
        ix = self.ixnet
        root = ix.getRoot()
        started = 0
        for topo in ix.getList(root, "topology"):
            for dg in ix.getList(topo, "deviceGroup"):
                for eth in ix.getList(dg, "ethernet"):
                    for child in ix.getList(eth, protocol_name):
                        ix.execute("start", child)
                        started += 1
        return f"Started {started} {protocol_name} protocol instance(s)"

    def stop_protocol(self, protocol_name: str) -> str:
        ix = self.ixnet
        root = ix.getRoot()
        stopped = 0
        for topo in ix.getList(root, "topology"):
            for dg in ix.getList(topo, "deviceGroup"):
                for eth in ix.getList(dg, "ethernet"):
                    for child in ix.getList(eth, protocol_name):
                        ix.execute("stop", child)
                        stopped += 1
        return f"Stopped {stopped} {protocol_name} protocol instance(s)"

    def send_arp(self) -> str:
        ix = self.ixnet
        root = ix.getRoot()
        sent = 0
        for topo in ix.getList(root, "topology"):
            for dg in ix.getList(topo, "deviceGroup"):
                for eth in ix.getList(dg, "ethernet"):
                    for ipv4 in ix.getList(eth, "ipv4"):
                        ix.execute("sendArp", ipv4)
                        sent += 1
        return f"Sent ARP on {sent} IPv4 interface(s)"

    def get_session_status(self) -> list[dict]:
        ix = self.ixnet
        root = ix.getRoot()
        result = []
        for topo in ix.getList(root, "topology"):
            name = ix.getAttribute(topo, "-name")
            for dg in ix.getList(topo, "deviceGroup"):
                dg_name = ix.getAttribute(dg, "-name")
                eth_list = ix.getList(dg, "ethernet")
                if not eth_list:
                    continue
                ipv4_list = ix.getList(eth_list[0], "ipv4")
                if not ipv4_list:
                    continue
                status = ix.getAttribute(ipv4_list[0], "-sessionStatus")
                if isinstance(status, list):
                    up = sum(1 for s in status if s == "up")
                    down = sum(1 for s in status if s == "down")
                    total = len(status)
                else:
                    up = status.count("up")
                    down = status.count("down")
                    total = up + down
                result.append({
                    "topology": name,
                    "device_group": dg_name,
                    "total": total,
                    "up": up,
                    "down": down,
                })
        return result

    # ===================================================================
    # Traffic Management
    # ===================================================================

    def get_traffic_items(self) -> list[dict]:
        ix = self.ixnet
        traffic = ix.getRoot() + "traffic"
        result = []
        for item in ix.getList(traffic, "trafficItem"):
            result.append({
                "href": item,
                "name": ix.getAttribute(item, "-name"),
                "state": ix.getAttribute(item, "-state"),
                "type": ix.getAttribute(item, "-trafficType"),
            })
        return result

    def create_traffic_item(self, name: str, traffic_type: str = "ipv4",
                            src_endpoint: str = "", dst_endpoint: str = "",
                            rate_fps: int = 1000, frame_size: int = 512,
                            src_dest_mesh: str = "manyToMany",
                            route_mesh: str = "fullMesh") -> str:
        ix = self.ixnet
        traffic = ix.getRoot() + "traffic"
        ix.add(traffic, "trafficItem", "-name", name, "-trafficType", traffic_type)
        ix.commit()
        new_item = ix.getList(traffic, "trafficItem")[-1]
        ix.setAttribute(new_item, "-srcDestMesh", src_dest_mesh)
        ix.setAttribute(new_item, "-routeMesh", route_mesh)
        ix.commit()
        if src_endpoint and dst_endpoint:
            endpoint_set = ix.add(new_item, "endpointSet")
            ix.setMultiAttribute(endpoint_set,
                                 "-sources", [src_endpoint],
                                 "-destinations", [dst_endpoint])
            ix.commit()
        for ce in ix.getList(new_item, "configElement"):
            ix.setMultiAttribute(ce + "/frameRate",
                                 "-type", "framesPerSecond",
                                 "-rate", str(rate_fps))
            ix.setMultiAttribute(ce + "/frameSize",
                                 "-type", "fixed",
                                 "-fixedSize", str(frame_size))
            ix.commit()
        return (f"Created traffic item '{name}' (type={traffic_type}, "
                f"rate={rate_fps} fps, frame_size={frame_size}, "
                f"mesh={src_dest_mesh}/{route_mesh})")

    def modify_traffic_item(self, traffic_item_name: str, rate_fps: Optional[int] = None,
                            frame_size: Optional[int] = None,
                            src_dest_mesh: Optional[str] = None,
                            route_mesh: Optional[str] = None) -> str:
        ix = self.ixnet
        traffic = ix.getRoot() + "traffic"
        target = None
        for item in ix.getList(traffic, "trafficItem"):
            if ix.getAttribute(item, "-name") == traffic_item_name:
                target = item
                break
        if not target:
            available = [ix.getAttribute(i, "-name") for i in ix.getList(traffic, "trafficItem")]
            return f"Traffic item '{traffic_item_name}' not found. Available: {available}"
        changes = []
        if src_dest_mesh is not None:
            ix.setAttribute(target, "-srcDestMesh", src_dest_mesh)
            changes.append(f"srcDestMesh={src_dest_mesh}")
        if route_mesh is not None:
            ix.setAttribute(target, "-routeMesh", route_mesh)
            changes.append(f"routeMesh={route_mesh}")
        ix.commit()
        for ce in ix.getList(target, "configElement"):
            if rate_fps is not None:
                ix.setMultiAttribute(ce + "/frameRate",
                                     "-type", "framesPerSecond",
                                     "-rate", str(rate_fps))
                changes.append(f"rate={rate_fps} fps")
            if frame_size is not None:
                ix.setMultiAttribute(ce + "/frameSize",
                                     "-fixedSize", str(frame_size))
                changes.append(f"frame_size={frame_size}")
            ix.commit()
        return f"Modified '{traffic_item_name}': {', '.join(changes)}"

    def set_traffic_tracking(self, traffic_item_name: str, track_by: list[str]) -> str:
        ix = self.ixnet
        traffic = ix.getRoot() + "traffic"
        target = None
        for item in ix.getList(traffic, "trafficItem"):
            if ix.getAttribute(item, "-name") == traffic_item_name:
                target = item
                break
        if not target:
            available = [ix.getAttribute(i, "-name") for i in ix.getList(traffic, "trafficItem")]
            return f"Traffic item '{traffic_item_name}' not found. Available: {available}"
        tracking = target + "/tracking:1"
        ix.setAttribute(tracking, "-trackBy", track_by)
        ix.commit()
        return f"Tracking set to {track_by} on '{traffic_item_name}'"

    def generate_traffic(self) -> str:
        ix = self.ixnet
        traffic = ix.getRoot() + "traffic"
        count = 0
        for item in ix.getList(traffic, "trafficItem"):
            ix.execute("generate", item)
            count += 1
        return f"Generated traffic for {count} traffic item(s)"

    def apply_traffic(self) -> str:
        ix = self.ixnet
        ix.execute("apply", ix.getRoot() + "traffic")
        return "Traffic applied"

    def start_traffic(self) -> str:
        ix = self.ixnet
        ix.execute("start", ix.getRoot() + "traffic")
        return "Traffic started"

    def stop_traffic(self) -> str:
        ix = self.ixnet
        ix.execute("stop", ix.getRoot() + "traffic")
        return "Traffic stopped"

    # ===================================================================
    # Statistics
    # ===================================================================

    def get_traffic_statistics(self, view_name: str = "Traffic Item Statistics") -> list[dict]:
        ix = self.ixnet
        views = ix.getList(ix.getRoot() + "statistics", "view")
        target_view = None
        for view in views:
            if ix.getAttribute(view, "-caption") == view_name:
                target_view = view
                break
        if not target_view:
            available = [ix.getAttribute(v, "-caption") for v in views]
            return [{"error": f"View '{view_name}' not found. Available: {available}"}]
        ix.setAttribute(target_view, "-enabled", "true")
        ix.commit()
        time.sleep(3)
        page = target_view + "/page"
        cols = ix.getAttribute(page, "-columnCaptions")
        all_rows = ix.getAttribute(page, "-rowValues")
        result = []
        for row in all_rows:
            data = row[0] if row else []
            row_dict = {}
            for i, col in enumerate(cols):
                if i < len(data):
                    row_dict[col] = data[i]
            result.append(row_dict)
        return result

    def get_port_statistics(self) -> list[dict]:
        return self.get_traffic_statistics(view_name="Port Statistics")

    def get_flow_statistics(self, max_flows: int = 50) -> list[dict]:
        ix = self.ixnet
        views = ix.getList(ix.getRoot() + "statistics", "view")
        target_view = None
        for view in views:
            if ix.getAttribute(view, "-caption") == "Flow Statistics":
                target_view = view
                break
        if not target_view:
            return [{"error": "Flow Statistics view not found"}]
        ix.setAttribute(target_view, "-enabled", "true")
        ix.commit()
        time.sleep(3)
        page = target_view + "/page"
        cols = ix.getAttribute(page, "-columnCaptions")
        total_pages = ix.getAttribute(page, "-totalPages")
        all_rows = ix.getAttribute(page, "-rowValues")
        result = []
        for row in all_rows[:max_flows]:
            data = row[0] if row else []
            row_dict = {}
            for i, col in enumerate(cols):
                if i < len(data):
                    row_dict[col] = data[i]
            result.append(row_dict)
        if len(all_rows) > max_flows:
            result.append({"_note": f"Showing {max_flows} of {len(all_rows)} flows on page 1 (total pages: {total_pages})"})
        else:
            result.append({"_note": f"{len(all_rows)} flows on page 1, total pages: {total_pages}"})
        return result
