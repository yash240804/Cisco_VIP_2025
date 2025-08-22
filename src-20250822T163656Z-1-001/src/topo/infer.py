# src/topo/infer.py
import networkx as nx
from ipaddress import ip_interface
from model.devices import Topology, Link, Device, Interface

def build_topology(devices):
    topo = Topology(devices=devices)
    
    # 1) Infer L3 links (based on same subnet)
    intfs = []
    for d in devices.values():
        for i in d.interfaces.values():
            if i.ipv4: 
                intfs.append((d.name, i))
    
    for a_idx in range(len(intfs)):
        Adev, Ai = intfs[a_idx]
        for b_idx in range(a_idx+1, len(intfs)):
            Bdev, Bi = intfs[b_idx]
            if Ai.ipv4.network == Bi.ipv4.network:
                l_mtu = min(filter(None,[Ai.mtu,Bi.mtu]), default=None)
                l_bw  = min(filter(None,[Ai.bandwidth_mbps,Bi.bandwidth_mbps]), default=None)
                topo.links.append(Link(f"{Adev}:{Ai.name}", f"{Bdev}:{Bi.name}", 3,
                                   mtu=l_mtu, bandwidth_mbps=l_bw))
                Ai.connected_to = f"{Bdev}:{Bi.name}"
                Bi.connected_to = f"{Adev}:{Ai.name}"
    
    # 2) Infer L2 topology (access switches for endpoints)
    # Create synthetic access switches for endpoints if needed
    access_switches = {}
    for d in devices.values():
        for i in d.interfaces.values():
            if i.vlan and i.l2_mode == "access":
                # This is an access port - create or find access switch
                switch_name = f"SW_{d.name}_{i.name}"
                if switch_name not in access_switches:
                    access_switches[switch_name] = Device(
                        name=switch_name,
                        role="access",
                        type="switch"
                    )
                    # Add link from router to switch
                    topo.links.append(Link(
                        f"{d.name}:{i.name}",
                        f"{switch_name}:Gi0/1",
                        2,
                        mtu=i.mtu,
                        bandwidth_mbps=i.bandwidth_mbps
                    ))
                topo.devices[switch_name] = access_switches[switch_name]
    
    # 3) Assign device roles by hierarchical analysis
    # Build connectivity graph
    G = nx.Graph()
    for l in topo.links:
        a_dev, _ = l.a.split(":")
        b_dev, _ = l.b.split(":")
        G.add_edge(a_dev, b_dev)
    
    # Calculate centrality and connectivity metrics
    if len(G.nodes()) > 0:
        centrality = nx.betweenness_centrality(G)
        degree_centrality = nx.degree_centrality(G)
        
        for d in devices.values():
            if d.name in centrality:
                # Core devices: high betweenness centrality and BGP
                if centrality[d.name] > 0.3 and d.routing.bgp:
                    d.role = "core"
                # Distribution devices: moderate centrality and many OSPF networks
                elif (centrality[d.name] > 0.1 or 
                      any(len(p.get("networks", [])) > 3 for p in d.routing.ospf_processes.values())):
                    d.role = "distribution"
                # Access devices: low centrality or access switches
                else:
                    d.role = "access"
            else:
                d.role = "access"
    
    # 4) Create hierarchical topology structure
    topo.hierarchy = {
        "core": [d.name for d in devices.values() if d.role == "core"],
        "distribution": [d.name for d in devices.values() if d.role == "distribution"],
        "access": [d.name for d in devices.values() if d.role == "access"]
    }
    
    # Add synthetic access switches to hierarchy
    for sw_name in access_switches:
        topo.hierarchy["access"].append(sw_name)
    
    return topo

# Enhanced JSON serialization with hierarchy
def topo_to_dict(topo):
    return {
        "devices": {name: {
            "role": d.role, 
            "type": d.type,
            "interfaces": {i.name:{
                "ipv4": str(i.ipv4) if i.ipv4 else None,
                "vlan": i.vlan, 
                "mtu": i.mtu, 
                "bandwidth_mbps": i.bandwidth_mbps,
                "connected_to": i.connected_to,
                "l2_mode": i.l2_mode,
                "trunk_vlans": i.trunk_vlans
            } for i in d.interfaces.values()},
            "vlans": d.vlans,
            "routing": {
                "ospf_processes": d.routing.ospf_processes,
                "bgp": d.routing.bgp
            }
        } for name,d in topo.devices.items()},
        "links": [{
            "a": l.a,
            "b": l.b,
            "layer": l.layer,
            "mtu": l.mtu,
            "bandwidth_mbps": l.bandwidth_mbps
        } for l in topo.links],
        "hierarchy": topo.hierarchy
    }

def load_topo(path):
    import json
    from model.devices import Topology, Device, Interface, Link, Routing
    data = json.load(open(path))
    devices = {}
    
    for name, d in data["devices"].items():
        dev = Device(name=name, role=d["role"], type=d["type"])
        
        for i_name, i in d["interfaces"].items():
            interface = Interface(name=i_name)
            if i["ipv4"]:
                interface.ipv4 = ip_interface(i["ipv4"])
            interface.vlan = i.get("vlan")
            interface.mtu = i.get("mtu")
            interface.bandwidth_mbps = i.get("bandwidth_mbps")
            interface.connected_to = i.get("connected_to")
            interface.l2_mode = i.get("l2_mode")
            interface.trunk_vlans = i.get("trunk_vlans", [])
            dev.interfaces[i_name] = interface
        
        dev.vlans = d.get("vlans", {})
        
        # Load routing information
        if "routing" in d:
            dev.routing.ospf_processes = d["routing"].get("ospf_processes", {})
            dev.routing.bgp = d["routing"].get("bgp", {})
        
        devices[name] = dev
    
    links = [Link(**l) for l in data.get("links", [])]
    topo = Topology(devices=devices, links=links)
    
    # Load hierarchy if present
    if "hierarchy" in data:
        topo.hierarchy = data["hierarchy"]
    
    return topo
