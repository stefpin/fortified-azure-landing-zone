<sub>[← Back to the README](../README.md)</sub>

# Contents

New here? Read **[Start here – a beginner's guide](00-start-here.md)** first.

## Understand

| # | Chapter | What you'll find |
|---|---|---|
| 1 | [About this runbook](01-about-this-runbook.md) | Purpose, who it is for, how to read it, what is simplified in the demo and what changed between versions |
| 2 | [What you will build](02-what-you-will-build.md) | The architecture in simple words, every component, addresses, traffic flows and the 12 scenarios |
| 3 | [Before you start](03-before-you-start.md) | Quota, VM sizes, Cloud Shell, the variables block and the values you collect |

## Build – phases 1 to 13

| # | Chapter | What you'll find |
|---|---|---|
| 4 | [Phase 1 – Foundation](04-phase-01-foundation.md) | Resource groups, resource providers, Fortinet image terms, Log Analytics and the client VM |
| 5 | [Phase 2 – Hub network, load balancers and the hub FortiGates](05-phase-02-hub-network.md) | Hub VNet, NSGs, route tables, the two edge load balancers and the hub FortiGates with their free licences |
| 6 | [Phase 3 – FortiGate base configuration, HA cluster, Bastion and jump VM](06-phase-03-fortigate-ha-bastion-jump.md) | FortiGate base settings, the Active/Passive HA cluster across zones, policies, VIPs, Bastion and the jump VM |
| 7 | [Phase 4 – Spoke networks, peering and private DNS](07-phase-04-spokes-peering-dns.md) | App1, App2 and SIEM spokes, VNet peering, route tables and private DNS zones |
| 8 | [Phase 5 – App1: web server, Azure SQL and Key Vault](08-phase-05-app1-sql-keyvault.md) | The App1 web server, Azure SQL and Key Vault with private endpoints |
| 9 | [Phase 6 – FortiWeb WAF and publishing App1](09-phase-06-fortiweb-waf.md) | FortiWeb WAF: licence, server policies and publishing App1 |
| 10 | [Phase 7 – App2: AKS, App Service and API Management](10-phase-07-app2-aks-appservice-apim.md) | Private AKS with App2, App Service with a private endpoint, internal API Management |
| 11 | [Phase 8 – SIEM with ClickHouse](11-phase-08-siem-clickhouse.md) | Event Hubs, ClickHouse, Vector, Grafana, Fortinet log forwarding and the threat feeds |
| 12 | [Phase 9 – Simulated on-premises data centre and branch](12-phase-09-simulated-dc-and-branch.md) | The simulated data centre (two ISP links) and branch, each with a FortiGate and a server |
| 13 | [Phase 10 – SD-WAN, IPsec and static routes](13-phase-10-sdwan-ipsec.md) | IPsec tunnels, SD-WAN with ISP failover, the direct branch–DC tunnel and static routes |
| 14 | [Phase 11 – Remote users with FortiClient](14-phase-11-forticlient.md) | Remote access with the free FortiClient VPN app |
| 15 | [Phase 12 – Governance and security baseline](15-phase-12-governance.md) | Azure Policy guardrails, Defender for Cloud and the NSG check |
| 16 | [Phase 13 (optional) – FortiManager](16-phase-13-fortimanager-optional.md) | Optional: FortiManager on its free trial |

## Demo

| # | Chapter | What you'll find |
|---|---|---|
| 17 | [Running the demo (script)](17-demo-script.md) | The demo script: what to say, where to click and what to expect, scenario by scenario |
| 18 | [LZ Traffic Visualizer – live traffic view (setup and demo scenes)](18-traffic-visualizer.md) | Install and use the Traffic Visualizer, with one demo scene per scenario |

## Operate

| # | Chapter | What you'll find |
|---|---|---|
| 19 | [Validation checklist](19-validation-checklist.md) | A checklist to run before every demo |
| 20 | [Troubleshooting](20-troubleshooting.md) | Symptoms, causes and fixes |
| 21 | [Cost control](21-cost-control.md) | Cost estimate and stop/start scripts |
| 22 | [Clean-up (delete the demo)](22-clean-up.md) | Delete everything when you are done |

## Appendices

| | Appendix | What you'll find |
|---|---|---|
| A | [Variables block](appendix-a-variables-block.md) | The variables block for Cloud Shell |
| B | [Traffic and port matrix](appendix-b-traffic-and-port-matrix.md) | Every traffic flow and port, and who allows it |
| C | [FortiGate command cheat sheet](appendix-c-fortigate-command-cheat-sheet.md) | FortiGate commands used in the runbook |
| D | [Glossary](appendix-d-glossary.md) | Glossary |
| E | [References](appendix-e-references.md) | Links to official documentation |
| F | [Free-licence test results](appendix-f-free-licence-test-results.md) | What the free licences can and cannot do (tested) |
| G | [Demo values (first build)](appendix-g-demo-values-first-build.md) | The values of the tested first build |
| H | [Clocks and time zones](appendix-h-clocks-and-time-zones.md) | Clocks and time zones of every component |
| I | [Reset after the session](appendix-i-reset-after-the-session.md) | Reset the demo after a session |
| J | [Known quirks and open items (1 Dec 2026)](appendix-j-known-quirks-and-open-items-1-dec-2026.md) | Known quirks and open items |
