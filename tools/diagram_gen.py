"""Azure Landing Zone - demo environment architecture (draw.io, Azure icons).

Builds diagrams/architecture.drawio from the as-built values of the first build (Nov 2026). Icons come only from the draw.io azure2 library and were checked to render in draw.io 26.0.16.
Usage: python diagram_gen.py <out.drawio>
"""
import sys
from xml.sax.saxutils import escape

OUT = sys.argv[1]
W, H = 1920, 1080
NAVY, DKGREEN, ORANGE, GREY, TEXT = "#1E5796", "#5E9C2E", "#D9822B", "#7A7A7A", "#1F2937"
FONT = "fontFamily=Segoe UI;"

cells = []
_ids = set()


def cid(x):
    assert x not in _ids, x
    _ids.add(x)
    return x


def esc(s):
    return escape(s.replace("\n", "<br>"), {'"': "&quot;"})


def box(i, label, x, y, w, h, stroke=NAVY, fill="#FFFFFF", dashed=0, font=12, bold=1, color=NAVY, sw=1.5, va="top"):
    style = (f"rounded=1;arcSize=2;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};strokeWidth={sw};"
             f"dashed={dashed};verticalAlign={va};align=left;spacingLeft=10;spacingTop=3;spacingBottom=4;"
             f"fontStyle={bold};"
             f"fontSize={font};fontColor={color};{FONT}")
    cells.append(f'<mxCell id="{cid(i)}" value="{esc(label)}" style="{style}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def text(i, label, x, y, w, h, size=11, color=TEXT, bold=0, align="left"):
    style = (f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=top;fontSize={size};fontColor={color};"
             f"fontStyle={bold};{FONT}")
    cells.append(f'<mxCell id="{cid(i)}" value="{esc(label)}" style="{style}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')


def icon(i, path, label, x, y, size=52, font=11, pos="bottom"):
    if pos == "bottom":
        lp = "verticalLabelPosition=bottom;verticalAlign=top;"
    elif pos == "top":
        lp = "verticalLabelPosition=top;verticalAlign=bottom;"
    else:  # right
        lp = "labelPosition=right;verticalLabelPosition=middle;align=left;verticalAlign=middle;spacingLeft=4;"
    style = (f"shape=image;html=1;{lp}imageAspect=0;aspect=fixed;image=img/lib/azure2/{path}.svg;fontSize={font};"
             f"fontColor={TEXT};labelBackgroundColor=#FFFFFF;{FONT}")
    cells.append(f'<mxCell id="{cid(i)}" value="{esc(label)}" style="{style}" vertex="1" parent="1">'
                 f'<mxGeometry x="{x}" y="{y}" width="{size}" height="{size}" as="geometry"/></mxCell>')


def edge(i, s, t, label="", color=NAVY, dashed=0, width=2, arrow="block", start="none", pts=None, ex=None, en=None,
         straight=False, dotted=False, lpos=None):
    dash = "dashed=1;dashPattern=1 3;" if dotted else f"dashed={dashed};"
    es = "edgeStyle=none;" if straight else "edgeStyle=orthogonalEdgeStyle;"
    st = (f"{es}rounded=1;html=1;strokeColor={color};strokeWidth={width};{dash}endArrow={arrow};endFill=1;"
          f"startArrow={start};startFill=1;fontSize=10;fontColor={color};labelBackgroundColor=#FFFFFF;fontStyle=1;"
          f"{FONT}")
    if ex:
        st += f"exitX={ex[0]};exitY={ex[1]};exitDx=0;exitDy=0;"
    if en:
        st += f"entryX={en[0]};entryY={en[1]};entryDx=0;entryDy=0;"
    geo = '<mxGeometry relative="1" as="geometry">'
    if lpos is not None:
        geo = f'<mxGeometry x="{lpos}" relative="1" as="geometry">'
    if pts:
        geo += '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in pts) + "</Array>"
    geo += "</mxGeometry>"
    cells.append(f'<mxCell id="{cid(i)}" value="{esc(label)}" style="{st}" edge="1" parent="1" source="{s}" '
                 f'target="{t}">{geo}</mxCell>')


# ------------------------------------------------------------------ title
text("title", "Fortified Azure Landing Zone – demo environment (as built and tested, Nov 2026)", 20, 12, 1150, 32, 20, NAVY, 1)
text("subtitle", "Free-licence Fortinet demo · hub-and-spoke · 12 scenarios", 1180, 20, 720, 24, 12, GREY, 0,
     "right")

# ------------------------------------------------------------------ regions
box("rg-sea", "Azure Southeast Asia – simulated on-premises sites and users (reached over the internet)", 20, 60, 470, 1005,
    stroke=DKGREEN, fill="#FBFDF8", dashed=1, color=DKGREEN, sw=2)
box("rg-idc", "Azure Indonesia Central – Azure landing zone", 790, 60, 1110, 1005, stroke=NAVY, fill="#FCFDFF",
    dashed=1, sw=2)

# ------------------------------------------------------------------ simulated sites (left)
box("dc", "Data centre · vnet-lz-sim-dc 172.16.10.0/23", 40, 100, 430, 245, stroke=DKGREEN, fill="#F3F9EC",
    color=DKGREEN, font=11)
icon("dcsrv", "compute/Virtual_Machine", "DC server\n172.16.11.10", 95, 175)
icon("dcfgt", "networking/Firewalls", "LZ-DC-FGT (FortiGate VM)\nISP 1 &lt;DC_ISP1_PIP&gt;\nISP 2 &lt;DC_ISP2_PIP&gt;", 360,
     175, pos="top")
box("br", "Branch · vnet-lz-sim-branch 172.16.20.0/23", 40, 375, 430, 215, stroke=DKGREEN, fill="#F3F9EC",
    color=DKGREEN, font=11)
icon("brsrv", "compute/Virtual_Machine", "Branch server\n172.16.21.10", 95, 425)
icon("brfgt", "networking/Firewalls", "LZ-BR-FGT (FortiGate VM)\n&lt;BRANCH_PIP&gt;", 360, 425)
box("cl", "Internet user and remote worker · vnet-lz-client", 40, 620, 430, 215, stroke=DKGREEN, fill="#F3F9EC",
    color=DKGREEN, font=11)
icon("users", "identity/Users", "Plays an internet user\nand a remote employee", 95, 670)
icon("client", "compute/Virtual_Machine", "Client VM (Windows 11)\n&lt;CLIENT_PIP&gt;\nbrowser + FortiClient VPN", 360,
     670)

# legend
box("legend", "Legend", 40, 860, 430, 190, stroke="#C9CED6", fill="#FFFFFF", color=TEXT, font=11)
lg = [("l1", NAVY, 0, False, "Internet and web publishing (VIP → FortiWeb)"),
      ("l2", DKGREEN, 0, False, "Spoke traffic via internal LB 10.6.0.68"),
      ("l3", ORANGE, 1, False, "IPsec SD-WAN and FortiClient (AES-256 in production)"),
      ("l4", GREY, 0, True, "Logs to the ClickHouse SIEM"),
      ("l5", GREY, 1, False, "HA heartbeat · VNet peering")]
for k, (lid, col, dsh, dot, lab) in enumerate(lg):
    y = 897 + k * 30
    text(lid + "a", "", 60, y, 1, 1)
    text(lid + "b", "", 120, y, 1, 1)
    edge(lid, lid + "a", lid + "b", "", color=col, dashed=dsh, dotted=dot, width=2.5, arrow="none", straight=True)
    text(lid + "t", lab, 132, y - 9, 330, 20, 11, TEXT)

# ------------------------------------------------------------------ internet
icon("inet", "general/Globe", "Internet", 600, 330, size=64, font=12)

# ------------------------------------------------------------------ hub
box("hub", "Hub · vnet-lz-hub 10.6.0.0/22", 810, 100, 1070, 440, font=12)
icon("plb", "networking/Load_Balancers", "Public load balancer\n&lt;EDGE_PIP&gt;\nweb 80/8080 · IPsec 500/4500", 850, 185)
icon("vpnfgt", "networking/Firewalls", "LZ-HUB-VPN (FortiGate VM)\n10.6.0.132 · &lt;VPN_PIP&gt;", 850, 395)
icon("edgea", "networking/Firewalls", "LZ-HUB-EDGE-A · zone 1 · active\nport2 10.6.0.69", 1080, 185, pos="top")
icon("edgeb", "networking/Firewalls", "LZ-HUB-EDGE-B · zone 2 · passive\nport2 10.6.0.70", 1080, 395)
icon("ilb", "networking/Load_Balancers", "Internal load balancer\n10.6.0.68 = next hop\nfor 0.0.0.0/0", 1290, 300,
     pos="right")
icon("fwb", "networking/Web_Application_Firewall_Policies_WAF", "FortiWeb WAF (VM)\n10.6.1.36", 1500, 185, pos="top")
icon("jump", "compute/Virtual_Machine", "Jump VM 10.6.1.68\nTraffic Visualizer", 1720, 185)
icon("udr", "networking/Route_Tables", "Route tables (UDR)\n0.0.0.0/0 → 10.6.0.68\n172.16.0.0/12 → 10.6.0.132",
     1650, 395)
icon("bastion", "networking/Bastions", "Azure Bastion", 1810, 395)

# ------------------------------------------------------------------ spokes
box("app1", "App1 spoke · vnet-lz-app1 10.4.0.0/16", 810, 585, 340, 310, font=12, va="bottom")
icon("web", "compute/Virtual_Machine", "Web VM (nginx)\n10.4.1.4", 860, 650)
icon("sql", "databases/SQL_Database", "Azure SQL · S6\nprivate endpoint 10.4.2.5", 1045, 650)
icon("kv", "security/Key_Vaults", "Key Vault · S6\nprivate endpoint 10.4.2.4", 1045, 780)
icon("pe1", "networking/Private_Endpoint", "Private endpoints\nsnet-pe 10.4.2.0/24", 862, 785, size=44)

box("app2", "App2 spoke · vnet-lz-app2 10.5.0.0/16", 1170, 585, 360, 310, font=12, va="bottom")
icon("aks", "containers/Kubernetes_Services", "AKS (private cluster)\nApp2 · 10.5.3.250", 1205, 650)
icon("apim", "integration/API_Management_Services", "API Management · S6\ninternal · 10.5.4.4", 1415, 650)
icon("appsvc", "compute/App_Services", "App Service · S6\nprivate endpoint 10.5.5.4", 1310, 780)

box("siem", "SIEM spoke · vnet-lz-siem 10.6.8.0/22", 1550, 585, 330, 310, font=12, va="bottom")
icon("coll", "compute/Virtual_Machine", "Collector 10.6.8.4\nVector · Grafana · feeds", 1770, 650)
icon("ch", "compute/Virtual_Machine", "ClickHouse 10.6.8.5\nSIEM database", 1614, 650)
icon("evh", "analytics/Event_Hubs", "Event Hubs\nprivate endpoint 10.6.9.4", 1680, 780)

# ------------------------------------------------------------------ governance strip
box("gov", "Governance, security and operations · S12", 810, 920, 1070, 132, font=12)
icon("policy", "management_governance/Policy", "Azure Policy\n14 assignments", 880, 955, size=44)
icon("defender", "security/Security_Center", "Microsoft Defender\nfor Cloud", 1080, 955, size=44)
icon("law", "analytics/Log_Analytics_Workspaces", "Log Analytics", 1280, 955, size=44)
icon("dns", "networking/DNS_Zones", "Private DNS zones\n(privatelink.*)", 1480, 955, size=44)
icon("nsg", "networking/Network_Security_Groups", "NSGs on every\nsubnet", 1680, 955, size=44)

# ------------------------------------------------------------------ edges
# internet user -> web apps (S1-S3) and FortiClient (S9)
edge("e-cl-inet", "client", "inet", "S1–S3 web · S9 FortiClient", NAVY, ex=(1, 0.5), en=(0, 0.7),
     pts=[(560, 696), (560, 375)], lpos=-0.35)
edge("e-inet-plb", "inet", "plb", "", NAVY, ex=(1, 0.3), en=(0, 0.5), pts=[(760, 349), (760, 211)])
edge("e-plb-a", "plb", "edgea", "active", NAVY, ex=(1, 0.5), en=(0, 0.5))
edge("e-plb-b", "plb", "edgeb", "S10 standby", NAVY, dashed=1, ex=(1, 0.8), en=(0, 0.3), pts=[(990, 227), (990, 411)])
edge("e-ha", "edgea", "edgeb", "HA heartbeat", GREY, dashed=1, width=1.5, arrow="none", ex=(0.5, 1), en=(0.5, 0))
edge("e-a-fwb", "edgea", "fwb", "VIP → WAF  (S2 attack blocked here)", NAVY, ex=(1, 0.3), en=(0, 0.3))
edge("e-fwb-web", "fwb", "web", "S1 :80", NAVY, ex=(0.3, 1), en=(0.5, 0), pts=[(1516, 560), (886, 560)])
edge("e-fwb-aks", "fwb", "aks", "S3 :8080", NAVY, ex=(0.7, 1), en=(0.5, 0), pts=[(1536, 572), (1231, 572)])
# spoke traffic through the internal load balancer (S4, S5)
edge("e-aks-ilb", "aks", "ilb", "S4 east-west · S5 egress", DKGREEN, ex=(0, 0.5), en=(0.5, 1),
     pts=[(1190, 676), (1190, 520), (1316, 520)], lpos=0.3)
edge("e-ilb-a", "ilb", "edgea", "", DKGREEN, ex=(0, 0.5), en=(1, 0.8), pts=[(1250, 326), (1250, 227)])
# IPsec (S7, S8)
edge("e-dc-vpn", "dcfgt", "vpnfgt", "S7 IPsec via ISP 1 / ISP 2", ORANGE, dashed=1, start="block", ex=(1, 0.5),
     en=(0, 0.3), straight=True, lpos=-0.3)
edge("e-br-vpn", "brfgt", "vpnfgt", "IPsec", ORANGE, dashed=1, start="block", ex=(1, 0.5), en=(0, 0.7),
     straight=True, lpos=0.2)
edge("e-br-dc", "brfgt", "dcfgt", "S8 direct IPsec\nbranch ↔ DC", ORANGE, dashed=1, start="block", ex=(0.5, 0),
     en=(0.5, 1))
edge("e-dc-srv", "dcsrv", "dcfgt", "LAN", GREY, width=1.5, arrow="none", ex=(1, 0.5), en=(0, 0.5))
edge("e-br-srv", "brsrv", "brfgt", "LAN", GREY, width=1.5, arrow="none", ex=(1, 0.5), en=(0, 0.5))
# peering
edge("e-peer1", "hub", "app1", "", GREY, dashed=1, width=1.5, arrow="none", ex=(0.2897, 1), en=(0.9118, 0))
edge("e-peer2", "hub", "app2", "", GREY, dashed=1, width=1.5, arrow="none", ex=(0.6056, 1), en=(0.8, 0))
edge("e-peer3", "hub", "siem", "", GREY, dashed=1, width=1.5, arrow="none", ex=(0.972, 1), en=(0.9091, 0))
# logs (S11)
edge("e-syslog", "hub", "coll", "S11 syslog", GREY, dotted=True, ex=(0.9196, 1), en=(0.5, 0), lpos=-0.5)
edge("e-coll-ch", "coll", "ch", "Vector", GREY, dotted=True, ex=(0, 0.5), en=(1, 0.5))
edge("e-evh-ch", "evh", "ch", "Azure logs", GREY, dotted=True, ex=(0, 0.5), en=(0, 0.5), pts=[(1572, 806), (1572, 676)])

xml = ('<mxfile host="drawio" type="device"><diagram id="lz-demo" name="LZ demo environment">'
       f'<mxGraphModel dx="{W}" dy="{H}" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
       f'fold="1" page="1" pageScale="1" pageWidth="{W}" pageHeight="{H}" background="#FFFFFF" math="0" shadow="0">'
       '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) + "</root></mxGraphModel></diagram></mxfile>")
open(OUT, "w", encoding="utf-8", newline="\n").write(xml)
print("cells:", len(cells), "->", OUT)
