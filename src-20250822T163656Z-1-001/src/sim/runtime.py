# src/sim/runtime.py
import threading, time, heapq, json, os
from queue import Queue
from collections import defaultdict
import networkx as nx

class DeviceThread(threading.Thread):
    def __init__(self, name):
        super().__init__(daemon=True)
        self.name = name
        self.rx = Queue()             # incoming messages
        self.tx_links = []            # list of peer queues
        self.logs = []                # (timestamp, direction, message)
        self.running = True
        
        # ARP table
        self.arp_table = {}           # ip -> mac
        self.arp_cache = {}           # ip -> (mac, timestamp)
        
        # OSPF state
        self.ospf_neighbors = {}      # neighbor_ip -> state
        self.ospf_adjacencies = {}    # neighbor_ip -> adjacency_state
        
        # Statistics
        self.stats = {
            "messages_sent": 0,
            "messages_received": 0,
            "arp_requests": 0,
            "arp_replies": 0,
            "ospf_hellos": 0,
            "ospf_adjacencies": 0
        }

    def run(self):
        while self.running:
            try:
                msg = self.rx.get(timeout=0.1)
                self.handle(msg)
            except:
                continue

    def handle(self, msg):
        self.logs.append((time.time(), "RX", msg))
        self.stats["messages_received"] += 1
        
        msg_type = msg.get("type")
        
        if msg_type == "HELLO":
            # OSPF Hello message
            self.stats["ospf_hellos"] += 1
            neighbor = msg.get("from")
            if neighbor:
                self.ospf_neighbors[neighbor] = "TWO_WAY"
                # Reply with Hello
                self.send_all({"type":"HELLO_REPLY","from":self.name})
                
                # Simulate adjacency establishment
                if neighbor not in self.ospf_adjacencies:
                    self.ospf_adjacencies[neighbor] = "FULL"
                    self.stats["ospf_adjacencies"] += 1
                    self.logs.append((time.time(), "INFO", f"OSPF adjacency established with {neighbor}"))
        
        elif msg_type == "ARP_REQUEST":
            # ARP request
            self.stats["arp_requests"] += 1
            target_ip = msg.get("target_ip")
            source_ip = msg.get("source_ip")
            source_mac = msg.get("source_mac")
            
            # Check if we have the target IP
            if target_ip in self.arp_table:
                # Send ARP reply
                self.send_all({
                    "type": "ARP_REPLY",
                    "target_ip": target_ip,
                    "target_mac": self.arp_table[target_ip],
                    "source_ip": source_ip,
                    "source_mac": source_mac
                })
                self.stats["arp_replies"] += 1
        
        elif msg_type == "ARP_REPLY":
            # ARP reply
            target_ip = msg.get("target_ip")
            target_mac = msg.get("target_mac")
            self.arp_cache[target_ip] = (target_mac, time.time())
            self.logs.append((time.time(), "INFO", f"ARP resolved {target_ip} -> {target_mac}"))

    def send_all(self, msg):
        for q in self.tx_links:
            q.put(msg)
        self.logs.append((time.time(), "TX", msg))
        self.stats["messages_sent"] += 1

class Simulator:
    def __init__(self, topo, ipc_backend="fifo"):
        self.topo = topo
        self.dev_threads = {}
        self.link_status = {}  # link -> status (up/down)
        
        for name in topo.devices.keys():
            self.dev_threads[name] = DeviceThread(name)

        # Wire queues for each link (bidirectional)
        for l in topo.links:
            a_dev,_ = l.a.split(":")
            b_dev,_ = l.b.split(":")
            qa = self.dev_threads[a_dev].rx
            qb = self.dev_threads[b_dev].rx
            self.dev_threads[a_dev].tx_links.append(qb)
            self.dev_threads[b_dev].tx_links.append(qa)
            
            # Initialize link status
            self.link_status[f"{l.a}--{l.b}"] = "up"

        self.events = []    # heapq of (time, event)
        self.now = 0.0
        self.paused = False
        self.pause_state = None

    def enqueue_event(self, ev, t):
        heapq.heappush(self.events, (t, ev))

    def enqueue_power_on_all(self):
        self.enqueue_event(("POWER_ON_ALL",{}), t=0.0)

    def enqueue_link_failure(self, devif, t):
        # devif = "R2:Fa0/1" format
        self.enqueue_event(("LINK_DOWN",{"devif":devif}), t)

    def enqueue_arp_request(self, source_device, target_ip, t):
        self.enqueue_event(("ARP_REQUEST", {
            "source_device": source_device,
            "target_ip": target_ip
        }), t)

    def pause_simulation(self):
        """Pause simulation and save state"""
        self.paused = True
        self.pause_state = {
            "time": self.now,
            "events": self.events.copy(),
            "device_states": {}
        }
        
        # Save device states
        for name, dt in self.dev_threads.items():
            self.pause_state["device_states"][name] = {
                "arp_cache": dt.arp_cache.copy(),
                "ospf_adjacencies": dt.ospf_adjacencies.copy(),
                "stats": dt.stats.copy()
            }
        
        print(f"Simulation paused at time {self.now:.2f}s")

    def resume_simulation(self):
        """Resume simulation from saved state"""
        if not self.pause_state:
            print("No pause state to resume from")
            return
        
        self.paused = False
        self.now = self.pause_state["time"]
        self.events = self.pause_state["events"]
        
        # Restore device states
        for name, dt in self.dev_threads.items():
            if name in self.pause_state["device_states"]:
                state = self.pause_state["device_states"][name]
                dt.arp_cache = state["arp_cache"]
                dt.ospf_adjacencies = state["ospf_adjacencies"]
                dt.stats = state["stats"]
        
        print(f"Simulation resumed from time {self.now:.2f}s")

    def run(self, until=60.0, pause_at=None):
        # start all device threads
        for dt in self.dev_threads.values():
            dt.start()

        while self.events and not self.paused:
            t, ev = heapq.heappop(self.events)
            if pause_at is not None and t >= pause_at:
                self.pause_simulation()
                break
            self.now = t
            self._dispatch(ev)
            if t >= until:
                break

        # allow threads to process remaining messages
        if not self.paused:
            time.sleep(0.5)
            # stop threads
            for dt in self.dev_threads.values():
                dt.running = False

    def _dispatch(self, ev):
        etype, payload = ev
        if etype == "POWER_ON_ALL":
            for dt in self.dev_threads.values():
                dt.send_all({"type":"HELLO","from":dt.name})
                # Initialize ARP table with local interfaces
                for iface in self.topo.devices[dt.name].interfaces.values():
                    if iface.ipv4:
                        dt.arp_table[str(iface.ipv4.ip)] = f"MAC_{dt.name}_{iface.name}"
        
        elif etype == "LINK_DOWN":
            devif = payload["devif"]
            dev, iface = devif.split(":")
            
            # Mark link as down
            for l in self.topo.links:
                if l.a == devif or l.b == devif:
                    link_key = f"{l.a}--{l.b}"
                    self.link_status[link_key] = "down"
                    
                    # Remove queues for this link
                    dt = self.dev_threads[dev]
                    other_dev = l.b.split(":")[0] if l.a == devif else l.a.split(":")[0]
                    other_queue = self.dev_threads[other_dev].rx
                    
                    # Remove the queue from tx_links
                    dt.tx_links = [q for q in dt.tx_links if q != other_queue]
                    
                    # Log the failure
                    dt.logs.append((self.now, "ERROR", f"Link {devif} failed"))
                    self.dev_threads[other_dev].logs.append((self.now, "ERROR", f"Link {devif} failed"))
                    break
        
        elif etype == "ARP_REQUEST":
            source_device = payload["source_device"]
            target_ip = payload["target_ip"]
            
            if source_device in self.dev_threads:
                dt = self.dev_threads[source_device]
                dt.send_all({
                    "type": "ARP_REQUEST",
                    "target_ip": target_ip,
                    "source_ip": "192.168.1.1",  # Simplified
                    "source_mac": f"MAC_{source_device}"
                })

    def analyze_link_failure_impact(self, failed_link):
        """Analyze impact of link failure on endpoints"""
        # Mark link as failed
        self.link_status[failed_link] = "down"
        
        # Build connectivity graph excluding failed link
        G = nx.Graph()
        for l in self.topo.links:
            link_key = f"{l.a}--{l.b}"
            if link_key != failed_link:
                a_dev, _ = l.a.split(":")
                b_dev, _ = l.b.split(":")
                G.add_edge(a_dev, b_dev)
        
        # Find disconnected components
        components = list(nx.connected_components(G))
        
        impact_analysis = {
            "failed_link": failed_link,
            "disconnected_components": len(components),
            "affected_devices": [],
            "endpoint_impact": []
        }
        
        if len(components) > 1:
            # Some devices are disconnected
            for component in components:
                impact_analysis["affected_devices"].extend(list(component))
        
        return impact_analysis

    def dump_logs(self, outdir):
        os.makedirs(outdir, exist_ok=True)
        
        # Device logs
        for name, dt in self.dev_threads.items():
            with open(f"{outdir}/{name}.log","w") as f:
                for ts, dir, msg in dt.logs:
                    f.write(f"{ts:.3f} {dir} {msg}\n")
        
        # Statistics summary
        stats_summary = {}
        for name, dt in self.dev_threads.items():
            stats_summary[name] = dt.stats
        
        with open(f"{outdir}/statistics.json", "w") as f:
            json.dump(stats_summary, f, indent=2)
        
        # Link status
        with open(f"{outdir}/link_status.json", "w") as f:
            json.dump(self.link_status, f, indent=2)
