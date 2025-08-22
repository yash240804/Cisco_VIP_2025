# src/model/devices.py
from ipaddress import IPv4Interface
from dataclasses import dataclass, field
from typing import Dict, List, Optional

@dataclass
class Interface:
    name: str
    ipv4: Optional[IPv4Interface] = None
    vlan: Optional[int] = None
    mtu: Optional[int] = None
    bandwidth_mbps: Optional[float] = None
    description: str = ""
    l2_mode: Optional[str] = None        # "access" | "trunk"
    trunk_vlans: List[int] = field(default_factory=list)
    connected_to: Optional[str] = None   # "R2:Gi0/1"

@dataclass
class Routing:
    ospf_processes: Dict[int, Dict] = field(default_factory=dict)  # process -> {"networks":[...]}
    bgp: Dict = field(default_factory=dict)  # {"asn":int,"neighbors":[{"ip":..., "asn":...}]}

@dataclass
class Device:
    name: str
    role: str = "unknown"                 # core/distribution/access
    type: str = "router"                  # router/switch/l3switch
    loopbacks: List[IPv4Interface] = field(default_factory=list)
    interfaces: Dict[str, Interface] = field(default_factory=dict)
    vlans: Dict[int, str] = field(default_factory=dict)            # id -> name
    mtu_default: Optional[int] = None
    routing: Routing = field(default_factory=Routing)

@dataclass
class Link:
    a: str
    b: str
    layer: int
    mtu: Optional[int] = None
    bandwidth_mbps: Optional[float] = None

@dataclass
class Endpoint:
    name: str
    ip: IPv4Interface
    vlan: Optional[int] = None
    access_device_intf: Optional[str] = None
    app: Optional[str] = None
    peak_mbps: float = 0.0
    avg_mbps: float = 0.0

@dataclass
class Topology:
    devices: Dict[str, Device] = field(default_factory=dict)
    links: List[Link] = field(default_factory=list)
    hierarchy: Dict[str, List[str]] = field(default_factory=dict)  # core/distribution/access -> [device_names]
