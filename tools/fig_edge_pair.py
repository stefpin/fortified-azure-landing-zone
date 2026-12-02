"""Draws Figure 2 of the runbook: the one-arm edge FortiGate pair with its two Azure load balancers.
Usage: python fig_edge_pair.py [out.png]"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fig-edge-pair.png")

names = {f.name for f in font_manager.fontManager.ttflist}
plt.rcParams["font.family"] = "Segoe UI" if "Segoe UI" in names else "Arial"

BLUE, BLUE_BG = "#0078D4", "#E8F1FB"
RED, RED_BG = "#C42B1C", "#FDECEA"
GREY, GREY_BG = "#6B7280", "#F3F4F6"
GREEN, GREEN_BG = "#107C10", "#E9F7EF"
GOLD, GOLD_BG = "#C69200", "#FFF8E1"
INK = "#111827"

fig, ax = plt.subplots(figsize=(10, 6.6), dpi=200)
ax.set_xlim(0, 100)
ax.set_ylim(0, 66)
ax.axis("off")


def box(x, y, w, h, edge, fill, title, lines=(), lw=1.6, ls="-", title_size=10.5, line_size=9):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                linewidth=lw, edgecolor=edge, facecolor=fill, linestyle=ls))
    n = len(lines)
    top = y + h - 2.2 if n else y + h / 2
    ax.text(x + w / 2, top, title, ha="center", va="center", fontsize=title_size, fontweight="bold", color=INK)
    for i, ln in enumerate(lines):
        ax.text(x + w / 2, top - 2.9 * (i + 1), ln, ha="center", va="center", fontsize=line_size, color=INK)


def arrow(p1, p2, color, ls="-", lw=2.0, both=False):
    style = "<|-|>" if both else "-|>"
    ax.add_patch(FancyArrowPatch(p1, p2, arrowstyle=style, mutation_scale=13, color=color, linewidth=lw,
                                 linestyle=ls, shrinkA=2, shrinkB=2))


# Internet / client
box(22, 58.5, 56, 5.5, GOLD, GOLD_BG, "Internet users and remote users (client VM, <CLIENT_PIP>)")
# Public load balancer
box(14, 46, 72, 8.6, BLUE, BLUE_BG, "Public load balancer lb-lz-edge-ext  –  <EDGE_PIP>",
    ["TCP 80 / 8080 with floating IP  ·  UDP 500 / 4500 (FortiClient)  ·  outbound internet (NAT)"])
# FortiGates
box(3, 24, 40, 15.5, RED, RED_BG, "LZ-HUB-EDGE-A  ·  zone 1  ·  ACTIVE",
    ["port2 10.6.0.69 – all traffic (one-arm)", "port1 10.6.0.4 – HA heartbeat only",
     "answers the health check TCP 8008"], lw=2.2)
box(57, 24, 40, 15.5, GREY, GREY_BG, "LZ-HUB-EDGE-B  ·  zone 2  ·  PASSIVE",
    ["port2 10.6.0.70 – all traffic (one-arm)", "port1 10.6.0.5 – HA heartbeat only",
     "silent until it becomes active"], ls="--")
# Internal load balancer
box(14, 11.5, 72, 7.6, BLUE, BLUE_BG, "Internal load balancer lb-lz-edge-int  –  10.6.0.68",
    ["one HA-ports rule: every protocol and port  ·  same health check TCP 8008"])
# Spokes
box(8, 1, 84, 5.8, GREEN, GREEN_BG, "App1 · App2 (AKS) · SIEM · FortiWeb · jump VM     route 0.0.0.0/0 → 10.6.0.68")

# Arrows
arrow((50, 58.3), (50, 55.0), GOLD, both=True)
arrow((32, 45.6), (23, 40.0), RED, lw=2.4, both=True)
arrow((68, 45.6), (77, 40.0), GREY, ls="--", lw=1.6, both=True)
arrow((23, 23.6), (32, 19.5), RED, lw=2.4, both=True)
arrow((77, 23.6), (68, 19.5), GREY, ls="--", lw=1.6, both=True)
arrow((50, 11.1), (50, 7.2), GREEN, both=True)
# Heartbeat
ax.plot([43.4, 56.6], [27.2, 27.2], color="#5C2D91", linewidth=2.0, linestyle=(0, (4, 2)))
ax.text(50, 31.9, "FGCP heartbeat,", ha="center", va="center", fontsize=8.6, color="#5C2D91", fontweight="bold")
ax.text(50, 29.6, "config + session sync", ha="center", va="center", fontsize=8.6, color="#5C2D91", fontweight="bold")
ax.text(50, 25.0, "port1 ↔ port1", ha="center", va="center", fontsize=8.2, color="#5C2D91")
ax.text(50, 22.9, "snet-fgt-hasync", ha="center", va="center", fontsize=8.2, color="#5C2D91")
# Legend
ax.text(50, 43.0, "Solid red = path while A is active   ·   dashed grey = path after a failover to B",
        ha="center", va="center", fontsize=8.4, color=GREY, style="italic")

fig.tight_layout(pad=0.3)
fig.savefig(OUT, dpi=200, facecolor="white")
print("saved", OUT)
