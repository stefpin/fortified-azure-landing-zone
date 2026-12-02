#!/usr/bin/env python3
"""LZ traffic visualizer - controller.

Starts probes on the traffic agents, collects their results, works out the path each flow takes
through the landing zone, adds firewall evidence from the SIEM (ClickHouse) and streams it all to
the browser UI with Server-Sent Events. Python 3.9+, standard library only.

    python tvcontroller.py --config controller.json      then open http://127.0.0.1:8090
"""
import argparse
import collections
import hashlib
import hmac
import http.client
import http.server
import ipaddress
import json
import os
import queue
import re
import sys
import threading
import time
import urllib.parse
import urllib.request
import uuid

VERSION = "1.1.0"
HERE = os.path.dirname(os.path.abspath(__file__))
_log_lock = threading.Lock()
LOG_FILE = None


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    with _log_lock:
        if LOG_FILE:
            try:
                if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 2_000_000:
                    os.replace(LOG_FILE, LOG_FILE + ".1")
                with open(LOG_FILE, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
            except OSError:
                pass
        elif sys.stderr is not None:
            print(line, file=sys.stderr, flush=True)


NET = ipaddress.ip_network

# ----------------------------------------------------------------------------- topology (drawing)
TOPOLOGY = {
    "view": [0, 0, 1600, 900],
    "groups": [
        {"id": "g-onprem", "x": 12, "y": 44, "w": 424, "h": 846, "label": "On-premises (simulated)", "kind": "onprem"},
        {"id": "g-dc", "x": 30, "y": 88, "w": 388, "h": 360, "label": "Data centre · 2 ISPs", "kind": "site"},
        {"id": "g-br", "x": 30, "y": 560, "w": 388, "h": 310, "label": "Branch office", "kind": "site"},
        {"id": "g-inet", "x": 448, "y": 44, "w": 364, "h": 846, "label": "Internet", "kind": "internet"},
        {"id": "g-azure", "x": 824, "y": 44, "w": 764, "h": 846, "label": "Azure · Indonesia Central", "kind": "azure"},
        {"id": "g-hub", "x": 842, "y": 88, "w": 344, "h": 782, "label": "Hub VNet 10.6.0.0/22", "kind": "vnet"},
        {"id": "g-app1", "x": 1204, "y": 88, "w": 366, "h": 240, "label": "Spoke App1 · 10.4.0.0/16", "kind": "vnet"},
        {"id": "g-app2", "x": 1204, "y": 346, "w": 366, "h": 240, "label": "Spoke App2 (AKS) · 10.5.0.0/16", "kind": "vnet"},
        {"id": "g-siem", "x": 1204, "y": 604, "w": 366, "h": 266, "label": "Spoke SIEM · 10.6.8.0/22", "kind": "vnet"},
    ],
    "nodes": [
        {"id": "dc-srv", "x": 122, "y": 300, "label": "DC server", "sub": "172.16.11.10", "kind": "server", "agent": "dc-srv"},
        {"id": "dc-fgt", "x": 322, "y": 300, "label": "DC FortiGate", "sub": "SD-WAN · ISP1 + ISP2", "kind": "fortigate"},
        {"id": "br-srv", "x": 122, "y": 735, "label": "Branch server", "sub": "172.16.21.10", "kind": "server", "agent": "br-srv"},
        {"id": "br-fgt", "x": 322, "y": 735, "label": "Branch FortiGate", "sub": "1 ISP", "kind": "fortigate"},
        {"id": "inet", "x": 630, "y": 500, "label": "Internet", "sub": "", "kind": "cloud", "w": 190, "h": 104},
        {"id": "client", "x": 630, "y": 800, "label": "Internet user", "sub": "client VM 198.51.100.30", "kind": "client",
         "agent": "client", "w": 196},
        {"id": "jump", "x": 1014, "y": 150, "label": "Jump VM (mgmt)", "sub": "10.6.1.68", "kind": "server", "agent": "jump"},
        {"id": "vpn-fgt", "x": 1014, "y": 290, "label": "VPN FortiGate", "sub": "10.6.0.132", "kind": "fortigate"},
        {"id": "fwb", "x": 1072, "y": 430, "label": "FortiWeb WAF", "sub": "10.6.1.36", "kind": "fortiweb"},
        {"id": "edge", "x": 1072, "y": 590, "label": "Edge FortiGate HA", "sub": "via ILB 10.6.0.68", "kind": "fortigate",
         "w": 178},
        {"id": "plb", "x": 912, "y": 730, "label": "Public LB", "sub": "203.0.113.10", "kind": "lb", "w": 118, "h": 50},
        {"id": "app1", "x": 1387, "y": 215, "label": "App1 web VM", "sub": "10.4.1.4", "kind": "server", "agent": "app1"},
        {"id": "app2", "x": 1387, "y": 470, "label": "App2 on AKS", "sub": "service 10.5.3.250", "kind": "aks", "agent": "app2"},
        {"id": "siem-net", "x": 1226, "y": 752, "label": "", "kind": "anchor"},
        {"id": "collector", "x": 1400, "y": 700, "label": "SIEM collector", "sub": "10.6.8.4", "kind": "server",
         "agent": "collector"},
        {"id": "clickhouse", "x": 1400, "y": 808, "label": "ClickHouse", "sub": "10.6.8.5", "kind": "db", "agent": "clickhouse"},
    ],
    "links": [
        {"id": "lan-dc", "a": "dc-srv", "b": "dc-fgt", "kind": "lan"},
        {"id": "lan-br", "a": "br-srv", "b": "br-fgt", "kind": "lan"},
        {"id": "tun-dc-isp1", "a": "dc-fgt", "b": "vpn-fgt", "kind": "tunnel", "curve": -120, "label": "IPsec via ISP1"},
        {"id": "tun-dc-isp2", "a": "dc-fgt", "b": "vpn-fgt", "kind": "tunnel", "curve": -42, "label": "IPsec via ISP2"},
        {"id": "tun-br-hub", "a": "br-fgt", "b": "vpn-fgt", "kind": "tunnel", "curve": 160, "label": "IPsec branch – hub"},
        {"id": "tun-dc-br", "a": "dc-fgt", "b": "br-fgt", "kind": "tunnel", "curve": -150, "label": "IPsec DC – branch"},
        {"id": "wan-dc", "a": "dc-fgt", "b": "inet", "kind": "wan"},
        {"id": "wan-br", "a": "br-fgt", "b": "inet", "kind": "wan"},
        {"id": "wan-client", "a": "client", "b": "inet", "kind": "wan"},
        {"id": "inet-plb", "a": "inet", "b": "plb", "kind": "wan"},
        {"id": "plb-edge", "a": "plb", "b": "edge", "kind": "hub"},
        {"id": "edge-fwb", "a": "edge", "b": "fwb", "kind": "hub"},
        {"id": "fwb-app1", "a": "fwb", "b": "app1", "kind": "peer"},
        {"id": "fwb-app2", "a": "fwb", "b": "app2", "kind": "peer"},
        {"id": "edge-app1", "a": "edge", "b": "app1", "kind": "udr"},
        {"id": "edge-app2", "a": "edge", "b": "app2", "kind": "udr"},
        {"id": "edge-siem", "a": "edge", "b": "siem-net", "kind": "udr"},
        {"id": "vpn-app1", "a": "vpn-fgt", "b": "app1", "kind": "udr"},
        {"id": "vpn-app2", "a": "vpn-fgt", "b": "app2", "kind": "udr"},
        {"id": "vpn-siem", "a": "vpn-fgt", "b": "siem-net", "kind": "udr"},
        {"id": "jump-vpn", "a": "jump", "b": "vpn-fgt", "kind": "udr"},
        {"id": "jump-edge", "a": "jump", "b": "edge", "kind": "udr", "curve": 95},
        {"id": "jump-app1", "a": "jump", "b": "app1", "kind": "peer"},
        {"id": "jump-app2", "a": "jump", "b": "app2", "kind": "peer"},
        {"id": "jump-siem", "a": "jump", "b": "siem-net", "kind": "peer", "curve": -60},
        {"id": "siem-col", "a": "siem-net", "b": "collector", "kind": "lan"},
        {"id": "siem-ch", "a": "siem-net", "b": "clickhouse", "kind": "lan"},
    ],
}
_PAIRS = collections.defaultdict(list)
for _l in TOPOLOGY["links"]:
    _PAIRS[frozenset((_l["a"], _l["b"]))].append(_l["id"])

# Address plan -> (zone, diagram node). Most specific first.
_CLASS_DEFS = [
    ("dc", "dc-srv", "172.16.11.0/24"), ("dc", "dc-fgt", "172.16.10.0/23"),
    ("dc", "dc-fgt", "192.0.2.41/32"), ("dc", "dc-fgt", "192.0.2.42/32"),
    ("br", "br-srv", "172.16.21.0/24"), ("br", "br-fgt", "172.16.20.0/23"), ("br", "br-fgt", "192.0.2.51/32"),
    ("app1", "app1", "10.4.0.0/16"), ("app2", "app2", "10.5.0.0/16"),
    ("mgmt", "jump", "10.6.1.64/27"), ("fwb", "fwb", "10.6.1.32/27"),
    ("hubfgt", "vpn-fgt", "10.6.0.128/26"), ("hubfgt", "edge", "10.6.0.0/25"), ("hubfgt", "vpn-fgt", "203.0.113.20/32"),
    ("siem", "collector", "10.6.8.4/32"), ("siem", "clickhouse", "10.6.8.5/32"), ("siem", "siem-net", "10.6.8.0/22"),
    ("vpnusers", "client", "10.250.0.0/24"), ("client", "client", "10.100.0.0/24"), ("client", "client", "198.51.100.30/32"),
    ("vip", "plb", "203.0.113.10/32"),
]
CLASSES = [(z, n, NET(c)) for z, n, c in _CLASS_DEFS]
AZURE_ZONES = ("app1", "app2", "siem", "mgmt", "fwb", "hubfgt")
SITE_FGT = {"dc": "dc-fgt", "br": "br-fgt"}
DEVNODE = {"LZ-DC-FGT": "dc-fgt", "LZ-BR-FGT": "br-fgt", "LZ-HUB-VPN": "vpn-fgt", "LZ-HUB-EDGE-A": "edge",
           "LZ-HUB-EDGE-B": "edge", "LZ-HUB-FWB": "fwb"}
NODE_NAME = {n["id"]: n["label"] for n in TOPOLOGY["nodes"]}
NODE_NAME.update({"siem-net": "SIEM subnet", "inet": "Internet"})
BLOCKED_HOSTS = {"facebook.com": "edge URL filter wf-demo", "example.org": "edge threat feed lz-block-urls"}
BLOCKED_IPS = {"1.0.0.1": "edge IP threat feed"}
FWB_BACKEND = {"app1": "10.4.1.4", "app2": "10.5.3.250"}
ATTACK = re.compile(r"(%27|')\s*(%20|\s|\+)*(or|and|union)|<script|%3cscript", re.I)

AGENT_DEFAULTS = {
    "dc-srv": {"label": "DC server", "zone": "dc", "node": "dc-srv", "addr": "172.16.11.10", "src": ["172.16.11.10/32"]},
    "br-srv": {"label": "Branch server", "zone": "br", "node": "br-srv", "addr": "172.16.21.10", "src": ["172.16.21.10/32"]},
    "app1": {"label": "App1 web VM", "zone": "app1", "node": "app1", "addr": "10.4.1.4", "src": ["10.4.1.4/32"]},
    "app2": {"label": "App2 (AKS pod)", "zone": "app2", "node": "app2", "addr": "10.5.3.251",
             "src": ["10.5.0.0/22", "192.168.0.0/16"]},
    "jump": {"label": "Jump VM", "zone": "mgmt", "node": "jump", "addr": "127.0.0.1", "src": ["10.6.1.68/32"]},
    "collector": {"label": "SIEM collector", "zone": "siem", "node": "collector", "addr": "10.6.8.4", "src": ["10.6.8.4/32"]},
    "clickhouse": {"label": "ClickHouse VM", "zone": "siem", "node": "clickhouse", "addr": "10.6.8.5",
                   "src": ["10.6.8.5/32"]},
    "client": {"label": "Internet client VM", "zone": "client", "node": "client", "addr": "198.51.100.30",
               "src": ["198.51.100.30/32", "10.250.0.0/24", "10.100.0.0/24"]},
}

G = "Hybrid: on-premises ⇄ Azure"
W = "Internet → published apps"
E = "East-west segmentation"
O = "Internet egress"
DEFAULT_PRESETS = [
    {"id": "s7-dc-app1", "group": G, "label": "S7 · DC server → App1 (ping)", "agent": "dc-srv", "type": "ping",
     "target": "10.4.1.4", "note": "SD-WAN prefers ISP1; take to-hub-isp1 down to watch the switch to ISP2"},
    {"id": "app1-dc", "group": G, "label": "App1 → DC server (ping)", "agent": "app1", "type": "ping", "target": "172.16.11.10"},
    {"id": "br-app1", "group": G, "label": "Branch → App1 (ping)", "agent": "br-srv", "type": "ping", "target": "10.4.1.4"},
    {"id": "app1-br", "group": G, "label": "App1 → Branch server (ping)", "agent": "app1", "type": "ping",
     "target": "172.16.21.10"},
    {"id": "s8-br-dc", "group": G, "label": "S8 · Branch → DC direct (ping)", "agent": "br-srv", "type": "ping",
     "target": "172.16.11.10", "note": "Direct DC–branch tunnel, no hop through Azure"},
    {"id": "dc-br-web", "group": G, "label": "DC → Branch web server (HTTP)", "agent": "dc-srv", "type": "http",
     "url": "http://172.16.21.10/"},
    {"id": "dc-app2", "group": G, "label": "DC → App2 on AKS (HTTP)", "agent": "dc-srv", "type": "http",
     "url": "http://10.5.3.250/"},
    {"id": "s1-web-app1", "group": W, "label": "S1 · Internet user → App1 (HTTP)", "agent": "client", "type": "http",
     "url": "http://203.0.113.10/"},
    {"id": "s3-web-app2", "group": W, "label": "S3 · Internet user → App2 (HTTP 8080)", "agent": "client", "type": "http",
     "url": "http://203.0.113.10:8080/"},
    {"id": "s2-sqli", "group": W, "label": "S2 · SQL-injection attack on App1", "agent": "client", "type": "http",
     "url": "http://203.0.113.10/?id=1%27%20OR%20%271%27=%271", "interval": 10, "duration": 40,
     "note": "Sends 4 attacks. FortiWeb's Vulnerability-Scanning rule blocks a client IP for 10 minutes after 10 attacks "
             "within 60 s - then even S1 fails from the client VM"},
    {"id": "s9-vpn-app1", "group": W, "label": "S9 · FortiClient user → App1 (ping)", "agent": "client", "type": "ping",
     "target": "10.4.1.4", "note": "Connect FortiClient VPN (LZ-Demo) on the client VM first"},
    {"id": "s9-vpn-app2", "group": W, "label": "S9 · FortiClient user → App2 (denied)", "agent": "client", "type": "http",
     "url": "http://10.5.3.250/", "interval": 2},
    {"id": "s4-app2-app1", "group": E, "label": "S4 · App2 → App1 (HTTP, allowed)", "agent": "app2", "type": "http",
     "url": "http://10.4.1.4/"},
    {"id": "s4-app1-app2", "group": E, "label": "S4 · App1 → App2 (HTTP, denied)", "agent": "app1", "type": "http",
     "url": "http://10.5.3.250/", "interval": 2},
    {"id": "siem-app1", "group": E, "label": "SIEM → App1 (ping, denied)", "agent": "collector", "type": "ping",
     "target": "10.4.1.4"},
    {"id": "jump-app1", "group": E, "label": "Hub mgmt → App1 (HTTP, VNet peering)", "agent": "jump", "type": "http",
     "url": "http://10.4.1.4/"},
    {"id": "s5-ms", "group": O, "label": "S5 · App1 → www.microsoft.com", "agent": "app1", "type": "http",
     "url": "https://www.microsoft.com/", "interval": 2},
    {"id": "s5-fb", "group": O, "label": "S5 · App1 → facebook.com (URL filter)", "agent": "app1", "type": "http",
     "url": "https://www.facebook.com/", "interval": 2},
    {"id": "s5-feed", "group": O, "label": "S5 · App1 → example.org (threat feed)", "agent": "app1", "type": "http",
     "url": "http://example.org/", "interval": 2},
    {"id": "s5-ipfeed", "group": O, "label": "S5 · App1 → 1.0.0.1 (IP threat feed)", "agent": "app1", "type": "ping",
     "target": "1.0.0.1", "interval": 2},
    {"id": "aks-ms", "group": O, "label": "AKS → www.microsoft.com", "agent": "app2", "type": "http",
     "url": "https://www.microsoft.com/", "interval": 2},
    {"id": "dc-inet", "group": O, "label": "DC → internet (local breakout)", "agent": "dc-srv", "type": "http",
     "url": "https://www.microsoft.com/", "interval": 2},
]
COLORS = ["#00c2ff", "#ff4fa3", "#ffc233", "#7cf29a", "#b98cff", "#ff8a3d", "#4dd6c8", "#f2f26b", "#ff6b6b", "#8ab4ff"]

# Public IPs of the first demo build. A rebuilt demo gets new ones: the installer writes them to
# controller.json ("public_ips") and set_public_ips() swaps them into the drawing, address plan, agents and presets.
DEFAULT_IPS = {"edge": "203.0.113.10", "vpn": "203.0.113.20", "client": "198.51.100.30",
               "dc_isp1": "192.0.2.41", "dc_isp2": "192.0.2.42", "branch": "192.0.2.51"}


def set_public_ips(ips):
    global TOPOLOGY, CLASSES, AGENT_DEFAULTS, DEFAULT_PRESETS
    swap = {}
    for k, v in (ips or {}).items():
        if k in DEFAULT_IPS and v and v != DEFAULT_IPS[k]:
            ipaddress.IPv4Address(v)
            swap[DEFAULT_IPS[k]] = v
    if not swap:
        return
    rx = re.compile(r"(?<![\d.])(%s)(?![\d])" % "|".join(re.escape(o) for o in swap))

    def sub(obj):
        return json.loads(rx.sub(lambda m: swap[m.group(1)], json.dumps(obj)))
    TOPOLOGY = sub(TOPOLOGY)
    AGENT_DEFAULTS = sub(AGENT_DEFAULTS)
    DEFAULT_PRESETS = sub(DEFAULT_PRESETS)
    CLASSES = [(z, n, NET(c)) for z, n, c in sub(_CLASS_DEFS)]


def in_nets(ip, nets):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    return any(a in n for n in nets)


def _norm_url(u):
    """Path + query, decoded, so FortiGate/FortiWeb log URLs compare with the probe URL."""
    if u.startswith(("http://", "https://")):
        s = urllib.parse.urlsplit(u)
        u = (s.path or "/") + ("?" + s.query if s.query else "")
    return urllib.parse.unquote(u or "/").strip()


def classify(ip):
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return "internet", "inet"
    for zone, node, net in CLASSES:
        if a in net:
            return zone, node
    return "internet", "inet"


def links_for(nodes, var):
    out = []
    for a, b in zip(nodes, nodes[1:]):
        cands = _PAIRS.get(frozenset((a, b)), [])
        if not cands:
            out.append("adhoc:%s:%s" % (a, b))
        elif len(cands) > 1 and {a, b} == {"dc-fgt", "vpn-fgt"}:
            out.append("tun-dc-" + var.get("dc_uplink", "isp1"))
        else:
            out.append(cands[0])
    return out


def _svc(proto, port):
    return "ICMP" if proto == "icmp" else "TCP %d" % port


def _app1_nsg(src_ip, proto, port):
    if proto == "icmp":
        return in_nets(src_ip, [NET("10.0.0.0/8"), NET("172.16.0.0/12")])
    rules = {80: ["10.6.1.32/27", "10.6.1.64/27", "10.5.0.0/16", "172.16.0.0/12", "10.250.0.0/24"],
             22: ["10.6.2.0/26", "10.6.1.64/27"], 7799: ["10.6.1.68/32"]}
    return in_nets(src_ip, [NET(c) for c in rules.get(port, [])])


def _siem_nsg(src_ip, proto, port):
    if proto == "icmp":
        return False
    rules = {8123: ["10.6.8.0/24", "10.6.1.64/27"], 9000: ["10.6.8.0/24", "10.6.1.64/27"],
             3000: ["10.6.8.0/24", "10.6.1.64/27"], 22: ["10.6.2.0/26"], 80: ["10.6.0.64/26"], 7799: ["10.6.1.68/32"]}
    return in_nets(src_ip, [NET(c) for c in rules.get(port, [])])


def plan_route(f, var):
    """Expected path of flow f through the landing zone and the expected firewall verdict."""
    a = f.agent
    sz, src = a["zone"], a["node"]
    dst = f.dst_ip
    if not dst:
        return {"nodes": [src], "links": [], "verdict": {"allow": None, "at": None, "why": "resolving target"}}
    dz, dn = classify(dst)
    proto = "icmp" if f.type == "ping" else "tcp"
    port = f.port or 0
    host = (f.host or "").lower()
    v = {"allow": True, "at": None, "why": ""}

    def deny(node, why):
        if v["allow"] is not False:
            v.update(allow=False, at=node, why=why)

    def unknown(why):
        if v["allow"] is True:
            v.update(allow=None, why=why)

    def egress(at):
        name = host or dst
        for h, why in BLOCKED_HOSTS.items():
            if name == h or name.endswith("." + h):
                return deny(at, "%s blocks %s" % (why, name))
        if dst in BLOCKED_IPS:
            deny(at, "%s blocks %s" % (BLOCKED_IPS[dst], dst))

    def tail():
        return ["siem-net"] + ([dn] if dn != "siem-net" else []) if dz == "siem" else [dn]

    web_app = "app2" if port == 8080 else "app1"
    if sz in ("dc", "br"):
        fgt = SITE_FGT[sz]
        if dz == sz:
            nodes = [src] if dn == src else [src, fgt] if dn == fgt else [src, fgt, dn]
        elif dz in ("dc", "br"):
            other = SITE_FGT[dz]
            nodes = [src, fgt, other] + ([dn] if dn != other else [])
            if dn == other:
                unknown("FortiGate address")
        elif dz in AZURE_ZONES:
            nodes = [src, fgt, "vpn-fgt"] + ([] if dn == "vpn-fgt" else tail())
            if dn in ("edge", "fwb", "vpn-fgt"):
                unknown("appliance address")
        elif dz == "vip":
            nodes = [src, fgt, "inet", "plb", "edge", "fwb", web_app]
            deny("plb", "the edge NSG only lets the client VM's public IP reach the published apps")
        elif dz in ("client", "vpnusers"):
            nodes = [src, fgt, "inet", "client"]
        else:
            nodes = [src, fgt, "inet"]
    elif sz in ("app1", "app2", "siem"):
        head = [src, "siem-net"] if sz == "siem" else [src]
        if dz == sz:
            nodes = head + ([dn] if dn not in head else []) if sz == "siem" else [src]
        elif dz in ("dc", "br"):
            other = SITE_FGT[dz]
            nodes = head + ["vpn-fgt", other] + ([dn] if dn != other else [])
        elif dz in ("app1", "app2", "siem"):
            nodes = head + ["edge"] + tail()
            if not (sz == "app2" and dz == "app1" and (proto == "icmp" or port == 80)):
                deny("edge", "edge policy 3 only allows App2 → App1 (HTTP, ping)")
        elif dz in ("mgmt", "fwb", "hubfgt"):
            nodes = head + [dn]
            if dz == "hubfgt":
                unknown("appliance address")
        elif dz == "vip":
            nodes = head + ["edge", "fwb", web_app]
            unknown("hairpin to the public VIP")
        elif dz in ("client", "vpnusers"):
            nodes = head + ["edge", "plb", "inet", "client"]
            if dz == "vpnusers":
                deny("edge", "edge policy 3 has no rule towards VPN users")
        else:
            nodes = head + ["edge", "plb", "inet"]
            egress("edge")
    elif sz == "mgmt":
        if dz in ("app1", "app2", "siem"):
            nodes = ["jump"] + tail()
        elif dz in ("dc", "br"):
            other = SITE_FGT[dz]
            nodes = ["jump", "vpn-fgt", other] + ([dn] if dn != other else [])
        elif dz in ("fwb", "hubfgt"):
            nodes = ["jump", dn]
        elif dz == "vip":
            nodes = ["jump", "edge", "fwb", web_app]
            unknown("hairpin to the public VIP")
        elif dz in ("client", "vpnusers"):
            nodes = ["jump", "edge", "plb", "inet", "client"]
        elif dz == "mgmt":
            nodes = ["jump"]
        else:
            nodes = ["jump", "edge", "plb", "inet"]
            egress("edge")
    else:  # internet client VM
        if dz == "vip":
            if proto == "tcp" and port in (80, 8080):
                nodes = ["client", "inet", "plb", "edge", "fwb", web_app]
                if f.attack:
                    deny("fwb", "FortiWeb signature detection: SQL injection")
            else:
                nodes = ["client", "inet", "plb"]
                deny("plb", "only TCP 80 and 8080 are published")
        elif dz in AZURE_ZONES or dz == "vpnusers":
            if f.vpn is False:
                nodes = ["client"]
                deny("client", "FortiClient VPN is not connected on the client VM")
            else:
                nodes = ["client", "inet", "plb", "edge"] + tail()
                if not (dz == "app1" and (proto == "icmp" or port == 80)):
                    deny("edge", "edge policy 3 only allows VPN users → App1 (HTTP, ping)")
        elif dz in ("dc", "br"):
            nodes = ["client", "inet", SITE_FGT[dz]]
            deny(SITE_FGT[dz], "the site's WAN NSG only allows IPsec from the hub")
        elif dz == "client":
            nodes = ["client"]
        else:
            nodes = ["client", "inet"]

    # NSGs at well-known destinations (the agent's address as seen there)
    seen_src = "10.250.0.10" if sz == "client" and dz in AZURE_ZONES else a["src_nets"][0].network_address.exploded
    if dz == "app1" and dn == "app1" and v["allow"] is not False and not _app1_nsg(seen_src, proto, port):
        deny("app1", "NSG nsg-app1-web blocks %s from %s" % (_svc(proto, port), seen_src))
    if dz == "siem" and dn != src and v["allow"] is not False and not _siem_nsg(seen_src, proto, port):
        deny(dn if sz == "siem" else "siem-net", "NSG nsg-siem blocks %s from %s" % (_svc(proto, port), seen_src))
    if dz == "client" and sz != "client" and v["allow"] is not False:
        deny("client", "the client VM's NSG blocks inbound traffic")
    dest = host if host and dz == "internet" else dst
    return {"nodes": nodes, "links": links_for(nodes, var), "verdict": v, "dest_label": dest}


# ----------------------------------------------------------------------------- agent client
class AgentLink:
    """Signed HTTP/1.1 client with one persistent connection (one per thread that uses it)."""

    def __init__(self, agent, key):
        self.agent = agent
        self.key = key
        self.conn = None

    def close(self):
        if self.conn is not None:
            try:
                self.conn.close()
            except OSError:
                pass
            self.conn = None

    def call(self, method, path, obj=None, timeout=6.0):
        body = json.dumps(obj).encode() if obj is not None else b""
        for attempt in (1, 2):
            ts = int(time.time())
            nonce = uuid.uuid4().hex[:16]
            msg = "%d.%s.%s.%s.%s" % (ts, nonce, method, path, hashlib.sha256(body).hexdigest())
            sig = hmac.new(self.key, msg.encode(), hashlib.sha256).hexdigest()
            headers = {"X-TV-Auth": "%d.%s.%s" % (ts, nonce, sig), "Content-Type": "application/json"}
            try:
                if self.conn is None:
                    self.conn = http.client.HTTPConnection(self.agent["addr"], self.agent["port"], timeout=timeout)
                self.conn.timeout = timeout
                if self.conn.sock is not None:
                    self.conn.sock.settimeout(timeout)
                self.conn.request(method, path, body=body or None, headers=headers)
                resp = self.conn.getresponse()
                data = resp.read()
                if resp.status >= 400:
                    try:
                        err = json.loads(data).get("error")
                    except ValueError:
                        err = data[:120].decode("utf-8", "replace")
                    raise AgentError(resp.status, err)
                return json.loads(data or b"{}")
            except AgentError:
                raise
            except (OSError, http.client.HTTPException, ValueError) as e:
                self.close()
                if attempt == 2 or isinstance(e, (TimeoutError,)) or "timed out" in str(e):
                    raise
        return {}


class AgentError(Exception):
    def __init__(self, status, msg):
        super().__init__("%s (HTTP %d)" % (msg, status))
        self.status = status


# ----------------------------------------------------------------------------- event hub (SSE)
class Hub:
    def __init__(self):
        self.clients = set()
        self.lock = threading.Lock()

    def add(self):
        q = queue.Queue(maxsize=5000)
        with self.lock:
            self.clients.add(q)
        return q

    def remove(self, q):
        with self.lock:
            self.clients.discard(q)

    def publish(self, ev):
        data = json.dumps(ev, separators=(",", ":"), default=str)
        with self.lock:
            for q in list(self.clients):
                try:
                    q.put_nowait(data)
                except queue.Full:
                    self.clients.discard(q)


# ----------------------------------------------------------------------------- flows
class Flow:
    def __init__(self, ctl, agent, spec):
        self.ctl = ctl
        self.agent = agent
        self.id = uuid.uuid4().hex[:10]
        self.type = spec["type"]
        self.url = spec.get("url") or ""
        self.target = spec.get("target") or ""
        if self.type == "http":
            u = urllib.parse.urlsplit(self.url)
            self.host = u.hostname or ""
            self.port = u.port or (443 if u.scheme == "https" else 80)
            self.path_q = (u.path or "/") + ("?" + u.query if u.query else "")
        else:
            self.host = self.target
            self.port = int(spec.get("port") or 0)
            self.path_q = ""
        self.label = spec.get("label") or self._auto_label()
        self.note = spec.get("note") or ""
        self.preset = spec.get("preset")
        self.interval = float(spec.get("interval") or 1.0)
        self.duration = float(spec.get("duration") or 300)
        self.attack = bool(ATTACK.search(urllib.parse.unquote(self.url))) if self.url else False
        self.color = spec.get("color") or COLORS[ctl.color_ix % len(COLORS)]
        ctl.color_ix += 1
        self.started = time.time()
        self.ended = None
        self.state = "starting"
        self.stop_requested = False
        self.dst_ip = None
        self.dsts = set()
        self.after = 0
        self.ctrl_ok = True
        self.ctrl_err = ""
        self.vpn = None
        self.route = None
        self.evidence = {}
        self.deny = None
        self.ev_uplink = None
        self.rtts = collections.deque(maxlen=90)
        self.st = {"sent": 0, "ok": 0, "fail": 0, "last_rtt": None, "avg_rtt": None, "min_rtt": None, "max_rtt": None,
                   "ttl": None, "hops": None, "code": None, "err": None, "detail": "", "src": None, "streak": 0,
                   "worst_streak": 0, "outages": 0, "last_outage": None}
        self._rtt_sum = 0.0
        self._rtt_n = 0
        self.lock = threading.Lock()

    def _auto_label(self):
        what = self.url or ("%s %s%s" % (self.type, self.target, ":%d" % self.port if self.port else ""))
        return "%s → %s" % (self.agent["label"], what)

    def variant(self):
        v = {"dc_uplink": self.ctl.globals.get("dc_uplink") or "isp1"}
        if self.ev_uplink and time.time() - self.ev_uplink[1] < 90:
            v["dc_uplink"] = self.ev_uplink[0]
        return v

    def replan(self):
        new = plan_route(self, self.variant())
        changed = new != self.route
        self.route = new
        return changed

    def public(self):
        with self.lock:
            return {"id": self.id, "label": self.label, "note": self.note, "preset": self.preset, "agent": self.agent["id"],
                    "agent_label": self.agent["label"], "type": self.type, "url": self.url, "target": self.target,
                    "port": self.port, "dst": self.dst_ip, "interval": self.interval, "duration": self.duration,
                    "started": self.started, "ended": self.ended, "state": self.state, "color": self.color,
                    "ctrl_ok": self.ctrl_ok, "ctrl_err": self.ctrl_err, "vpn": self.vpn, "route": self.route,
                    "stats": dict(self.st), "rtts": list(self.rtts), "evidence": dict(self.evidence),
                    "deny": self.deny and {"node": self.deny[0], "why": self.deny[1], "t": self.deny[2]}}

    def add_result(self, r):
        with self.lock:
            st = self.st
            st["sent"] += 1
            if r.get("dst"):
                self.dsts.add(r["dst"])
            src = r.get("src")
            if src:
                st["src"] = src
            if self.agent["id"] == "client" and self.route and classify(self.dst_ip or "")[0] in AZURE_ZONES:
                vpn = bool(src and in_nets(src, [NET("10.250.0.0/24")]))
                if vpn != self.vpn:
                    self.vpn = vpn
            if r.get("ok"):
                st["ok"] += 1
                rtt = r.get("rtt")
                if rtt is not None:
                    self.rtts.append(rtt)
                    st["last_rtt"] = rtt
                    self._rtt_sum += rtt
                    self._rtt_n += 1
                    st["avg_rtt"] = round(self._rtt_sum / self._rtt_n, 2)
                    st["min_rtt"] = rtt if st["min_rtt"] is None else min(st["min_rtt"], rtt)
                    st["max_rtt"] = rtt if st["max_rtt"] is None else max(st["max_rtt"], rtt)
                ttl = r.get("ttl")
                if ttl:
                    st["ttl"] = ttl
                    init = 64 if ttl <= 64 else 128 if ttl <= 128 else 255
                    st["hops"] = init - ttl
                if st["streak"] >= 2:
                    st["outages"] += 1
                    st["last_outage"] = {"probes": st["streak"], "seconds": round(st["streak"] * self.interval, 1),
                                         "ended": r.get("t")}
                st["streak"] = 0
                st["err"] = None
            else:
                st["fail"] += 1
                self.rtts.append(None)
                st["streak"] += 1
                st["worst_streak"] = max(st["worst_streak"], st["streak"])
                st["err"] = r.get("err") or ("HTTP %s" % r.get("code") if r.get("code") else "failed")
            if "code" in r:
                st["code"] = r.get("code")
            st["detail"] = r.get("detail") or ""

    def stop_point(self, r):
        """Where the probe ended on the diagram: (node or None, reason, source)."""
        nodes = self.route["nodes"] if self.route else []
        dest = nodes[-1] if nodes else None
        code = r.get("code")
        if r.get("ok"):
            return dest, "", "ok"
        now = time.time()
        if self.deny and now - self.deny[2] < 30 and self.deny[0] in nodes:
            return self.deny[0], self.deny[1], "observed"
        v = (self.route or {}).get("verdict") or {}
        if v.get("allow") is False and v.get("at") in nodes:
            return v["at"], v.get("why", ""), "expected"
        if code:
            det = (r.get("detail") or "").lower()
            if "fwb" in nodes and code in (403, 500) and (self.attack or "fortiweb" in det or "attack" in det):
                return "fwb", "FortiWeb blocked the request (HTTP %d)" % code, "observed"
            if "edge" in nodes and code == 403 and classify(self.dst_ip or "")[0] == "internet":
                return "edge", "edge FortiGate block page (HTTP 403)", "observed"
            return dest, "HTTP %d %s" % (code, r.get("detail") or ""), "observed"
        err = r.get("err") or "error"
        if err == "refused":
            return dest, "port closed (connection refused)", "observed"
        if err == "reset" and "fwb" in nodes:
            return "fwb", "reset by FortiWeb - client IP in a period block (10 attacks in 60 s → 10 min)", "expected"
        if err in ("reset", "tls-error") and "edge" in nodes:
            return "edge", "connection reset - blocked by the edge FortiGate?", "expected"
        return None, "no reply (%s)" % err, "unknown"


# ----------------------------------------------------------------------------- controller
class Controller:
    def __init__(self, conf):
        self.conf = conf
        self.key = bytes.fromhex(conf["key"])
        self.hub = Hub()
        self.flows = collections.OrderedDict()
        self.lock = threading.Lock()
        self.color_ix = 0
        self.globals = {"edge_active": None, "dc_uplink": None, "evidence": "off", "ingest_lag": None}
        self.agents = collections.OrderedDict()
        for aid, d in AGENT_DEFAULTS.items():
            self.agents[aid] = dict(d, id=aid, port=7799)
        for over in conf.get("agents", []):
            base = self.agents.setdefault(over["id"], {"id": over["id"], "label": over["id"], "zone": "internet",
                                                        "node": "inet", "src": []})
            base.update(over)
        for a in self.agents.values():
            a["src_nets"] = [NET(c) for c in a.get("src") or ["255.255.255.255/32"]]
            a["status"] = {"up": False, "err": "not checked yet", "checked": None}
        self.presets = conf.get("presets") or DEFAULT_PRESETS
        ch = conf.get("clickhouse") or {}
        self.ch = ch if ch.get("url") else None
        self._seen = collections.OrderedDict()
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    # -- public state
    def agent_public(self, a):
        return {k: a.get(k) for k in ("id", "label", "zone", "node", "addr", "status")}

    def snapshot(self):
        with self.lock:
            flows = [f.public() for f in self.flows.values()]
        return {"type": "snapshot", "version": VERSION, "topology": TOPOLOGY, "presets": self.presets,
                "agents": [self.agent_public(a) for a in self.agents.values()], "flows": flows,
                "globals": self.globals, "node_names": NODE_NAME}

    # -- agent health
    def health_loop(self, a):
        link = AgentLink(a, self.key)
        last = None
        while True:
            t0 = time.time()
            try:
                h = link.call("GET", "/v1/health", timeout=4)
                st = {"up": True, "rtt": round((time.time() - t0) * 1000, 1), "version": h.get("version"),
                      "os": h.get("os"), "icmp": h.get("icmp"), "jobs": h.get("jobs"), "addrs": h.get("addrs"),
                      "name": h.get("name"), "err": None}
            except Exception as e:
                link.close()
                st = {"up": False, "err": str(e)[:160]}
            st["checked"] = time.time()
            a["status"] = st
            key = (st["up"], st.get("err"), st.get("jobs"))
            if key != last:
                self.hub.publish({"type": "agent", "agent": self.agent_public(a)})
                last = key
            time.sleep(5 if st["up"] else 8)

    # -- flows
    def start_flow(self, spec):
        if spec.get("preset"):
            p = next((p for p in self.presets if p["id"] == spec["preset"]), None)
            if not p:
                raise ValueError("unknown preset %s" % spec["preset"])
            spec = dict(p, preset=p["id"], **{k: v for k, v in spec.items() if k in ("duration", "interval")})
        a = self.agents.get(spec.get("agent"))
        if not a:
            raise ValueError("unknown agent %r" % spec.get("agent"))
        if spec.get("type") not in ("ping", "tcp", "http"):
            raise ValueError("type must be ping, tcp or http")
        with self.lock:
            running = [f for f in self.flows.values() if f.state in ("starting", "running")]
            if len(running) >= int(self.conf.get("max_flows", 12)):
                raise ValueError("too many running flows (%d)" % len(running))
        spec = dict(spec)
        spec.setdefault("duration", self.conf.get("default_duration", 300))
        f = Flow(self, a, spec)
        job = {"id": f.id, "type": f.type, "interval": f.interval, "duration": f.duration}
        if f.type == "http":
            job["url"] = f.url
        else:
            job["target"] = f.target
            if f.type == "tcp":
                job["port"] = f.port
        link = AgentLink(a, self.key)
        try:
            info = link.call("POST", "/v1/jobs", job, timeout=10)
        finally:
            link.close()
        f.dst_ip = info.get("dst")
        if f.dst_ip:
            f.dsts.add(f.dst_ip)
        f.state = "running"
        f.replan()
        with self.lock:
            self.flows[f.id] = f
            while len(self.flows) > 40:
                old = next(iter(self.flows.values()))
                if old.state in ("starting", "running"):
                    break
                self.flows.pop(old.id)
        threading.Thread(target=self.poll_flow, args=(f,), daemon=True, name="poll-" + f.id).start()
        log("flow %s started: %s" % (f.id, f.label))
        self.hub.publish({"type": "flow", "flow": f.public()})
        return f

    def stop_flow(self, fid):
        f = self.flows.get(fid)
        if not f:
            raise KeyError(fid)
        f.stop_requested = True
        link = AgentLink(f.agent, self.key)
        try:
            link.call("DELETE", "/v1/jobs/" + f.id, timeout=8)
        except Exception as e:
            log("stop %s: %s" % (fid, e))
            if f.state in ("starting", "running"):
                f.state = "stopped"
                f.ended = time.time()
                self.hub.publish({"type": "flow", "flow": f.public()})
        finally:
            link.close()
        return f

    def remove_flow(self, fid):
        with self.lock:
            f = self.flows.get(fid)
            if f and f.state not in ("starting", "running"):
                self.flows.pop(fid)
                self.hub.publish({"type": "flow_removed", "id": fid})
                return True
        return False

    def poll_flow(self, f):
        link = AgentLink(f.agent, self.key)
        fails = 0
        while True:
            try:
                d = link.call("GET", "/v1/jobs/%s?after=%d&wait=1.5" % (f.id, f.after), timeout=8)
                fails = 0
                if not f.ctrl_ok:
                    f.ctrl_ok, f.ctrl_err = True, ""
                    self.hub.publish({"type": "flow", "flow": f.public()})
                if d.get("dst") and d["dst"] != f.dst_ip:
                    f.dst_ip = d["dst"]
                    f.dsts.add(f.dst_ip)
                for r in d.get("results", []):
                    f.after = max(f.after, r.get("seq", 0))
                    vpn_before = f.vpn
                    f.add_result(r)
                    if f.vpn != vpn_before and f.replan():
                        self.hub.publish({"type": "flow", "flow": f.public()})
                    node, why, src = f.stop_point(r)
                    self.hub.publish({"type": "probe", "flow": f.id, "r": r, "stop": node, "why": why, "src": src,
                                      "stats": dict(f.st)})
                if d.get("state") in ("done", "stopped") and not d.get("results"):
                    f.state = d["state"]
                    f.ended = time.time()
                    self.hub.publish({"type": "flow", "flow": f.public()})
                    log("flow %s %s (%d probes, %d ok)" % (f.id, f.state, f.st["sent"], f.st["ok"]))
                    break
            except AgentError as e:
                if e.status == 404:
                    f.state = "lost"
                    f.ended = time.time()
                    f.ctrl_err = "the agent no longer knows this job (agent restarted?)"
                    self.hub.publish({"type": "flow", "flow": f.public()})
                    break
                fails += 1
                time.sleep(1)
            except Exception as e:
                fails += 1
                if f.ctrl_ok or f.ctrl_err != str(e)[:160]:
                    f.ctrl_ok, f.ctrl_err = False, str(e)[:160]
                    self.hub.publish({"type": "flow", "flow": f.public()})
                if time.time() - f.started > f.duration + 180 or (f.stop_requested and fails > 5):
                    f.state = "lost" if not f.stop_requested else "stopped"
                    f.ended = time.time()
                    self.hub.publish({"type": "flow", "flow": f.public()})
                    break
                time.sleep(min(3.0, 0.5 * fails))
        link.close()

    # -- evidence from ClickHouse
    def ch_query(self, sql, timeout=6):
        url = self.ch["url"].rstrip("/") + "/?" + urllib.parse.urlencode(
            {"database": self.ch.get("database", "siem"), "default_format": "JSONEachRow"})
        req = urllib.request.Request(url, data=sql.encode(), method="POST",
                                     headers={"X-ClickHouse-User": self.ch["user"],
                                              "X-ClickHouse-Key": self.ch.get("password", "")})
        with self._opener.open(req, timeout=timeout) as r:
            text = r.read().decode("utf-8", "replace")
        return [json.loads(line) for line in text.splitlines() if line.strip()]

    def evidence_loop(self):
        last_global = 0.0
        while True:
            time.sleep(1.5)
            if not self.ch:
                continue
            try:
                if time.time() - last_global > 5:
                    self.update_globals()
                    last_global = time.time()
                self.match_evidence()
            except Exception as e:
                if self.globals.get("evidence") != "error":
                    log("evidence error: %s" % e)
                self.set_global(evidence="error", evidence_err=str(e)[:160])

    def set_global(self, **kw):
        changed = any(self.globals.get(k) != v for k, v in kw.items())
        self.globals.update(kw)
        if changed:
            self.hub.publish({"type": "globals", "globals": self.globals})

    def update_globals(self):
        rows = self.ch_query(
            "SELECT devname, toUnixTimestamp64Milli(max(ts)) AS t FROM fortinet_logs WHERE ts > now64(3) - INTERVAL 180 SECOND "
            "AND logtype = 'traffic' AND policyid > 0 AND devname IN ('LZ-HUB-EDGE-A','LZ-HUB-EDGE-B') GROUP BY devname")
        edge = max(rows, key=lambda r: int(r["t"]))["devname"][-1] if rows else None
        rows = self.ch_query(
            "SELECT argMax(fields['dstintf'], ts) AS di, count() AS n FROM fortinet_logs WHERE ts > now64(3) - INTERVAL 90 SECOND "
            "AND devname = 'LZ-DC-FGT' AND action = 'start' AND fields['dstintf'] LIKE 'to-hub-isp%'")
        up = rows[0]["di"][-4:] if rows and int(rows[0].get("n") or 0) > 0 else self.globals.get("dc_uplink")
        rows = self.ch_query("SELECT dateDiff('second', max(ts), now64(3)) AS lag FROM fortinet_logs "
                             "WHERE ts > now64(3) - INTERVAL 10 MINUTE")
        lag = int(rows[0]["lag"]) if rows and rows[0].get("lag") is not None else None
        self.set_global(edge_active=edge or self.globals.get("edge_active"), dc_uplink=up, evidence="ok",
                        ingest_lag=lag, evidence_err=None)

    def match_evidence(self):
        now = time.time()
        with self.lock:
            active = [f for f in self.flows.values()
                      if f.state in ("starting", "running") or (f.ended and now - f.ended < 25)]
        if not active:
            return
        dsts = set()
        for f in active:
            dsts |= {d for d in f.dsts if d}
        if not dsts:
            return
        inlist = ",".join("'%s'" % d for d in sorted(dsts) if re.fullmatch(r"[0-9.]+", d))
        if not inlist:
            return
        rows = self.ch_query(
            "SELECT devname, action, policyid, srcip, dstip, dstport, logtype, subtype, attack, msg, "
            "fields['srcintf'] AS si, fields['dstintf'] AS di, fields['eventtime'] AS et, fields['sessionid'] AS sid, "
            "fields['hostname'] AS hn, fields['service'] AS svc, "
            "if(fields['http_url'] != '', fields['http_url'], fields['url']) AS url, fields['duration'] AS dur, "
            "toUnixTimestamp64Milli(ts) AS ts_ms "
            "FROM fortinet_logs WHERE ts > now64(3) - INTERVAL 45 SECOND AND logtype IN ('traffic','utm','attack') "
            "AND (dstip IN (%s) OR devname = 'LZ-HUB-FWB') ORDER BY ts" % inlist)
        per_flow = collections.defaultdict(list)
        for row in rows:
            key = (row["devname"], row.get("sid"), row.get("action"), row.get("et"), row.get("logtype"), row.get("subtype"))
            if key in self._seen:
                continue
            self._seen[key] = now
            try:
                et = int(row.get("et") or 0) / 1e9
            except ValueError:
                et = 0
            row["t"] = et or int(row.get("ts_ms") or 0) / 1000.0
            try:
                row["sst"] = row["t"] - float(row.get("dur") or 0)  # when the logged session started
            except ValueError:
                row["sst"] = row["t"]
            for f in active:
                if row["t"] < f.started - 3:
                    continue
                if not in_nets(row["srcip"], f.agent["src_nets"]):
                    continue
                if row["devname"] == "LZ-HUB-FWB":
                    nodes = f.route["nodes"] if f.route else []
                    if "fwb" not in nodes:
                        continue
                    backend = FWB_BACKEND.get(nodes[-1])
                    if backend and row.get("dstip") and row["dstip"] != backend:
                        continue
                else:
                    if row["dstip"] not in f.dsts:
                        continue
                    if f.type != "ping" and int(row.get("dstport") or 0) not in (0, f.port):
                        continue
                if row.get("url") and f.type == "http" and _norm_url(row["url"]) != _norm_url(f.path_q):
                    continue
                per_flow[f.id].append(row)
        while len(self._seen) > 20000:
            self._seen.popitem(last=False)
        for fid, frows in per_flow.items():
            f = self.flows.get(fid)
            if not f:
                continue
            feed = []
            for row in frows:
                node = DEVNODE.get(row["devname"], row["devname"])
                act = row.get("action") or ""
                info = {"dev": row["devname"], "node": node, "action": act, "policy": row.get("policyid"),
                        "si": row.get("si") or "", "di": row.get("di") or "", "t": row["t"], "sst": row["sst"],
                        "type": row.get("logtype"), "sub": row.get("subtype"), "attack": row.get("attack") or "",
                        "host": row.get("hn") or "", "src": row.get("srcip"), "dst": row.get("dstip"),
                        "port": row.get("dstport"), "msg": (row.get("msg") or "")[:140]}
                al = act.lower()
                denied = al in ("deny", "blocked", "block", "dropped", "reset") or "deny" in al or "block" in al
                info["denied"] = denied
                with f.lock:
                    cur = f.evidence.get(node)
                    newest = cur is None or info["sst"] >= cur.get("sst", 0) - 0.001
                    if newest or denied:
                        f.evidence[node] = info
                    if denied:
                        f.deny = (node, self.reason(info), time.time())
                for intf in (info["di"], info["si"]):
                    m = re.match(r"to-(hub|dc)-(isp[12])$", intf)
                    if m and node in ("dc-fgt", "vpn-fgt") and (f.ev_uplink is None or info["sst"] >= f.ev_uplink[2]):
                        f.ev_uplink = (m.group(2), time.time(), info["sst"])
                feed.append(info)
            changed = f.replan()
            self.hub.publish({"type": "evidence", "flow": f.id, "rows": feed[-25:], "evidence": f.public()["evidence"],
                              "deny": f.public()["deny"]})
            if changed:
                self.hub.publish({"type": "flow", "flow": f.public()})

    @staticmethod
    def reason(i):
        dev = i["dev"].replace("LZ-", "")
        if i["type"] == "attack":
            return "%s: %s (%s)" % (dev, i["attack"] or i["sub"] or "attack", i["action"])
        if i["type"] == "utm":
            what = i["host"] or i["dst"]
            return "%s: %s %s %s" % (dev, i["sub"] or "utm", i["action"], what)
        pol = i.get("policy")
        if not pol:
            return "%s: no policy allows it (implicit deny)" % dev
        return "%s: policy %s %s" % (dev, pol, i["action"])


# ----------------------------------------------------------------------------- UI server
class UIHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "LZ-TrafficViz/" + VERSION
    sys_version = ""
    ctl = None

    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        body = json.dumps(obj, separators=(",", ":"), default=str).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 65536:
            raise ValueError("body too large")
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def _csrf_ok(self):
        return self.headers.get("X-TV-UI") == "1"

    def do_GET(self):
        path = urllib.parse.urlsplit(self.path).path
        if path in ("/", "/index.html"):
            try:
                with open(os.path.join(HERE, "ui", "index.html"), "rb") as fh:
                    body = fh.read()
            except OSError:
                return self._json(500, {"error": "ui/index.html missing"})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        elif path == "/api/state":
            self._json(200, self.ctl.snapshot())
        elif path == "/api/health":
            self._json(200, {"ok": True, "version": VERSION, "globals": self.ctl.globals,
                             "agents": {a["id"]: a["status"].get("up") for a in self.ctl.agents.values()}})
        elif path == "/api/events":
            self._sse()
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if not self._csrf_ok():
            return self._json(403, {"error": "missing X-TV-UI header"})
        path = urllib.parse.urlsplit(self.path).path
        try:
            body = self._body()
            if path == "/api/flows":
                f = self.ctl.start_flow(body)
                return self._json(201, f.public())
            if path == "/api/stop-all":
                ids = [f.id for f in list(self.ctl.flows.values()) if f.state in ("starting", "running")]
                for fid in ids:
                    threading.Thread(target=self.ctl.stop_flow, args=(fid,), daemon=True).start()
                return self._json(200, {"stopping": ids})
            if path == "/api/clear":
                ids = [f.id for f in list(self.ctl.flows.values()) if f.state not in ("starting", "running")]
                for fid in ids:
                    self.ctl.remove_flow(fid)
                return self._json(200, {"removed": ids})
            return self._json(404, {"error": "not found"})
        except AgentError as e:
            return self._json(502, {"error": "agent: %s" % e})
        except (ValueError, KeyError, TypeError) as e:
            return self._json(400, {"error": str(e)})
        except OSError as e:
            return self._json(502, {"error": "agent unreachable: %s" % e})

    def do_DELETE(self):
        if not self._csrf_ok():
            return self._json(403, {"error": "missing X-TV-UI header"})
        u = urllib.parse.urlsplit(self.path)
        parts = [p for p in u.path.split("/") if p]
        if len(parts) == 3 and parts[:2] == ["api", "flows"]:
            if "remove=1" in u.query:
                return self._json(200, {"removed": self.ctl.remove_flow(parts[2])})
            try:
                return self._json(200, self.ctl.stop_flow(parts[2]).public())
            except KeyError:
                return self._json(404, {"error": "no such flow"})
        return self._json(404, {"error": "not found"})

    def _sse(self):
        q = self.ctl.hub.add()
        self.close_connection = True
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(b"retry: 2000\n\n")
            self.wfile.write(("data: %s\n\n" % json.dumps(self.ctl.snapshot(), separators=(",", ":"),
                                                          default=str)).encode())
            self.wfile.flush()
            while True:
                try:
                    data = q.get(timeout=15)
                    chunk = "data: %s\n\n" % data
                except queue.Empty:
                    chunk = ": keep-alive\n\n"
                self.wfile.write(chunk.encode())
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            self.ctl.hub.remove(q)


class UIServer(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"


def main():
    global LOG_FILE
    ap = argparse.ArgumentParser(description="LZ traffic visualizer controller")
    ap.add_argument("--config", required=True)
    args = ap.parse_args()
    with open(args.config, encoding="utf-8-sig") as fh:
        conf = json.load(fh)
    LOG_FILE = conf.get("log_file") or None
    set_public_ips(conf.get("public_ips"))
    ctl = Controller(conf)
    for a in ctl.agents.values():
        threading.Thread(target=ctl.health_loop, args=(a,), daemon=True, name="health-" + a["id"]).start()
    threading.Thread(target=ctl.evidence_loop, daemon=True, name="evidence").start()
    UIHandler.ctl = ctl
    srv = UIServer((conf.get("listen", "127.0.0.1"), int(conf.get("port", 8090))), UIHandler)
    log("LZ traffic visualizer %s on http://%s:%s (%d agents, evidence %s)" % (
        VERSION, conf.get("listen", "127.0.0.1"), conf.get("port", 8090), len(ctl.agents), "on" if ctl.ch else "off"))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
