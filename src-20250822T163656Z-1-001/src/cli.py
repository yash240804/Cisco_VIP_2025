import argparse
import json
import os

from analysis.capacity import analyze_capacity
from analysis.validate import run_validations
from parser.cisco_parser import parse_config
from sim.runtime import Simulator
from topo.infer import build_topology, load_topo as infer_load_topo, topo_to_dict as infer_topo_to_dict
from ipaddress import ip_interface


def render_dot(topo, path):
    try:
        import networkx as nx
        import matplotlib.pyplot as plt
        import matplotlib.patches as patches
        
        # Create figure with larger size for better visibility
        plt.figure(figsize=(12, 10))
        
        # Create directed graph for better topology representation
        G = nx.Graph()
        
        # Add nodes with device types and roles
        for device_name, device in topo.devices.items():
            G.add_node(device_name, 
                      device_type=device.type,
                      role=device.role,
                      interfaces=device.interfaces)
        
        # Add edges with interface information
        edge_labels = {}
        for link in topo.links:
            a_dev, a_if = link.a.split(":")
            b_dev, b_if = link.b.split(":")
            G.add_edge(a_dev, b_dev)
            edge_labels[(a_dev, b_dev)] = f"{a_if}\n{b_if}"
        
        # Define positions for hierarchical layout
        pos = {}
        hierarchy = getattr(topo, 'hierarchy', {})
        
        # Position core devices at top
        y_core = 0.9
        for i, device in enumerate(hierarchy.get("core", [])):
            pos[device] = (0.3 + i * 0.4, y_core)
        
        # Position distribution devices in middle
        y_dist = 0.6
        for i, device in enumerate(hierarchy.get("distribution", [])):
            pos[device] = (0.3 + i * 0.4, y_dist)
        
        # Position access devices at bottom
        y_access = 0.3
        access_devices = hierarchy.get("access", [])
        for i, device in enumerate(access_devices):
            pos[device] = (0.15 + i * 0.2, y_access)
        
        # Place PCs under their switches if present
        # Simple heuristic: any device of type 'pc' arrange in lowest band
        pc_y = 0.12
        pc_x = 0.1
        for name, d in topo.devices.items():
            if d.type == 'pc' and name not in pos:
                pos[name] = (pc_x, pc_y)
                pc_x += 0.15
        
        # If no hierarchy, use spring layout
        if not pos:
            pos = nx.spring_layout(G, k=2, iterations=50)
        
        # Draw the network
        plt.subplot(111)
        
        # Draw edges first
        nx.draw_networkx_edges(G, pos, 
                              edge_color='gray', 
                              width=2, 
                              alpha=0.7)
        
        # Draw edge labels
        nx.draw_networkx_edge_labels(G, pos, 
                                    edge_labels=edge_labels,
                                    font_size=8,
                                    font_color='blue')
        
        # Draw nodes with different colors based on type/role
        node_colors = []
        node_sizes = []
        
        for node in G.nodes():
            dtype = G.nodes[node].get('device_type', 'router')
            role = G.nodes[node].get('role', 'unknown')
            if dtype == 'router':
                color = 'lightblue' if role == 'access' else ('orange' if role == 'distribution' else 'red')
                size = 2200
            elif dtype == 'switch':
                color = '#4ECDC4'
                size = 2000
            elif dtype == 'pc':
                color = '#7FDB6A'
                size = 1200
            else:
                color = 'gray'; size = 1800
            node_colors.append(color)
            node_sizes.append(size)
        
        nx.draw_networkx_nodes(G, pos,
                              node_color=node_colors,
                              node_size=node_sizes,
                              alpha=0.9,
                              edgecolors='black',
                              linewidths=1.5)
        
        # Draw node labels with device info
        labels = {}
        for node in G.nodes():
            device = topo.devices.get(node)
            if not device:
                labels[node] = node
            else:
                role = device.role.upper()
                labels[node] = f"{node}\n({device.type})"
        
        nx.draw_networkx_labels(G, pos, 
                               labels=labels,
                               font_size=9,
                               font_weight='bold')
        
        # Save with high DPI for better quality
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        plt.savefig(path, dpi=300, bbox_inches='tight', 
                   facecolor='white', edgecolor='none')
        plt.close()
        
        print(f"Enhanced topology visualization saved to {path}")
        
    except Exception as e:
        print(f"Could not render enhanced PNG: {e}")
        # Fallback to basic rendering
        try:
            import networkx as nx
            import matplotlib.pyplot as plt
            G = nx.Graph()
            for l in topo.links:
                a_dev, _ = l.a.split(":", 1)
                b_dev, _ = l.b.split(":", 1)
                G.add_edge(a_dev, b_dev)
            plt.figure(figsize=(8, 6))
            nx.draw(G, with_labels=True, node_color="lightblue", node_size=1500)
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            plt.savefig(path)
            plt.close()
        except Exception as e2:
            print(f"Fallback rendering also failed: {e2}")


def _enrich_with_endpoints_and_switches(topo, endpoints_path):
    import csv
    from model.devices import Device, Interface, Link
    if not endpoints_path or not os.path.exists(endpoints_path):
        return topo
    # Load endpoints
    with open(endpoints_path, 'r', encoding='utf-8') as f:
        eps = list(csv.DictReader(f))
    
    # Map to keep per-router iface switch and next port index
    switch_ports = {}
    
    for ep in eps:
        name = ep.get('name') or f"EP_{len(topo.devices)}"
        ip = ep.get('ip')
        access_dev_if = ep.get('access_device_intf')
        vlan = int(ep.get('vlan') or 0) if ep.get('vlan') else None
        if not access_dev_if or ':' not in access_dev_if:
            continue
        dev, iface = access_dev_if.split(':', 1)
        if dev not in topo.devices:
            continue
        
        # Create or reuse a switch per access interface
        sw_name = f"SW_{dev}_{iface.replace('/', '_')}"
        if sw_name not in topo.devices:
            topo.devices[sw_name] = Device(name=sw_name, role='access', type='switch')
            # link router iface to switch Gi0/1
            topo.links.append(Link(a=f"{dev}:{iface}", b=f"{sw_name}:Gi0/1", layer=2))
            switch_ports[sw_name] = 2
        
        # Create PC as a device with eth0 interface
        pc_name = name
        if pc_name not in topo.devices:
            pc_dev = Device(name=pc_name, role='endpoint', type='pc')
            eth = Interface(name='eth0')
            try:
                eth.ipv4 = ip_interface(ip) if ip else None
            except Exception:
                eth.ipv4 = None
            eth.vlan = vlan
            pc_dev.interfaces['eth0'] = eth
            topo.devices[pc_name] = pc_dev
        
        # Connect PC to switch
        gi_port = switch_ports.get(sw_name, 2)
        topo.links.append(Link(a=f"{sw_name}:Gi0/{gi_port}", b=f"{pc_name}:eth0", layer=2))
        switch_ports[sw_name] = gi_port + 1
    return topo


def cmd_build(args):
    devices = {}
    for root, _, files in os.walk(args.conf):
        for f in files:
            if f.endswith(".dump"):
                name = os.path.basename(root)
                with open(os.path.join(root, f), "r", encoding="utf-8") as fh:
                    text = fh.read()
                devices[name] = parse_config(name, text)
    topo = build_topology(devices)
    # Enrich with endpoints and synthetic switches if provided
    if getattr(args, 'endpoints', None):
        topo = _enrich_with_endpoints_and_switches(topo, args.endpoints)
    os.makedirs("out", exist_ok=True)
    with open("out/topology.json", "w", encoding="utf-8") as fh:
        json.dump(infer_topo_to_dict(topo), fh, indent=2)
    render_dot(topo, "out/topology.png")
    print("Topology built and saved to out/topology.json and out/topology.png")


def cmd_analyze(args):
    topo = infer_load_topo("out/topology.json")
    validations = run_validations(topo)
    with open("out/report_validations.json", "w", encoding="utf-8") as fh:
        json.dump(validations, fh, indent=2)
    capacity = analyze_capacity(topo, endpoints_path=getattr(args, "endpoints", None))
    with open("out/report_capacity.json", "w", encoding="utf-8") as fh:
        json.dump(capacity, fh, indent=2)
    print("Analysis complete. Reports saved in out/")


def cmd_simulate(args):
    topo = infer_load_topo("out/topology.json")
    sim = Simulator(topo, ipc_backend=args.ipc)
    if args.scenario == "day1":
        sim.enqueue_power_on_all()
        sim.enqueue_event(("OSPF_DISCOVERY", {}), t=1.0)
    if args.fail:
        sim.enqueue_link_failure(args.fail, t=1.0)
    sim.run(until=args.until, pause_at=args.pause_at)
    sim.dump_logs("out/sim_logs")
    print("Simulation completed. Logs are in out/sim_logs/")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd")

    b = sp.add_parser("build")
    b.add_argument("--conf", required=True, help="Path to config directory")
    b.add_argument("--endpoints", help="Optional endpoints CSV path")
    b.set_defaults(func=cmd_build)

    a = sp.add_parser("analyze")
    a.add_argument("--endpoints", help="Optional endpoints CSV path")
    a.set_defaults(func=cmd_analyze)

    s = sp.add_parser("simulate")
    s.add_argument("--scenario", choices=["day1", "day2"], default="day1")
    s.add_argument("--ipc", choices=["fifo", "tcp"], default="fifo")
    s.add_argument("--fail", help="Fail link format: DEV:IFACE")
    s.add_argument("--until", type=float, default=60.0)
    s.add_argument("--pause_at", type=float)
    s.set_defaults(func=cmd_simulate)

    args = ap.parse_args()
    if not getattr(args, "cmd", None):
        ap.print_help()
        return
    args.func(args)


if __name__ == "__main__":
    main()


