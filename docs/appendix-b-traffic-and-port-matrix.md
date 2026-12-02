<sub>[← Appendix A – Variables block](appendix-a-variables-block.md) · [Contents](README.md) · [Appendix C – FortiGate command cheat sheet →](appendix-c-fortigate-command-cheat-sheet.md)</sub>

# Appendix B – Traffic and port matrix

| From | To | Port | Path | Allowed by |
|---|---|---|---|---|
| Client VM (&lt;CLIENT_PIP&gt;) | App1 web (10.4.1.4) | TCP 80 | &lt;EDGE_PIP&gt; (public load balancer, floating IP) → active edge FortiGate VIP on port2 → FortiWeb 10.6.1.36 | NSG Allow-Web-From-Client and Allow-Transit-To-Azure (nsg-hub-fgt-int), edge policy 1, nsg-hub-fwb, FortiWeb pol-app1, nsg-app1-web |
| Client VM | App2 AKS (10.5.3.250) | TCP 8080 → 80 | Same chain, port 8080 | Same + FortiWeb pol-app2 |
| App2 (10.5.0.0/16) | App1 (10.4.0.0/16) | HTTP, ICMP | UDR → 10.6.0.68 (internal load balancer) → active edge FortiGate | Edge policy 3 |
| App1 | App2 | any | UDR → 10.6.0.68 → active edge FortiGate | Denied by the implicit deny (logged) |
| Spokes and hub subnets | Internet | TCP, UDP (no ping) | UDR → 10.6.0.68 → active edge FortiGate (NAT) → public load balancer outbound rule (&lt;EDGE_PIP&gt;) | NSG Allow-Azure-Transit, edge policy 2 |
| DC / branch LANs | Azure (10.4.0.0/14) | any | Tunnel → VPN FortiGate → port1 | Site policy 1 + VPN policy 1; NSG Allow-OnPrem-To-Azure and the site transit rules |
| Azure | DC / branch LANs | any | UDR 172.16.0.0/12 → 10.6.0.132 → tunnel | VPN policy 2 + site policy 2; NSG Allow-Azure-To-OnPrem and the site transit rules |
| Branch LAN | DC LAN | any | Direct branch ↔ DC tunnel | Branch and DC policies 1 and 2; site transit rules |
| FortiClient users (10.250.0.0/24) | App1 | HTTP, ICMP | Dial-up IPsec → active edge FortiGate | Edge policy 3, NSG Allow-Transit-To-Azure |
| Fortinet devices | Collector 10.6.8.4 | UDP 5514 | Hub VNet / tunnels → SIEM VNet | nsg-siem Allow-Syslog (+ VPN policy 1 for the DC and branch) |
| Collector / Grafana | ClickHouse 10.6.8.5 | TCP 8123/9000 | Same subnet | nsg-siem |
| ClickHouse VM (ehconsumer) | Event Hubs PE (10.6.9.x) | TCP 5671 (AMQP) | Private endpoint | Event Hubs network rules; role Azure Event Hubs Data Receiver (managed identity) |
| Jump VM | 10.6.0.68 (active edge), 10.6.0.69/70, 10.6.0.132; FortiWeb 10.6.1.36 | TCP 80 (FortiGate GUI), 8443 (FortiWeb GUI), 22 | Hub VNet | NSG default rules (VirtualNetwork); FortiGate allowaccess http and fgtadmin trusthost 10.6.1.64/27 |
| Jump VM (visualizer controller) | Agents: App1 10.4.1.4, AKS 10.5.3.251, collector 10.6.8.4, ClickHouse 10.6.8.5 | TCP 7799 | VNet peering | NSG Allow-TrafficViz-Agent (nsg-app1-web, nsg-siem) |
| Jump VM (visualizer controller) | Agents: DC server 172.16.11.10, branch server 172.16.21.10 | TCP 7799 | UDR 172.16.0.0/12 → VPN FortiGate → tunnel | VPN policy 2 + site policy 2 |
| Jump VM (visualizer controller) | Agent on the client VM (&lt;CLIENT_PIP&gt;) | TCP 7799 | UDR → active edge FortiGate (NAT) → &lt;EDGE_PIP&gt; → internet | Edge policy 2; NSG Allow-TrafficViz-From-Edge; Windows Firewall rule on the client VM |
| Jump VM (visualizer controller) | ClickHouse 10.6.8.5 | TCP 8123 | VNet peering | nsg-siem Allow-ClickHouse-Grafana; ClickHouse user trafficviz (read-only) |
| Edge A port1 (10.6.0.4) | Edge B port1 (10.6.0.5) | FGCP heartbeat and sync | snet-fgt-hasync | NSG default rules (VirtualNetwork) |
| Azure load balancers (168.63.129.16) | Edge A/B port2 | TCP 8008 | Health check | NSG default rule AllowAzureLoadBalancerInBound; FortiGate probe-response |
| Edge A/B port2 | Collector 10.6.8.4 (threat feeds) | TCP 80 | Hub VNet → SIEM VNet (peering) | nsg-siem Allow-Feeds-From-Edge |
| Collector 10.6.8.4 | spamhaus.org, blocklistproject.github.io | TCP 443 | UDR → active edge FortiGate (NAT) → &lt;EDGE_PIP&gt; | Edge policy 2 |
| Bastion | VMs | RDP 3389 / SSH 22 | Hub VNet and peerings | NSG rules (Bastion subnet 10.6.2.0/26) |
| Azure Portal | DC / branch FortiGates | Serial console | Azure platform (no network path) | Azure RBAC |
| VPN FortiGate, DC, branch | Each other (IPsec) | UDP 500/4500 | Internet | NSG rules of [section 13.2](13-phase-10-sdwan-ipsec.md#132-allow-ipsec-between-the-sites-network-security-groups) |
| Client VM | Edge FortiGate pair (FortiClient) | UDP 500/4500 | Internet → public load balancer → active edge port2 | NSG Allow-IPsec-From-Client |

---

<sub>[← Appendix A – Variables block](appendix-a-variables-block.md) · [Contents](README.md) · [Appendix C – FortiGate command cheat sheet →](appendix-c-fortigate-command-cheat-sheet.md)</sub>
