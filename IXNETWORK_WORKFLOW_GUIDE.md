# IxNetwork MCP Workflow Guide

## Environment Details

| Component | Value |
|-----------|-------|
| IxNetwork API Server | 10.225.75.170:8009 |
| API Version | 9.00 |
| Ixia Chassis | 10.225.75.200 |
| Port A | 7/8 (Card07/Port08, 10GE LAN) |
| Port B | 10/16 (Card10/Port16, 10GE LAN) |
| DUT | Nexus 5000 at 10.127.123.193 |

---

## Step 1: Connect & Assign Ports

**Prompt:**
> Connect to IxNetwork at 10.225.75.170 port 8009 version 9.00. Assign ports 7/8 and 10/16 from chassis 10.225.75.200. Clear any existing config first.

**What it does:**
- Connects to the IxNetwork API server
- Creates two virtual ports
- Maps physical chassis ports (7/8 and 10/16) to virtual ports
- Clears any prior configuration

---

## Step 2: Create Topologies with Scaled Device Groups

**Prompt:**
> Create two topologies:
> - "IXIA-7/8" on port 7/8 with a device group of 100 devices
> - "IXIA-10/16" on port 10/16 with a device group of 100 devices
>
> Each device group needs ethernet and IPv4 stack.

**What it does:**
- Creates topology "IXIA-7/8" bound to port 7/8
- Creates topology "IXIA-10/16" bound to port 10/16
- Adds a device group with multiplier=100 in each topology
- Adds ethernet and IPv4 protocol stacks to each device group

**Key Parameters:**
- `multiplier`: 100 (number of simulated devices per port)
- Protocol stack: ethernet → IPv4

---

## Step 3: Configure VLANs

**Prompt:**
> Enable VLAN on both device groups. Set VLAN ID 100 on IXIA-7/8 and VLAN ID 101 on IXIA-10/16. VLAN count = 1.

**What it does:**
- Enables VLAN tagging on ethernet layer (`-useVlans true`, `-vlanCount 1`)
- Sets VLAN ID 100 on all 100 devices of IXIA-7/8
- Sets VLAN ID 101 on all 100 devices of IXIA-10/16

**Key Parameters:**
- IXIA-7/8: VLAN ID = 100
- IXIA-10/16: VLAN ID = 101

---

## Step 4: Configure IP Addresses (Counter Pattern)

**Prompt:**
> Set IPv4 addresses using counter pattern:
> - IXIA-7/8: IP start 10.1.1.2 step 0.0.0.1, gateway 10.1.1.1, prefix 24
> - IXIA-10/16: IP start 11.1.1.2 step 0.0.0.1, gateway 11.1.1.1, prefix 24

**What it does:**
- Configures IPv4 addresses using the counter pattern (start + step + direction)
- IXIA-7/8 devices get IPs: 10.1.1.2 → 10.1.1.101 (gateway 10.1.1.1)
- IXIA-10/16 devices get IPs: 11.1.1.2 → 11.1.1.101 (gateway 11.1.1.1)

**Key Parameters:**

| Parameter | IXIA-7/8 | IXIA-10/16 |
|-----------|----------|------------|
| IP Start | 10.1.1.2 | 11.1.1.2 |
| IP Step | 0.0.0.1 | 0.0.0.1 |
| Gateway | 10.1.1.1 | 11.1.1.1 |
| Prefix | /24 | /24 |
| IP Range | 10.1.1.2–10.1.1.101 | 11.1.1.2–11.1.1.101 |

---

## Step 5: Start Protocols & Verify

**Prompt:**
> Start all protocols. Wait 15 seconds. Send ARP on all IPv4 interfaces. Verify all 200 sessions (100 per topology) are up.

**What it does:**
- Starts all protocols on both topologies
- Waits for sessions to come up
- Sends ARP from all IPv4 interfaces to resolve MAC addresses
- Checks session status: expects 100 up on each side (200 total)

**Expected Output:**
```
IXIA-7/8: 100 up, 0 down
IXIA-10/16: 100 up, 0 down
```

---

## Step 6: Create Traffic with Full Mesh

**Prompt:**
> Create an L3 IPv4 traffic item with:
> - Endpoints: IPv4 level (not topology level) - source IPv4 from IXIA-7/8, destination IPv4 from IXIA-10/16
> - Mesh: manyToMany with fullMesh routing
> - Frame rate: 100000 fps (1000 per device × 100 devices)
> - Tracking: enable sourceDestValuePair and trackingenabled0
>
> Generate, apply, and start traffic.

**What it does:**
- Creates an L3 IPv4 traffic item named "L3-IPv4-Traffic"
- Sets endpoints at IPv4 level (enables per-device flow creation)
- Configures manyToMany mesh with fullMesh routing (100×100 = 10,000 flows)
- Sets aggregate frame rate to 100,000 fps (1000 fps per device)
- Enables source/dest value pair tracking for per-flow visibility
- Generates, applies, and starts the traffic

**Key Parameters:**

| Parameter | Value | Why |
|-----------|-------|-----|
| Endpoint Level | IPv4 (not topology) | Allows per-device flow creation |
| srcDestMesh | manyToMany | Each source talks to every destination |
| routeMesh | fullMesh | Full mesh routing between all pairs |
| Frame Rate | 100000 fps | 1000 fps × 100 devices |
| Rate Type | framesPerSecond | Fixed packet rate |
| Tracking | sourceDestValuePair0, trackingenabled0 | Per-flow stats visibility |

---

## Step 7: Verify Traffic

**Prompt:**
> Show Traffic Item Statistics (Tx/Rx Frame Rate, Loss %) and Flow Statistics count. Confirm 10000 flows (100×100) and 0% loss.

**Expected Output:**
```
Traffic Item: L3-IPv4-Traffic
  Tx Frame Rate: 100000
  Rx Frame Rate: 100000
  Loss %: 0

Flow Statistics: 10000 flows (200 pages × 50 flows/page)
```

---

## DUT Configuration (Nexus 5000)

The DUT must be configured to match the IXIA topology. Required config:

```
feature interface-vlan

vlan 100
vlan 101

interface Ethernet1/7
  switchport
  switchport mode trunk
  switchport trunk allowed vlan 100

interface Ethernet1/5
  switchport
  switchport mode trunk
  switchport trunk allowed vlan 101

interface Vlan 100
  no shutdown
  ip address 10.1.1.1/24

interface Vlan 101
  no shutdown
  ip address 11.1.1.1/24
```

**Key Notes:**
- `feature interface-vlan` must be enabled before creating SVIs
- Use `interface Vlan 100` (capital V, space before ID) on NX-OS
- Trunk mode required for VLAN-tagged frames from scaled device groups
- SVI IPs must match IXIA gateway addresses

---

## Topology Diagram

```
IXIA Port 7/8                    DUT (Nexus 5000)                    IXIA Port 10/16
+------------------+         +------------------------+         +------------------+
| 100 Devices      |         |                        |         | 100 Devices      |
| 10.1.1.2–101     | VLAN100 |  Eth1/7      Eth1/5    | VLAN101 | 11.1.1.2–101     |
| GW: 10.1.1.1     |---------|  Vlan100     Vlan101   |---------|  GW: 11.1.1.1    |
| /24               |         |  10.1.1.1   11.1.1.1  |         | /24               |
+------------------+         +------------------------+         +------------------+

Traffic: 100K fps, 10000 flows (100×100 full mesh), 0% loss
```

---

## Single All-in-One Prompt

```
Connect to IxNetwork at 10.225.75.170:8009 version 9.00. Clear existing config.
Assign ports 7/8 and 10/16 from chassis 10.225.75.200.

Create topologies "IXIA-7/8" (port 7/8) and "IXIA-10/16" (port 10/16),
each with 100-device device groups having ethernet + IPv4 stacks.

Set VLAN 100 on IXIA-7/8, VLAN 101 on IXIA-10/16.

Configure IPs using counter pattern:
IXIA-7/8 start 10.1.1.2 step 0.0.0.1 gw 10.1.1.1/24,
IXIA-10/16 start 11.1.1.2 step 0.0.0.1 gw 11.1.1.1/24.

Start all protocols, send ARP, verify all 200 sessions up.

Create L3 IPv4 traffic item with IPv4-level endpoints (not topology-level),
manyToMany mesh, fullMesh routing, 100000 fps total rate,
sourceDestValuePair tracking enabled.
Generate, apply, start traffic. Show stats and confirm 0% loss.
```

---

## Troubleshooting

| Problem | Cause | Fix |
|---------|-------|-----|
| Sessions down | DUT access port rejects VLAN tags | Change DUT to trunk mode |
| 100% traffic loss | DUT has routed ports, no VLAN config | Add VLANs + SVIs on DUT |
| Only 1 flow group | Endpoints at topology level | Set endpoints at IPv4 level |
| Tx rate = 1000 (not 100K) | Rate is aggregate, not per-device | Set rate to 100000 (1000 × 100) |
| SVI creation fails | `interface vlan100` wrong syntax | Use `interface Vlan 100` (capital V, space) |
| Missing Traffic Item Stats | Tracking not enabled | Add `trackingenabled0` to trackBy |
| Connection refused | Wrong IP (255 vs 225) | Verify IP: 10.225.75.170 |
