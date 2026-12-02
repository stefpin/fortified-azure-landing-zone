# Tools

| Script | What it does | Run it |
|---|---|---|
| [`diagram_gen.py`](diagram_gen.py) | Writes the draw.io architecture diagram ([`../diagrams/architecture.drawio`](../diagrams/architecture.drawio)) | `python tools/diagram_gen.py diagrams/architecture.drawio` |
| [`fig_edge_pair.py`](fig_edge_pair.py) | Draws Figure 2 of the runbook: the one-arm edge FortiGate HA pair between its two Azure load balancers | `python tools/fig_edge_pair.py docs/images/fig-edge-pair.png` (needs `pip install matplotlib`) |

Both need Python 3.10 or later. `diagram_gen.py` uses only the Python standard library.
