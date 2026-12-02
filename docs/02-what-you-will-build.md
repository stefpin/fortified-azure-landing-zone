<sub>[← 1. About this runbook](01-about-this-runbook.md) · [Contents](README.md) · [3. Before you start →](03-before-you-start.md)</sub>

# 2. What you will build

## 2.1 The big picture in simple words

Think of the landing zone as a city with one security gate:

- **Hub** (vnet-lz-hub, 10.6.0.0/22) = the security gate. It contains the edge FortiGate pair with its two Azure load balancers, the VPN FortiGate, the FortiWeb WAF, Azure Bastion and a jump VM.
- **Edge FortiGate pair** (LZ-HUB-EDGE-A in zone 1, LZ-HUB-EDGE-B in zone 2): an Active/Passive cluster. The active unit publishes the web apps through FortiWeb, controls spoke-to-spoke and internet traffic and accepts FortiClient users; the passive unit waits and takes over if the active one fails. Each unit uses port2 for all traffic ("one-arm") and port1 only for the HA heartbeat.
- **Edge load balancers**: the public load balancer owns the edge public IP &lt;EDGE_PIP&gt; (web ports, FortiClient and outbound internet); the internal load balancer owns 10.6.0.68, the next hop of the spokes. Only the active FortiGate answers their health check, so they always send traffic to it.
- **VPN FortiGate** (LZ-HUB-VPN): one network card (10.6.0.132) with its own public IP. It ends the IPsec tunnels from the DC and the branch.
- **Spokes** = the city districts. App1 (10.4.0.0/16) has a web server, Azure SQL and Key Vault. App2 (10.5.0.0/16) has AKS, API Management and App Service. SIEM (10.6.8.0/22) has Event Hubs, a log collector and ClickHouse.
- **Route tables** send 0.0.0.0/0 to the internal load balancer (10.6.0.68) – that is, to the active edge FortiGate – and the on-premises ranges 172.16.0.0/12 to the VPN FortiGate (10.6.0.132). That is how every flow gets inspected.
- **Simulated on-premises** (Southeast Asia region): a DC FortiGate with two "ISP" links, a branch FortiGate with one link, and one small Linux server behind each of them.
- **SD-WAN overlay**: DES-encrypted IPsec tunnels over the internet – two between the DC and the hub, one between the branch and the hub, and one directly between the DC and the branch. Static routes choose the path.
- **Client VM** (Southeast Asia): a Windows 11 VM that plays the internet user and the remote worker.

The diagram below shows the demo environment exactly as this runbook builds it. [Section 2.2](#22-components-you-will-create) lists every component, and the editable draw.io file is in the [diagrams](../diagrams) folder.

<p align="center"><img src="images/architecture.png" alt="Demo environment architecture" width="900"></p>

<p align="center"><em>Figure 1 – The demo environment as built and tested: hub-and-spoke in Azure Indonesia Central, simulated data centre, branch and internet user in Azure Southeast Asia.</em></p>

## 2.2 Components you will create

| Component | Name | Region / zone | Size / SKU | Purpose in the demo |
|---|---|---|---|---|
| Edge FortiGate A | vm-lz-hub-edge-a (hostname LZ-HUB-EDGE-A) | Indonesia Central, zone 1 | Standard_F1als_v7 or Standard_D1pls_v7 (ARM64 – used in the first build), FortiOS 7.6.7 BYOL, free licence (FortiCloud account 2) | Active unit of the edge pair: internet edge, VIPs to FortiWeb, spoke-to-spoke, internet egress, FortiClient |
| Edge FortiGate B | vm-lz-hub-edge-b (LZ-HUB-EDGE-B) | Indonesia Central, zone 2 | Same size as A, free licence (FortiCloud account 5) | Passive unit; takes over when A fails |
| Edge load balancers | lb-lz-edge-ext (public), lb-lz-edge-int (internal) | Indonesia Central, zone-redundant | Standard | Send all traffic to the active edge FortiGate; outbound internet for the pair |
| VPN FortiGate | vm-lz-hub-vpn (LZ-HUB-VPN) | Indonesia Central, zone 1 | Same size as A, free licence (FortiCloud account 3) | IPsec / SD-WAN hub for the DC and the branch |
| FortiWeb WAF | vm-lz-fwb | Indonesia Central, zone 1 | Standard_D2s_v5, FortiWeb BYOL, 15-day trial | Web application firewall for App1 and App2 |
| Azure Bastion | bas-lz-hub | Indonesia Central | Basic | Browser-based RDP/SSH to hub and spoke VMs |
| Jump VM | vm-lz-jump | Indonesia Central, zone 1 | Standard_B2s_v2, Windows Server 2022 | Browser inside the network for private consoles and tests |
| App1 web VM | vm-lz-app1-web | Indonesia Central, zone 1 | Standard_D2s_v5, Ubuntu 24.04 + nginx | Sample web application (App1) |
| Azure SQL | sql-lz-demo-&lt;suffix&gt; / sqldb-lz-demo | Indonesia Central | Basic, Microsoft Entra-only authentication | App1 database, private endpoint only |
| Key Vault | kv-lz-demo-&lt;suffix&gt; | Indonesia Central | Standard | Secrets store, private endpoint only |
| AKS | aks-lz-demo | Indonesia Central, zones 1/2 | 2 x Standard_D4ls_v5, private cluster | Container platform for App2 |
| API Management | apim-lz-demo-&lt;suffix&gt; | Indonesia Central | Developer, internal VNet mode | Private API gateway for App2 |
| App Service | app-lz-demo-&lt;suffix&gt; | Indonesia Central | B1 Linux (P0v3 in the first build – B1 had no capacity) | PaaS web app with private endpoint + VNet integration |
| Event Hubs | evhns-lz-demo-&lt;suffix&gt; | Indonesia Central | Standard, 1 throughput unit | Transports Azure platform logs to ClickHouse |
| Log collector | vm-lz-collector | Indonesia Central, zone 1 | Standard_D2s_v5, Ubuntu + Vector + Grafana | Receives syslog; dashboards |
| ClickHouse | vm-lz-clickhouse | Indonesia Central, zone 1 | Standard_D4s_v5, Ubuntu | SIEM database (single node) |
| Log Analytics | law-lz-demo | Indonesia Central | Pay-as-you-go | Azure-native copy of platform logs |
| DC FortiGate | vm-lz-dc-fgt (LZ-DC-FGT) | Southeast Asia | Standard_F1als_v7, free licence (FortiCloud account 1) | On-premises DC firewall with 2 ISP links |
| DC server | vm-lz-dc-srv | Southeast Asia | Standard_B2ats_v2, Ubuntu | A "real server" in the DC |
| Branch FortiGate | vm-lz-br-fgt (LZ-BR-FGT) | Southeast Asia | Standard_F1als_v7, free licence (FortiCloud account 4) | Branch firewall with 1 ISP link |
| Branch server | vm-lz-br-srv | Southeast Asia | Standard_B2ats_v2, Ubuntu | A "real server" in the branch |
| Client VM | vm-lz-client | Southeast Asia | Standard_B2as_v2 (fallback Standard_D2s_v5), Windows 11 | Internet user and FortiClient remote user |
| Bastion Developer | created from the client VM | Southeast Asia | Developer (free) | Browser access to the client VM |
| FortiManager (optional) | vm-lz-fmg | Indonesia Central, zone 1 | Standard_D4s_v5 | Central Fortinet management ([chapter 16](16-phase-13-fortimanager-optional.md)) |
| LZ Traffic Visualizer | controller on vm-lz-jump; agents on 7 VMs and a pod in AKS | – | No new Azure resources (3 NSG rules, 1 Kubernetes service) | Live traffic view with firewall evidence ([chapter 18](18-traffic-visualizer.md)) |

Figure 2 shows how the edge pair works. Both load balancers ask TCP port 8008 on each FortiGate's port2 every 5 seconds. Only the active unit answers, so both load balancers send all traffic – web requests, FortiClient tunnels and the spokes' internet and spoke-to-spoke traffic – to the active unit. The passive unit receives the configuration and the session table over the heartbeat on port1.

<p align="center"><img src="images/fig-edge-pair.png" alt="Figure 2 – The edge FortiGate pair: one-arm FortiGates behind a public and an internal load balancer" width="806"></p>

<p align="center"><em>Figure 2 – The edge FortiGate pair: one-arm FortiGates behind a public and an internal load balancer</em></p>

- **Failover**: if the active unit stops, the passive unit notices the missing heartbeat within about a second, becomes active and starts answering the health check. After two answers (about 10 seconds) both load balancers send new connections to it. Routes and public IPs never change.
- **One-arm**: the 1-vCPU size allows only two network cards, and the HA heartbeat needs a card of its own (tested, [Appendix F](appendix-f-free-licence-test-results.md)). So every packet enters and leaves an edge FortiGate through port2.

## 2.3 Resource groups

A resource group is a folder in Azure that holds related resources. Deleting the folder deletes everything inside it.

| Resource group | Region | Contains |
|---|---|---|
| rg-lz-demo-hub | Indonesia Central | Hub VNet, edge FortiGate pair and its two load balancers, VPN FortiGate, FortiWeb, Bastion, hub route table |
| rg-lz-demo-mgmt | Indonesia Central | Log Analytics, private DNS zones, jump VM, FortiManager (optional) |
| rg-lz-demo-app1 | Indonesia Central | App1 VNet, web VM, Azure SQL, Key Vault, private endpoints |
| rg-lz-demo-app2 | Indonesia Central | App2 VNet, AKS, API Management, App Service, private endpoint |
| rg-lz-demo-siem | Indonesia Central | SIEM VNet, Event Hubs, collector VM, ClickHouse VM |
| rg-lz-demo-onprem | Southeast Asia | Simulated DC and branch: VNets, FortiGates, servers, public IPs. |
| rg-lz-demo-client | Southeast Asia | Client VM, its VNet, public IP and Bastion Developer |

## 2.4 IP address plan

Ranges must never overlap, otherwise routing breaks. Use these values exactly.

### Azure hub (Indonesia Central)

| VNet (address space) | Subnet | Prefix | Important IP addresses |
|---|---|---|---|
| vnet-lz-hub – 10.6.0.0/22 | snet-fgt-hasync | 10.6.0.0/26 | Edge FortiGate A port1 10.6.0.4, edge FortiGate B port1 10.6.0.5 – HA heartbeat only, no internet access |
|  | snet-fgt-internal | 10.6.0.64/26 | Internal load balancer **10.6.0.68** = next hop for 0.0.0.0/0; edge A port2 10.6.0.69, edge B port2 10.6.0.70; Azure gateway 10.6.0.65 |
|  | snet-fgt-vpn | 10.6.0.128/26 | VPN FortiGate port1 10.6.0.132 + public IP pip-lz-hub-vpn (&lt;VPN_PIP&gt;) = next hop for 172.16.0.0/12 |
|  | snet-fwb | 10.6.1.32/27 | FortiWeb 10.6.1.36 |
|  | snet-mgmt | 10.6.1.64/27 | Jump VM 10.6.1.68, FortiManager 10.6.1.69 (optional) |
|  | AzureBastionSubnet | 10.6.2.0/26 | Azure Bastion |
|  | (reserved, not created) | 10.6.3.0/26 | Future GatewaySubnet |

The edge public IP pip-lz-hub-edge (&lt;EDGE_PIP&gt;) belongs to the public load balancer lb-lz-edge-ext, not to a network card. The edge FortiGates have no public IP of their own.

### Azure spokes (Indonesia Central) – same as version 0.1

| VNet (address space) | Subnet | Prefix | Important IP addresses |
|---|---|---|---|
| vnet-lz-app1 – 10.4.0.0/16 | snet-web | 10.4.1.0/24 | App1 web VM 10.4.1.4 |
|  | snet-pe | 10.4.2.0/24 | Private endpoints for Azure SQL and Key Vault |
| vnet-lz-app2 – 10.5.0.0/16 | snet-aks | 10.5.0.0/22 | AKS nodes; AKS internal load balancers 10.5.3.250 (App2) and 10.5.3.251 (traffic agent, [chapter 18](18-traffic-visualizer.md)) |
|  | snet-apim | 10.5.4.0/27 | API Management (internal mode) |
|  | snet-appsvc-int | 10.5.4.64/26 | App Service VNet integration (delegated subnet) |
|  | snet-pe | 10.5.5.0/24 | Private endpoint for App Service |
| vnet-lz-siem – 10.6.8.0/22 | snet-siem | 10.6.8.0/24 | Collector 10.6.8.4, ClickHouse 10.6.8.5 |
|  | snet-pe | 10.6.9.0/24 | Private endpoint for Event Hubs |
| Other ranges | AKS pods (overlay) | 192.168.0.0/16 | Used only inside AKS |
|  | Remote-access VPN pool | 10.250.0.0/24 | FortiClient users get 10.250.0.10–10.250.0.100 |

All Azure ranges fit inside **10.4.0.0/14** (10.4.0.0 – 10.7.255.255). All simulated on-premises ranges fit inside **172.16.0.0/12**.

### Simulated on-premises and client (Southeast Asia)

| VNet (address space) | Subnet | Prefix | Important IP addresses |
|---|---|---|---|
| vnet-lz-sim-dc – 172.16.10.0/23 | snet-dc-wan | 172.16.10.0/27 | DC FortiGate port1 172.16.10.4 + public IP pip-dc-wan = "ISP 1" (&lt;DC_ISP1_PIP&gt;) |
|  | snet-dc-isp2 | 172.16.10.32/27 | DC FortiGate port2 172.16.10.36 + public IP pip-dc-isp2 = "ISP 2" (&lt;DC_ISP2_PIP&gt;) |
|  | snet-dc-lan | 172.16.11.0/24 | DC server 172.16.11.10; route 0.0.0.0/0 → 172.16.10.4 |
| vnet-lz-sim-branch – 172.16.20.0/23 | snet-br-wan | 172.16.20.0/27 | Branch FortiGate port1 172.16.20.4 + public IP pip-br-wan (&lt;BRANCH_PIP&gt;) |
|  | snet-br-lan | 172.16.21.0/24 | Branch server 172.16.21.10; route 0.0.0.0/0 → 172.16.20.4 |
| vnet-lz-client – 10.100.0.0/24 | snet-client | 10.100.0.0/24 | Client VM + public IP pip-lz-client (&lt;CLIENT_PIP&gt;) |

> [!NOTE]
> The DC and branch servers sit in their own subnet but are not behind a separate FortiGate network card. An Azure route table sends all their traffic to the FortiGate's port1, which works like a LAN interface. This saves network cards, because the 1-vCPU VM size allows only two.

### SD-WAN tunnels (IPsec, no tunnel IP addresses)

| Tunnel (hub name ↔ site name) | Hub side | Remote side | Path |
|---|---|---|---|
| to-dc-isp1 ↔ to-hub-isp1 | VPN FortiGate &lt;VPN_PIP&gt; | DC port1 &lt;DC_ISP1_PIP&gt; | Internet via DC ISP 1 (preferred) |
| to-dc-isp2 ↔ to-hub-isp2 | VPN FortiGate &lt;VPN_PIP&gt; | DC port2 &lt;DC_ISP2_PIP&gt; | Internet via DC ISP 2 (backup) |
| to-branch ↔ to-hub | VPN FortiGate &lt;VPN_PIP&gt; | Branch port1 &lt;BRANCH_PIP&gt; | Internet |
| DC to-branch ↔ branch to-dc | – (not via Azure) | DC port1 ↔ branch port1 | Internet, directly between DC and branch |

All tunnels use IKEv2, DES-SHA256 and Diffie-Hellman group 14, with one pre-shared key &lt;S2S_PSK&gt;. They have no IP addresses: static routes point straight at the tunnel interfaces.

## 2.5 How traffic flows (read this once)

| Flow | Path | Who inspects it |
|---|---|---|
| Internet user → App1 web | Client VM → &lt;EDGE_PIP&gt; port 80 → public load balancer → active edge FortiGate (VIP) → FortiWeb 10.6.1.36 → web VM 10.4.1.4 | Edge FortiGate (firewall + IPS) and FortiWeb (WAF) |
| Internet user → App2 (AKS) | Same chain on port 8080 → FortiWeb → AKS internal load balancer 10.5.3.250 | Edge FortiGate + FortiWeb |
| App2 → App1 (east-west) | AKS node → route 0.0.0.0/0 → 10.6.0.68 (internal load balancer) → active edge FortiGate → App1 | Edge policy east-west-and-vpn: HTTP and ping only. App1 → App2 is denied and logged. |
| Any spoke → internet | Spoke → 10.6.0.68 → active edge FortiGate (NAT to its port2 address) → public load balancer outbound rule → internet with &lt;EDGE_PIP&gt; | Edge policy azure-to-internet: static URL filter, threat feeds (sites and IP ranges), application control, IPS (2015 signatures) |
| DC / branch → Azure | Server → its FortiGate → DES tunnel over the internet → VPN FortiGate → spoke | Site FortiGate and VPN FortiGate |
| Azure → DC / branch | Spoke route 172.16.0.0/12 → 10.6.0.132 → VPN FortiGate → tunnel → site FortiGate | VPN FortiGate and site FortiGate |
| Branch ↔ DC | Branch FortiGate → direct DES tunnel → DC FortiGate (never through Azure) | Branch and DC FortiGates |
| Remote user → App1 | Client VM FortiClient → &lt;EDGE_PIP&gt; UDP 500/4500 → public load balancer → active edge FortiGate → App1 | Edge FortiGate policy east-west-and-vpn (DES tunnel) |
| Edge failover (S10) | Active edge FortiGate stops → the passive unit becomes active and answers the health check → both load balancers send new connections to it (about 10–20 seconds) | – |
| Threat feeds | Collector 10.6.8.4 downloads Spamhaus DROP and the Block List Project list once a day; the edge FortiGates fetch http://10.6.8.4/feeds/… every 5 minutes | – |
| Logs | Fortinet syslog → collector 10.6.8.4 (Vector) → ClickHouse; Azure diagnostic logs → Event Hubs → consumer service on the ClickHouse VM (managed identity) → ClickHouse | – |
| Traffic visualizer ([chapter 18](18-traffic-visualizer.md)) | Controller on the jump VM 10.6.1.68 → agents on TCP 7799: spokes over VNet peering, DC and branch through the VPN FortiGate and the tunnels, client VM through the edge FortiGate's internet exit; the controller reads ClickHouse on TCP 8123 | VPN FortiGate and site policies; edge policy 2 for the client VM |

## 2.6 How the design fits the free licence

Each free FortiGate may have at most **3 interfaces** (IPsec tunnels and loopbacks count, network cards do not), **3 firewall policies** and **3 static routes**. The design spreads the work over five FortiGates so that each one stays inside these limits:

| FortiGate (FortiCloud account) | Interfaces (limit 3) | Firewall policies (limit 3) | Static routes (limit 3) |
|---|---|---|---|
| Edge A and edge B (accounts 2 and 5, same configuration) | port1 (heartbeat), port2 + 1 dial-up tunnel ra-forticlient | 1 internet-to-fortiweb<br>2 azure-to-internet<br>3 east-west-and-vpn | 1: 0.0.0.0/0 via port2 |
| VPN (account 3) | port1 + 3 tunnels | 1 onprem-to-azure<br>2 azure-to-onprem<br>3 deny-onprem-transit | 3: DC via ISP 1, DC via ISP 2 (backup), branch |
| DC (account 1) | port1, port2 + 3 tunnels | 1 dc-to-azure-and-branch<br>2 azure-and-branch-to-dc<br>3 dc-lan-to-internet | 3: Azure via SD-WAN, branch, backup default route via port2 (ISP 2) |
| Branch (account 4) | port1 + 2 tunnels | 1 br-to-azure-and-dc<br>2 azure-and-dc-to-br<br>3 br-lan-to-internet | 2: Azure, DC |

> [!NOTE]
> Tested on 20 Nov 2026 on the DC FortiGate (FortiOS 7.6.7, free licence): three tunnels, three policies that list several interfaces and a BGP configuration were all accepted. After a restart, however, only the first tunnels kept extra settings such as an IP address. That is why the tunnels have no IP addresses and static routes replace BGP.
>
> The default interfaces **fortilink** and **default-mesh** also count after a restart, so [section 6.1](06-phase-03-fortigate-ha-bastion-jump.md#61-prepare-every-fortigate-delete-unused-default-interfaces) deletes them on every FortiGate. HA uses no extra interface, policy or route, so the edge pair has the same limits as one FortiGate. [Appendix F](appendix-f-free-licence-test-results.md) lists all test results.

## 2.7 Demo scenarios you will be able to show

| # | Scenario | With free licences | Chapter |
|---|---|---|---|
| S1 | Publish App1 to the internet through the edge FortiGate + FortiWeb | Yes | 17.1 |
| S2 | Block a SQL-injection attack with FortiWeb | Yes (built-in signatures) | 17.2 |
| S3 | Publish App2 (AKS) through the same security chain | Yes | 17.3 |
| S4 | East-west segmentation: App2 → App1 allowed, App1 → App2 blocked | Yes | 17.4 |
| S5 | Controlled internet egress from spokes | Partly: static URL list and threat feeds (known malicious sites and networks) instead of FortiGuard categories; IPS and application control use 2015 signatures | 17.5 |
| S6 | Private PaaS: SQL, Key Vault, App Service, APIM reachable only privately | Yes | 17.6 |
| S7 | DC ↔ Azure over SD-WAN with ISP failover | Yes, with DES tunnels and static routes | 17.7 |
| S8 | Branch ↔ DC directly over the internet (not via Azure) | Yes, with DES | 17.8 |
| S9 | Remote user with FortiClient | Yes, with DES (tested with FortiClient VPN 7.4.3 on 20 Nov 2026) | 17.9 |
| S10 | FortiGate HA failover across availability zones | Yes – Active/Passive pair of free-licence FortiGates; about 10–20 s; open connections reconnect (fallback in [section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form)) | 17.10 |
| S11 | SIEM: firewall, WAF and Azure logs in ClickHouse/Grafana | Yes | 17.11 |
| S12 | Governance: Azure Policy blocks a non-compliant deployment | Yes | 17.12 |

The **LZ Traffic Visualizer** ([chapter 18](18-traffic-visualizer.md)) shows S1–S5 and S7–S11 live on a map of the landing zone, with the firewall log lines as proof. [Section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session) has one demo scene for each of them.

---

<sub>[← 1. About this runbook](01-about-this-runbook.md) · [Contents](README.md) · [3. Before you start →](03-before-you-start.md)</sub>
