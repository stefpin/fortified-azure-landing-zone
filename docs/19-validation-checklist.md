<sub>[← 18. LZ Traffic Visualizer – live traffic view (setup and demo scenes)](18-traffic-visualizer.md) · [Contents](README.md) · [20. Troubleshooting →](20-troubleshooting.md)</sub>

# 19. Validation checklist

Run this checklist the day before and again one hour before the demo. Tick each line.

| ☐ | Check | How | Expected |
|---|---|---|---|
| ☐ | All VMs running | foreach ($rg in $rgHub,$rgMgmt,$rgApp1,$rgSiem,$rgSim,$rgClient) { az vm list -g $rg -d --query "[].{n:name,p:powerState}" -o table } | All VM running |
| ☐ | AKS running | az aks show -g $rgApp2 -n aks-lz-demo --query powerState.code -o tsv | Running |
| ☐ | 5 FortiGate licences | get system status (edge: active unit in the GUI CLI, passive unit with execute ha manage or its serial console; VPN: GUI CLI; DC/branch: serial console) | License Status: Valid |
| ☐ | Edge HA cluster | Active edge GUI › System › HA (or get system ha status) | Both members, in sync |
| ☐ | Edge load balancers | Cloud Shell: Get-LbHealth | Only the active unit Up |
| ☐ | FortiWeb trial | FortiWeb dashboard › System Information | Days left cover the demo date (first build: ends around 5–6 Dec 2026) |
| ☐ | FortiWeb traffic log | Client VM: http://&lt;EDGE_PIP&gt;, then FortiWeb › Log &amp; Report › Log Access › Traffic | The request with source &lt;CLIENT_PIP&gt; (needs the tlog step of [section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector)) |
| ☐ | App1 and App2 from the client VM | http://&lt;EDGE_PIP&gt; and http://&lt;EDGE_PIP&gt;:8080 | Both pages |
| ☐ | SQL injection blocked | Attack URL (S2) | Blocked + attack log |
| ☐ | East-west policy | S4 commands | Allowed one way, denied the other |
| ☐ | Egress and URL filter | S5 commands | Microsoft works, facebook.com blocked |
| ☐ | Threat feeds | Edge CLI: diagnose sys external-resource stats; S5 example.org and 1.0.0.1 tests | Both feeds loaded and used; both tests blocked |
| ☐ | Private endpoints | S6 commands on the jump VM | Private IPs, TCP tests succeed |
| ☐ | IPsec tunnels | get vpn ipsec tunnel summary on VPN, DC, branch | 3 / 3 / 2 tunnels up |
| ☐ | SD-WAN | DC: diagnose sys sdwan member | Both members up |
| ☐ | DC/branch to App1 | curl from both simulated servers | App1 page |
| ☐ | Branch to DC direct | Branch server: tracepath -n 172.16.11.10 ([section 17.8](17-demo-script.md#178-s8--branch-to-dc-directly-over-the-internet)) | Only 172.16.x hops, no 10.6.x hop |
| ☐ | FortiClient remote access | Connect LZ-Demo and open http://10.4.1.4 | Page loads |
| ☐ | Logs in ClickHouse | Queries in [section 11.8](11-phase-08-siem-clickhouse.md#118-check-that-logs-arrive) | Recent rows from all sources |
| ☐ | Azure log consumer | ClickHouse VM: systemctl is-active ehconsumer | active |
| ☐ | Grafana dashboard | http://10.6.8.4:3000 | Panels show data |
| ☐ | Policies enforced | Tests in [section 15.2](15-phase-12-governance.md#152-test-the-guardrails-scenario-s12) | Denied by policy |
| ☐ | Demo NSG rules | [Section 15.5](15-phase-12-governance.md#155-check-that-the-governance-automation-left-the-demo-rules-in-place) | All rules present |
| ☐ | Client IP unchanged | Client VM: https://ifconfig.me | Same as &lt;CLIENT_PIP&gt; in the NSG rules |
| ☐ | Azure Service Health | Azure Portal › Service Health › Planned maintenance | Nothing on the demo date (1 Dec 2026: App Service maintenance 7–21 Dec 2026) |
| ☐ | Windows restarts | Restart vm-lz-jump and vm-lz-client the day before | Visualizer shows 8 of 8 agents afterwards |
| ☐ | Setup wizards done | Log in once to http://10.6.0.68 and http://10.6.0.132 | No setup screens ([chapter 17](17-demo-script.md), Prepare 60 minutes before) |
| ☐ | Edge A active | http://10.6.0.68 hostname; Cloud Shell: Get-LbHealth | LZ-HUB-EDGE-A; 10.6.0.69 Up (if not: [section 17.10](17-demo-script.md#1710-s10--fortigate-ha-failover-across-availability-zones) step 8) |
| ☐ | FortiClient disconnected | Client VM: FortiClient tray icon | Not connected |
| ☐ | AKS idle | az aks show -g $rgApp2 -n aks-lz-demo --query provisioningState -o tsv | Succeeded (no upgrade running) |
| ☐ | Clocks | [Appendix H](appendix-h-clocks-and-time-zones.md) | You know which clock each screen shows (or they were switched to Jakarta time a day before) |
| ☐ | Serial consoles ready | Open the DC and branch FortiGate serial consoles and log in; don't scroll up | Prompt visible. The history above it contains build commands ([Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md)) – never show it |
| ☐ | Traffic visualizer agents and evidence | Cloud Shell: ./lz-trafficviz/Install-LZTrafficViz.ps1 -Steps check (or the page's Traffic agents list) | agents up: 8 of 8, firewall evidence: ok |
| ☐ | Visualizer scene S7 | Visualizer: button S7 · DC server → App1 (ping) for 30 seconds | 0 % loss, DC uplink ISP1, evidence from DC-FGT and HUB-VPN |
| ☐ | Visualizer tests stopped | Visualizer: Stop all, Clear finished | No running tests before the customer joins |

---

<sub>[← 18. LZ Traffic Visualizer – live traffic view (setup and demo scenes)](18-traffic-visualizer.md) · [Contents](README.md) · [20. Troubleshooting →](20-troubleshooting.md)</sub>
