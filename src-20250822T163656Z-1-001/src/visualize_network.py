#!/usr/bin/env python3
"""
Enhanced Network Topology Visualization
Creates Packet Tracer-like network diagrams with detailed interface information
"""

import json
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.patches import FancyBboxPatch, Circle, Rectangle
import numpy as np

def create_packet_tracer_style_topology(topology_file, output_file):
    """Create a Packet Tracer-style network topology diagram"""
    
    # Load topology data
    with open(topology_file, 'r') as f:
        data = json.load(f)
    
    # Create figure
    fig, ax = plt.subplots(1, 1, figsize=(16, 12))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis('off')
    
    # Colors for different device types
    colors = {
        'router': '#FF6B6B',
        'switch': '#4ECDC4', 
        'access': '#45B7D1',
        'core': '#FF8C42',
        'distribution': '#96CEB4'
    }
    
    # Device positions (manually positioned for better layout)
    device_positions = {
        'R1': (2, 7),
        'R2': (5, 7), 
        'R3': (8, 7)
    }
    
    # Draw devices
    for device_name, device_data in data['devices'].items():
        if device_name in device_positions:
            x, y = device_positions[device_name]
            role = device_data['role']
            
            # Draw device icon (router/switch)
            if device_data['type'] == 'router':
                # Router icon (rectangle with rounded corners)
                router_box = FancyBboxPatch(
                    (x-0.8, y-0.6), 1.6, 1.2,
                    boxstyle="round,pad=0.1",
                    facecolor=colors.get(role, colors['router']),
                    edgecolor='black',
                    linewidth=2
                )
                ax.add_patch(router_box)
                
                # Add router symbol (antenna-like lines)
                ax.plot([x-0.3, x-0.3], [y+0.4, y+0.6], 'k-', linewidth=2)
                ax.plot([x+0.3, x+0.3], [y+0.4, y+0.6], 'k-', linewidth=2)
                
            else:
                # Switch icon (rectangle)
                switch_box = Rectangle(
                    (x-0.8, y-0.6), 1.6, 1.2,
                    facecolor=colors.get(role, colors['switch']),
                    edgecolor='black',
                    linewidth=2
                )
                ax.add_patch(switch_box)
            
            # Device name
            ax.text(x, y+0.8, device_name, 
                   ha='center', va='center', 
                   fontsize=14, fontweight='bold')
            
            # Device role
            ax.text(x, y-0.8, f"({role.upper()})", 
                   ha='center', va='center', 
                   fontsize=10, fontstyle='italic')
            
            # Interface information
            interface_y = y - 1.2
            for iface_name, iface_data in device_data['interfaces'].items():
                if iface_data['ipv4']:
                    ip_text = f"{iface_name}: {iface_data['ipv4']}"
                    ax.text(x, interface_y, ip_text, 
                           ha='center', va='center', 
                           fontsize=8, 
                           bbox=dict(boxstyle="round,pad=0.2", 
                                   facecolor="white", alpha=0.8))
                    interface_y -= 0.3
    
    # Draw links
    for link in data['links']:
        a_dev, a_if = link['a'].split(':')
        b_dev, b_if = link['b'].split(':')
        
        if a_dev in device_positions and b_dev in device_positions:
            x1, y1 = device_positions[a_dev]
            x2, y2 = device_positions[b_dev]
            
            # Draw link line
            ax.plot([x1, x2], [y1, y2], 'k-', linewidth=3, alpha=0.7)
            
            # Add interface labels on the link
            mid_x, mid_y = (x1 + x2) / 2, (y1 + y2) / 2
            
            # Interface labels
            ax.text(mid_x - 0.3, mid_y + 0.2, a_if, 
                   ha='center', va='center', 
                   fontsize=8, fontweight='bold',
                   bbox=dict(boxstyle="round,pad=0.2", 
                           facecolor="yellow", alpha=0.8))
            
            ax.text(mid_x + 0.3, mid_y - 0.2, b_if, 
                   ha='center', va='center', 
                   fontsize=8, fontweight='bold',
                   bbox=dict(boxstyle="round,pad=0.2", 
                           facecolor="yellow", alpha=0.8))
    
    # Add subnet information
    subnet_info = []
    for device_name, device_data in data['devices'].items():
        for iface_name, iface_data in device_data['interfaces'].items():
            if iface_data['ipv4']:
                ip = iface_data['ipv4']
                if '/' in ip:
                    ip_addr, prefix = ip.split('/')
                    subnet = f"{ip_addr.rsplit('.', 1)[0]}.0/{prefix}"
                    if subnet not in subnet_info:
                        subnet_info.append(subnet)
    
    # Display subnet information
    subnet_text = "Subnets:\n" + "\n".join(subnet_info[:5])  # Show first 5 subnets
    ax.text(1, 2, subnet_text, 
           fontsize=10, 
           bbox=dict(boxstyle="round,pad=0.5", 
                   facecolor="lightgray", alpha=0.9))
    
    # Add title
    ax.text(5, 9.5, "Network Topology - Packet Tracer Style", 
           ha='center', va='center', 
           fontsize=20, fontweight='bold')
    
    # Add statistics
    stats_text = f"Devices: {len(data['devices'])} | Links: {len(data['links'])} | Subnets: {len(subnet_info)}"
    ax.text(5, 0.5, stats_text, 
           ha='center', va='center', 
           fontsize=12, fontweight='bold')
    
    # Add legend
    legend_elements = [
        patches.Patch(color=colors['router'], label='Router'),
        patches.Patch(color=colors['switch'], label='Switch'),
        patches.Patch(color=colors['access'], label='Access Layer'),
        patches.Patch(color=colors['core'], label='Core Layer')
    ]
    ax.legend(handles=legend_elements, loc='upper right', fontsize=12)
    
    # Save the diagram
    plt.tight_layout()
    plt.savefig(output_file, dpi=300, bbox_inches='tight', 
               facecolor='white', edgecolor='none')
    plt.close()
    
    print(f"Packet Tracer-style topology saved to {output_file}")

def main():
    """Main function to generate enhanced topology visualization"""
    try:
        create_packet_tracer_style_topology('out/topology.json', 'out/topology_packettracer.png')
        print("Enhanced Packet Tracer-style visualization created successfully!")
    except Exception as e:
        print(f"Error creating enhanced visualization: {e}")

if __name__ == "__main__":
    main()
