# src/parser/cisco_parser.py
import re
from ipaddress import ip_interface
from model.devices import Device, Interface, Routing

IFACE_RE = re.compile(r'^interface\s+(\S+)')
IP_RE    = re.compile(r'ip address\s+(\d+\.\d+\.\d+\.\d+)\s+(\d+\.\d+\.\d+\.\d+)')
DESCR_RE = re.compile(r'description\s+(.+)')
MTU_RE   = re.compile(r'mtu\s+(\d+)')
BWD_RE   = re.compile(r'bandwidth\s+(\d+)')
VLAN_RE  = re.compile(r'^vlan\s+(\d+)')
VLAN_NAME_RE = re.compile(r'^\s*name\s+(.+)')
SW_MODE_RE = re.compile(r'switchport mode\s+(access|trunk)')
SW_ACC_RE  = re.compile(r'switchport access vlan\s+(\d+)')
SW_TRUNK_RE= re.compile(r'allowed vlan\s+(.+)')
OSPF_RE  = re.compile(r'^router ospf\s+(\d+)')
OSPF_NET = re.compile(r'network\s+(\d+\.\d+\.\d+\.\d+)\s+(\d+\.\d+\.\d+\.\d+)\s+area\s+(\S+)')
BGP_RE   = re.compile(r'^router bgp\s+(\d+)')
BGP_NBR  = re.compile(r'neighbor\s+(\d+\.\d+\.\d+\.\d+)\s+remote-as\s+(\d+)')

def parse_config(name: str, text: str) -> Device:
    dev = Device(name=name)
    cur = None
    in_vlan = None
    in_ospf = None
    in_bgp = False

    for line in text.splitlines():
        line = line.strip()
        # Interface block
        m = IFACE_RE.match(line)
        if m:
            ifname = m.group(1)
            cur = dev.interfaces.setdefault(ifname, Interface(name=ifname))
            continue

        if cur:
            if (m:=IP_RE.search(line)):
                ip, mask = m.groups()
                cur.ipv4 = ip_interface(f"{ip}/{mask}")
            if (m:=DESCR_RE.search(line)):
                cur.description = m.group(1)
            if (m:=MTU_RE.search(line)):
                cur.mtu = int(m.group(1))
            if (m:=BWD_RE.search(line)):
                cur.bandwidth_mbps = int(m.group(1))/1000.0
            if (m:=SW_MODE_RE.search(line)):
                cur.l2_mode = m.group(1)
            if (m:=SW_ACC_RE.search(line)):
                cur.vlan = int(m.group(1))
            if (m:=SW_TRUNK_RE.search(line)):
                parts = []
                for tok in m.group(1).split(','):
                    if '-' in tok:
                        a,b = map(int, tok.split('-'))
                        parts.extend(range(a,b+1))
                    else:
                        parts.append(int(tok))
                cur.trunk_vlans = parts
            continue

        # VLAN block
        if (m:=VLAN_RE.match(line)):
            in_vlan = int(m.group(1)); dev.vlans[in_vlan] = f"VLAN{in_vlan}"; continue
        if in_vlan and (m:=VLAN_NAME_RE.match(line)):
            dev.vlans[in_vlan] = m.group(1); continue
        if line.startswith('!'):
            in_vlan = None

        # OSPF block
        if (m:=OSPF_RE.match(line)):
            in_ospf = int(m.group(1))
            dev.routing.ospf_processes.setdefault(in_ospf, {"networks":[]})
            continue
        if in_ospf and (m:=OSPF_NET.search(line)):
            net, wildcard, area = m.groups()
            w = sum([bin(int(o)).count('1') for o in wildcard.split('.')])
            masklen = 32 - w
            dev.routing.ospf_processes[in_ospf]["networks"].append((f"{net}/{masklen}", area))
            continue
        if line.startswith('router ') and not line.startswith('router ospf'):
            in_ospf = None

        # BGP block
        if (m:=BGP_RE.match(line)):
            dev.routing.bgp["asn"] = int(m.group(1)); dev.routing.bgp["neighbors"]=[]; in_bgp=True
            continue
        if in_bgp and (m:=BGP_NBR.search(line)):
            ip, asn = m.groups()
            dev.routing.bgp["neighbors"].append({"ip": ip, "asn": int(asn)})
    return dev
