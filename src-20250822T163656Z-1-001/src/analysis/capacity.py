# src/analysis/capacity.py
import csv
from collections import defaultdict
from ipaddress import ip_interface
import networkx as nx

def analyze_capacity(topo, endpoints_path=None):
    endpoints = []
    if endpoints_path:
        with open(endpoints_path, 'r', encoding='utf-8') as f:
            for r in csv.DictReader(f):
                endpoints.append(r)

    # Build network graph for path analysis
    G = nx.Graph()
    for l in topo.links:
        a_dev, _ = l.a.split(":")
        b_dev, _ = l.b.split(":")
        G.add_edge(a_dev, b_dev, 
                   capacity=l.bandwidth_mbps or 1000.0,
                   link_info=l)

    # Map endpoints to access devices and calculate traffic flows
    endpoint_paths = {}
    link_loads = defaultdict(lambda: {"peak": 0.0, "avg": 0.0, "capacity": None, "flows": []})
    
    # Initialize link capacities
    for l in topo.links:
        cap = l.bandwidth_mbps or 1000.0
        link_key = f"{l.a}--{l.b}"
        link_loads[link_key]["capacity"] = cap

    # Calculate traffic flows between endpoints
    for i, ep1 in enumerate(endpoints):
        ep1_name = ep1.get('name', f'EP{i}')
        ep1_access = ep1.get('access_device_intf', '').split(':')[0] if ep1.get('access_device_intf') else None
        ep1_traffic = float(ep1.get('peak_mbps', 0))
        
        for j, ep2 in enumerate(endpoints):
            if i != j:  # Don't calculate traffic to self
                ep2_name = ep2.get('name', f'EP{j}')
                ep2_access = ep2.get('access_device_intf', '').split(':')[0] if ep2.get('access_device_intf') else None
                
                # Only calculate if both endpoints have access devices
                if ep1_access and ep2_access and ep1_access in G and ep2_access in G:
                    try:
                        # Find shortest path between access devices
                        path = nx.shortest_path(G, ep1_access, ep2_access)
                        
                        # Calculate traffic for this flow (simplified: equal distribution)
                        flow_traffic = ep1_traffic / (len(endpoints) - 1)  # Distribute traffic equally
                        
                        # Add traffic to each link in the path
                        for k in range(len(path) - 1):
                            a_dev, b_dev = path[k], path[k + 1]
                            
                            # Find the corresponding link
                            for l in topo.links:
                                a_dev_link, _ = l.a.split(":")
                                b_dev_link, _ = l.b.split(":")
                                if ((a_dev == a_dev_link and b_dev == b_dev_link) or 
                                    (a_dev == b_dev_link and b_dev == a_dev_link)):
                                    link_key = f"{l.a}--{l.b}"
                                    link_loads[link_key]["peak"] += flow_traffic
                                    link_loads[link_key]["avg"] += float(ep1.get('avg_mbps', 0)) / (len(endpoints) - 1)
                                    link_loads[link_key]["flows"].append({
                                        "source": ep1_name,
                                        "destination": ep2_name,
                                        "traffic_mbps": flow_traffic,
                                        "path": path
                                    })
                                    break
                        
                        # Store path information
                        if ep1_name not in endpoint_paths:
                            endpoint_paths[ep1_name] = {
                                'access_device': ep1_access,
                                'peak_mbps': ep1_traffic,
                                'avg_mbps': float(ep1.get('avg_mbps', 0)),
                                'paths': []
                            }
                        
                        endpoint_paths[ep1_name]['paths'].append({
                            'destination': ep2_name,
                            'path': path,
                            'traffic': flow_traffic
                        })
                        
                    except nx.NetworkXNoPath:
                        continue

    # Flag overloaded links and generate recommendations
    overloads = []
    load_balancing_recommendations = []
    
    for link_key, load_data in link_loads.items():
        if load_data["capacity"] and load_data["peak"] > 0.8 * load_data["capacity"]:
            overloads.append({
                "link": link_key,
                "peak": load_data["peak"],
                "capacity": load_data["capacity"],
                "utilization": f"{(load_data['peak'] / load_data['capacity'] * 100):.1f}%",
                "flows": load_data["flows"]
            })
            
            # Generate load balancing recommendations
            if load_data["peak"] > load_data["capacity"]:
                load_balancing_recommendations.append({
                    "link": link_key,
                    "issue": "Link overloaded",
                    "current_utilization": f"{(load_data['peak'] / load_data['capacity'] * 100):.1f}%",
                    "recommendations": [
                        "Enable ECMP (Equal Cost Multi-Path) routing",
                        "Implement LACP (Link Aggregation) for higher capacity",
                        "Route low-priority traffic via secondary paths",
                        "Consider QoS prioritization for critical flows"
                    ]
                })
            else:
                load_balancing_recommendations.append({
                    "link": link_key,
                    "issue": "High utilization warning",
                    "current_utilization": f"{(load_data['peak'] / load_data['capacity'] * 100):.1f}%",
                    "recommendations": [
                        "Monitor link utilization closely",
                        "Prepare backup path activation",
                        "Consider bandwidth upgrade if trend continues"
                    ]
                })

    # ECMP analysis
    ecmp_opportunities = []
    for node in G.nodes():
        neighbors = list(G.neighbors(node))
        if len(neighbors) > 1:
            # Check if multiple paths exist to same destination
            for neighbor in neighbors:
                paths_to_neighbor = list(nx.all_simple_paths(G, node, neighbor))
                if len(paths_to_neighbor) > 1:
                    ecmp_opportunities.append({
                        "device": node,
                        "destination": neighbor,
                        "available_paths": len(paths_to_neighbor),
                        "recommendation": "Enable ECMP for load distribution"
                    })

    # Calculate total network statistics
    total_peak_traffic = sum(float(ep.get('peak_mbps', 0)) for ep in endpoints)
    total_avg_traffic = sum(float(ep.get('avg_mbps', 0)) for ep in endpoints)
    
    # Calculate network-wide utilization
    total_capacity = sum(load_data["capacity"] for load_data in link_loads.values() if load_data["capacity"])
    network_utilization = (total_peak_traffic / total_capacity * 100) if total_capacity > 0 else 0

    return {
        "links": {k: {
            "peak": v["peak"],
            "avg": v["avg"], 
            "capacity": v["capacity"],
            "utilization": f"{(v['peak'] / v['capacity'] * 100):.1f}%" if v["capacity"] else "N/A",
            "flows": v["flows"]
        } for k, v in link_loads.items()},
        "overloads": overloads,
        "load_balancing_recommendations": load_balancing_recommendations,
        "ecmp_opportunities": ecmp_opportunities,
        "endpoint_analysis": {
            "total_endpoints": len(endpoints),
            "total_traffic_peak": total_peak_traffic,
            "total_traffic_avg": total_avg_traffic,
            "network_utilization": f"{network_utilization:.1f}%"
        },
        "traffic_flow_summary": {
            "total_flows": sum(len(v["flows"]) for v in link_loads.values()),
            "active_links": len([v for v in link_loads.values() if v["peak"] > 0]),
            "highest_utilization": max([(v["peak"] / v["capacity"] * 100) for v in link_loads.values() if v["capacity"]], default=0)
        }
    }
