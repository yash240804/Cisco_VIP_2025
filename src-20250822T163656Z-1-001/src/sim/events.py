# src/cli.py
import argparse, os, json
from parser.cisco_parser import parse_config
from topo.infer import build_topology
from analysis.validate import run_validations
from analysis.capacity import analyze_capacity
from sim.runtime import Simulator

# utility: convert Topology dataclass to dict for JSON
def topo_to_dict(topo):
    return {
        "devices": {k:v.__dict__ for k,v in topo.devices.items()},
        "links": [l.__dict__ for l in topo.links]
    }

# utility: load topology from JSON
def load_topo(path):
    with open(path) as f:
        data = json.load(f)
    from model.devices import Topology
    topo = Topology()
    topo.devices = data["devices"]
    topo.links = data["links"]
    return topo

# placeholder: generate PNG (optional: use graphviz)
def render_dot(topo, path):
    try:
        import networkx as nx
        import matplotlib.pyplot as plt
        G = nx.Graph()
        for l in topo.links:
            G.add_edge(l["a"], l["b"])
        plt.figure(figsize=(8,6))
        nx.draw(G, with_labels=True, node_color="lightblue", node_size=1500)
        plt.savefig(path)
        plt.close()
    except Exception as e:
        print(f"Could not render PNG: {e}")

# -------------------- commands --------------------
def cmd_build(args):
    devices = {}
    for root, _, files in os.walk(args.conf):
        for f in files:
            if f.endswith(".dump"):
                name = os.path.basename(root)
                text = open(os.path.join(root, f)).read()
                devices[name] = parse_config(name, text)
    topo = build_topology(devices)
    os.makedirs("out", exist_ok=True)
    json.dump(topo_to_dict(topo), open("out/topology.json","w"), indent=2)
    render_dot(topo, "out/topology.png")
    print("Topology built and saved to out/topology.json and out/topology.png")

def cmd_analyze(args):
    topo = load_topo("out/topology.json")
    v = run_validations(topo)
    json.dump(v, open("out/report_validations.json","w"), indent=2)
    c = analyze_capacity(topo, endpoints_path=getattr(args,"endpoints",None))
    json.dump(c, open("out/report_capacity.json","w"), indent=2)
    print("Analysis complete. Reports saved in out/")

def cmd_simulate(args):
    topo = load_topo("out/topology.json")
    sim = Simulator(topo, ipc_backend=args.ipc)
    if args.scenario == "day1":
        sim.enqueue_power_on_all()
        sim.enqueue_event(("OSPF_DISCOVERY", {}), t=1.0)
    if args.fail:
        sim.enqueue_link_failure(args.fail, t=1.0)
    sim.run(until=args.until, pause_at=args.pause_at)
    sim.dump_logs("out/sim_logs")
    print(f"Simulation completed. Logs are in out/sim_logs/")

# -------------------- main --------------------
def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd")

    b = sp.add_parser("build")
    b.add_argument("--conf", required=True, help="Path to config directory")
    b.add_argument("--endpoints", help="Optional endpoints CSV path")

    a = sp.add_parser("analyze")
    a.add_argument("--endpoints", help="Optional endpoints CSV path")

    s = sp.add_parser("simulate")
    s.add_argument("--scenario", choices=["day1","day2"], default="day1")
    s.add_argument("--ipc", choices=["fifo","tcp"], default="fifo")
    s.add_argument("--fail", help="Fail link format: DEV:IFACE")
    s.add_argument("--until", type=float, default=60.0)
    s.add_argument("--pause_at", type=float)

    args = ap.parse_args()
    if not args.cmd:
        ap.print_help()
        return

    {"build":cmd_build,"analyze":cmd_analyze,"simulate":cmd_simulate}[args.cmd](args)

if __name__ == "__main__":
    main()
