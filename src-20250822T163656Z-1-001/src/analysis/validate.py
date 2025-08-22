# src/analysis/validate.py
from collections import defaultdict
from ipaddress import ip_interface, ip_network

def run_validations(topo):
    issues = {
        "duplicate_ips": [], 
        "mtu_mismatch": [], 
        "missing_switch": [],
        "wrong_gateway": [], 
        "vlan_errors": [], 
        "loops": [],
        "protocol_reco": [],
        "node_aggregation": []
    }

    # Duplicate IPs in same subnet
    addr_map = defaultdict(list)
    for d in topo.devices.values():
        for i in d.interfaces.values():
            if i.ipv4:
                k = (str(i.ipv4.ip), str(i.ipv4.network))
                addr_map[k].append(f"{d.name}:{i.name}")
    for (ip,net), owners in addr_map.items():
        if len(owners)>1:
            issues["duplicate_ips"].append({"ip":ip,"subnet":net,"owners":owners})

    # MTU mismatch on links
    for l in topo.links:
        a_dev,a_if = l.a.split(":"); b_dev,b_if = l.b.split(":")
        # Skip if devices or interfaces don't exist
        if (a_dev not in topo.devices or b_dev not in topo.devices or
            a_if not in topo.devices[a_dev].interfaces or 
            b_if not in topo.devices[b_dev].interfaces):
            continue
        A = topo.devices[a_dev].interfaces[a_if]
        B = topo.devices[b_dev].interfaces[b_if]
        if A.mtu and B.mtu and A.mtu != B.mtu:
            issues["mtu_mismatch"].append({"link":[l.a,l.b],"a_mtu":A.mtu,"b_mtu":B.mtu})

    # Missing switch detection for endpoints
    access_ports = []
    for d in topo.devices.values():
        for i in d.interfaces.values():
            if i.vlan and i.l2_mode == "access":
                access_ports.append(f"{d.name}:{i.name}")
    
    if not access_ports:
        issues["missing_switch"].append({
            "issue": "No access switch ports found",
            "recommendation": "Add switch configurations or access ports for endpoints"
        })

    # VLAN validation
    for d in topo.devices.values():
        for i in d.interfaces.values():
            if i.vlan and i.vlan not in d.vlans:
                issues["vlan_errors"].append({
                    "device": d.name,
                    "interface": i.name,
                    "vlan": i.vlan,
                    "issue": "VLAN not defined on device"
                })
            if i.l2_mode == "trunk" and not i.trunk_vlans:
                issues["vlan_errors"].append({
                    "device": d.name,
                    "interface": i.name,
                    "issue": "Trunk port without allowed VLANs"
                })

    # Gateway verification
    for d in topo.devices.values():
        for i in d.interfaces.values():
            if i.ipv4 and i.ipv4.network.prefixlen < 31:  # Not point-to-point
                # Check if gateway exists in the same subnet
                gateway_exists = False
                for other_d in topo.devices.values():
                    for other_i in other_d.interfaces.values():
                        if (other_i.ipv4 and 
                            other_i.ipv4.network == i.ipv4.network and
                            other_i.ipv4.ip != i.ipv4.ip):
                            gateway_exists = True
                            break
                    if gateway_exists:
                        break
                
                if not gateway_exists:
                    issues["wrong_gateway"].append({
                        "device": d.name,
                        "interface": i.name,
                        "subnet": str(i.ipv4.network),
                        "issue": "No gateway found in subnet"
                    })

    # Loop detection (L2 and L3)
    # Build adjacency graph
    adj_graph = defaultdict(list)
    for l in topo.links:
        a_dev, _ = l.a.split(":")
        b_dev, _ = l.b.split(":")
        adj_graph[a_dev].append(b_dev)
        adj_graph[b_dev].append(a_dev)
    
    # Simple cycle detection
    def has_cycle(graph, start, visited, parent):
        visited.add(start)
        for neighbor in graph[start]:
            if neighbor not in visited:
                if has_cycle(graph, neighbor, visited, start):
                    return True
            elif neighbor != parent:
                return True
        return False
    
    # Check for cycles
    visited = set()
    for node in adj_graph:
        if node not in visited:
            if has_cycle(adj_graph, node, visited, None):
                issues["loops"].append({
                    "type": "Network loop detected",
                    "devices": list(adj_graph.keys()),
                    "recommendation": "Review spanning tree configuration or routing design"
                })
                break

    # Protocol recommendations
    for d in topo.devices.values():
        if d.routing.bgp:
            # Already using BGP - good for core/distribution
            continue
        
        ospf_networks = 0
        for proc in d.routing.ospf_processes.values():
            ospf_networks += len(proc.get("networks", []))
        
        if ospf_networks > 10:
            issues["protocol_reco"].append({
                "device": d.name,
                "current": f"OSPF with {ospf_networks} networks",
                "recommendation": "Consider BGP for better scalability and route aggregation"
            })

    # Node aggregation opportunities
    single_uplink_devices = []
    for d in topo.devices.values():
        connected_links = 0
        for i in d.interfaces.values():
            if i.connected_to:
                connected_links += 1
        
        if connected_links == 1 and not d.routing.bgp and not d.routing.ospf_processes:
            single_uplink_devices.append(d.name)
    
    if len(single_uplink_devices) > 1:
        issues["node_aggregation"].append({
            "devices": single_uplink_devices,
            "recommendation": "Consider aggregating single-uplink L2-only devices",
            "benefit": "Reduced complexity and management overhead"
        })

    return issues
