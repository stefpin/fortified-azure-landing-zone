# Fortified Azure Landing Zone

### A highly available, secure, resilient and scalable hub-and-spoke landing zone on Azure, defended end to end by Fortinet

[![Microsoft Azure](https://img.shields.io/badge/Microsoft-Azure-0078D4?logo=microsoftazure&logoColor=white)](https://learn.microsoft.com/azure/cloud-adoption-framework/ready/landing-zone/)
[![Fortinet FortiGate](https://img.shields.io/badge/Fortinet-FortiGate%20HA-DA291C?logo=fortinet&logoColor=white)](https://docs.fortinet.com/product/fortigate-public-cloud)
[![Fortinet FortiWeb](https://img.shields.io/badge/Fortinet-FortiWeb%20WAF-DA291C?logo=fortinet&logoColor=white)](https://docs.fortinet.com/product/fortiweb-public-cloud)
![SD-WAN](https://img.shields.io/badge/SD--WAN-IPsec-DA291C)
![ClickHouse](https://img.shields.io/badge/SIEM-ClickHouse%20%2B%20Grafana-FFCC01?logo=clickhouse&logoColor=black)
![AKS](https://img.shields.io/badge/Azure-AKS-326CE5?logo=kubernetes&logoColor=white)
![Beginner friendly](https://img.shields.io/badge/guide-beginner%20friendly-2EA44F)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

Every packet that enters, leaves or crosses this landing zone is **inspected, logged and governed**. Internet users,
spoke-to-spoke traffic, branch offices, the data centre, remote workers and Azure PaaS services all pass the same
Fortinet security chain. The edge firewalls run as an **Active/Passive pair across two Azure availability zones**,
so the platform keeps serving when a firewall or a whole zone fails.

This repository is a **complete, tested and reproducible build**. It contains a step-by-step runbook written for
beginners, a 12-scenario live demo script, a traffic visualizer that draws every flow on a map with the firewall
log lines as proof, and all the code. The demo runs entirely on **free Fortinet licences**, so anyone with an Azure
subscription can rebuild it. The exact differences from a production build are documented.

<p align="center"><img src="diagrams/architecture.png" alt="Fortified Azure Landing Zone – demo environment" width="100%"></p>

## At a glance

| | |
|---|---|
| 🛡️ **Defence in depth** | Azure public load balancer → **FortiGate** (firewall and IPS) → **FortiWeb** (WAF) → app. Network security groups on every subnet, route tables that force every flow through a firewall, and private endpoints for PaaS |
| ♻️ **High availability** | FortiGate **Active/Passive (FGCP)** in availability zones 1 and 2 behind an internal and a public Azure load balancer. Failover tested live (scenario S10): the passive unit carried the traffic in **under a minute**, with 2 of 160 test web requests lost |
| 🌐 **Hybrid by design** | **SD-WAN over IPsec**: a data centre with **two ISP links** that fails over automatically, and a branch that talks to the DC **directly**, not through Azure |
| 🔐 **Zero exposure** | **No management port is open to the internet.** Admin access only through Azure Bastion, a jump VM and the Azure serial console |
| 🧭 **Private PaaS** | Azure SQL, Key Vault, App Service, API Management (internal) and Event Hubs, reachable only on private addresses |
| 👀 **Full visibility** | FortiGate, FortiWeb and Azure platform logs in a **ClickHouse SIEM** with a Grafana dashboard. The firewall evidence arrives about **1 second** behind real time |
| 🏛️ **Guardrails** | **Azure Policy** enforces the allowed region, a mandatory tag and no public IPs on network cards. A non-compliant deployment is refused live (S12) |
| 📈 **Built to grow** | Hub-and-spoke: a new application = a new spoke, a peering and a route. FortiGates (with full licences), AKS and every VM scale up without a redesign |
| 🎓 **Beginner friendly** | 22 chapters and 10 appendices. Every step says **where** to type, **what** to paste, **what you should see** and **why** |

## The 12 scenarios you can show live

| # | Scenario | What it proves |
|---|---|---|
| S1 | Publish App1 to the internet | Web traffic passes the edge FortiGate (IPS) **and** FortiWeb (WAF) before it reaches the app |
| S2 | Block a web attack | A SQL-injection attempt is stopped by FortiWeb and logged |
| S3 | Publish App2 on AKS | Containers get the same security chain as VMs |
| S4 | East-west segmentation | App2 → App1 is allowed on HTTP, App1 → App2 is denied: spokes can't talk freely |
| S5 | Controlled internet egress | Servers reach the internet only through one known IP. A URL filter and threat feeds block bad sites and networks |
| S6 | Private PaaS services | SQL, Key Vault, App Service and APIM resolve to private IPs; App Service refuses the internet |
| S7 | DC to Azure with ISP failover | Pull ISP 1 and SD-WAN keeps the DC connected over ISP 2 |
| S8 | Branch to DC directly | Branch-to-DC traffic goes straight over the internet; the hub never sees it |
| S9 | Remote user with FortiClient | Remote staff reach only the approved application |
| S10 | FortiGate HA failover across zones | Stop the active firewall: the passive one in the other zone takes over and the load balancers follow it |
| S11 | SIEM | Firewall, WAF and Azure logs land in ClickHouse and appear in Grafana |
| S12 | Governance guardrails | Azure Policy blocks deployments that break the rules |

> [!TIP]
> The **Traffic Visualizer** turns S1–S5 and S7–S11 into one-click live scenes: it draws the path on a map of the
> landing zone and shows the exact FortiGate or FortiWeb log line that allowed or blocked each test
> ([chapter 18](docs/18-traffic-visualizer.md)).

<p align="center"><img src="docs/images/fig4-tour.png" alt="Traffic Visualizer" width="100%"></p>

## Start here

| If you are… | Read |
|---|---|
| **New to Azure or Fortinet** | [docs/00-start-here.md](docs/00-start-here.md): the words you will meet, how to read the runbook and how to plan your build |
| **Ready to build** | [Chapter 3 – Before you start](docs/03-before-you-start.md), then the phases in order ([contents](docs/README.md)) |
| **Preparing a demo** | [Chapter 17 – Demo script](docs/17-demo-script.md) and [chapter 18 – Traffic Visualizer](docs/18-traffic-visualizer.md) |
| **Designing for production** | [Section 1.5 – What is simplified in the demo](docs/01-about-this-runbook.md) and [chapter 2 – What you will build](docs/02-what-you-will-build.md) |

```mermaid
flowchart LR
    A["📖 Read<br/>chapters 1–3"] --> B["🏗️ Build<br/>phases 1–13<br/>(chapters 4–16)"]
    B --> C["✅ Validate<br/>chapter 19"]
    C --> D["🎬 Demo<br/>chapters 17–18"]
    D --> E["🧹 Clean up<br/>chapter 22"]
```

Plan **2 to 3 working days** for your first build. Everything is done in the Azure Portal and Azure Cloud Shell from a
web browser. You don't need to install anything on your computer.

## How the traffic flows

```mermaid
flowchart LR
    U(["Internet user / remote worker"]) --> PLB["Azure public<br/>load balancer"]
    PLB --> FG{{"FortiGate HA pair<br/>(active in zone 1,<br/>passive in zone 2)"}}
    FG -->|"VIP · web"| FWB["FortiWeb WAF"]
    FWB --> APP1["App1 · VM"]
    FWB --> APP2["App2 · AKS"]
    SP["Spoke servers"] -->|"0.0.0.0/0 via<br/>internal LB"| FG
    FG -->|"NAT · URL filter<br/>· threat feeds"| NET(["Internet"])
    DC["Data centre<br/>(2 ISPs)"] <-->|"SD-WAN IPsec"| VPN{{"VPN FortiGate"}}
    BR["Branch"] <-->|"IPsec"| VPN
    BR <-->|"direct IPsec"| DC
    VPN --> SP
    FG -.->|syslog| SIEM[("ClickHouse SIEM<br/>+ Grafana")]
    VPN -.->|syslog| SIEM
    FWB -.->|syslog| SIEM
```

## Repository layout

| Path | What it is |
|---|---|
| [`docs/`](docs/README.md) | **The runbook**: 22 chapters and 10 appendices, from foundation to demo script, troubleshooting, cost and clean-up |
| [`docs/00-start-here.md`](docs/00-start-here.md) | Beginner's guide: concepts in simple words, how to read the runbook, safety rules |
| [`diagrams/`](diagrams) | Editable draw.io architecture with official Azure icons, plus a PNG export |
| [`trafficviz/`](trafficviz) | The Traffic Visualizer: installer (Azure Cloud Shell), traffic agents, controller and web page |
| [`siem/`](siem) | ClickHouse schema, Event Hubs consumer, Vector configuration, threat-feed job and the Grafana dashboard |
| [`apps/`](apps) | Kubernetes manifest of the App2 sample on AKS |
| [`tools/`](tools) | Scripts that draw the architecture diagram and the HA figure |

Every command in the runbook is copy-and-paste ready. Values that you choose yourself are written as `<PLACEHOLDERS>`.

## Free licences vs production

The demo keeps the production architecture but runs on **Fortinet's free licences**: the FortiGate permanent trial and
the FortiWeb 15-day trial. That brings limits you must know about:

| Area | Production | This demo |
|---|---|---|
| FortiGate size and licence | Full licences, multi-vCPU VMs | Free permanent trial: 1 vCPU, 3 interfaces, 3 policies, 3 static routes, no FortiGuard updates |
| IPsec encryption | AES-256 | **DES only** (the free licence's limit), so use **test data only** |
| Web filtering | FortiGuard categories and daily signatures | Static URL list, Spamhaus DROP and Block List Project threat feeds; IPS signatures from 2015 |
| FortiWeb | HA cluster, licensed | One VM on its 15-day trial |
| Routing to on-premises | BGP over SD-WAN | Static routes |

[Section 1.5](docs/01-about-this-runbook.md) lists every difference, and [Appendix F](docs/appendix-f-free-licence-test-results.md)
has the test results behind each design decision.

> [!WARNING]
> **Never send real or personal data through this demo.** Its tunnels use DES because of the free licence.

## Cost

Running everything 24 hours a day for two weeks costs roughly **US$ 915** at Azure list prices (Nov 2026, Indonesia
Central and Southeast Asia, including about US$ 160 for Microsoft Defender for Cloud). If you stop the VMs and AKS
outside demo hours, it's roughly **US$ 480**. Fortinet software costs nothing in this design.
[Chapter 21](docs/21-cost-control.md) has the calculation and stop/start scripts, and [chapter 22](docs/22-clean-up.md)
deletes everything.

## Security notes

- Keep your passwords in a private file (the runbook calls it `ENVIRONMENT.txt`) or a password manager. **Never commit
  it**: it is listed in [`.gitignore`](.gitignore).
- Never open SSH, RDP or HTTPS management ports to the internet. Use Azure Bastion, the jump VM and the serial console,
  as the runbook does.
- The Traffic Visualizer's agents accept only requests signed with a shared key, and they test only private
  addresses, the demo's own public IPs and a short list of harmless web sites. Every test stops by itself.
- Delete the demo when you're done ([chapter 22](docs/22-clean-up.md)).

## Disclaimer

This is a community reference implementation and demo, **not an official Microsoft or Fortinet product, sample or
reference architecture**. It comes with no warranty or support. It is not a production design, so review it with
your security, network and licensing teams before you reuse any part of it. Microsoft, Azure, Fortinet, FortiGate,
FortiWeb, FortiClient, ClickHouse and Grafana are trademarks of their respective owners. Contoso is a fictitious
company.

## License

[MIT](LICENSE)
