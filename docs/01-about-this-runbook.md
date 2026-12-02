<sub>[← Start here](00-start-here.md) · [Contents](README.md) · [2. What you will build →](02-what-you-will-build.md)</sub>

# 1. About this runbook

## 1.1 Purpose

This runbook explains, step by step, how to build a **working demo** of the Azure Landing Zone that we proposed for **Contoso** using only **free Fortinet licences**. It replaces version 0.1, which needed pay-as-you-go or evaluation licences that the test subscription could not use.

The demo keeps the agreed architecture: a hub network in **Azure Indonesia Central** that all traffic must pass, a **FortiWeb** web application firewall (WAF), two application spokes (**App1** and **App2**), a **ClickHouse** SIEM, and a simulated on-premises **data centre (DC)** and **branch** that connect with **SD-WAN over the internet**. Every FortiGate runs on Fortinet's free permanent trial licence. That licence is small ([section 2.6](02-what-you-will-build.md#26-how-the-design-fits-the-free-licence)), so the hub splits the work: an **Active/Passive pair of edge FortiGates** for internet, web and spoke traffic, and a single **VPN FortiGate** for the tunnels to the DC and branch.

When you finish, you can show the customer, live, that:

- Internet users reach the web applications only through the **edge FortiGate** (firewall + IPS) and **FortiWeb** (WAF), and a SQL-injection attack is blocked.
- Traffic between spokes and to the internet passes the edge FortiGate: App2 may call App1 on HTTP, App1 may not call App2, servers reach the internet only through one known public IP, and threat feeds block known malicious sites and networks.
- The simulated DC connects to Azure over **two internet links** with SD-WAN and keeps working when one link fails.
- Branch-to-DC traffic goes directly over the internet and **not** through Azure.
- Remote staff connect with the free **FortiClient VPN** app and reach only the approved application (App1).
- Azure PaaS services (Azure SQL, Key Vault, App Service, API Management, Event Hubs) are reachable only through private endpoints or private IPs.
- Firewall, WAF and Azure platform logs land in ClickHouse and can be searched in Grafana.
- Azure Policy guardrails (allowed region, no public IPs on network cards, mandatory tags) are enforced.
- When the active edge FortiGate fails, the passive one in the other availability zone takes over and the Azure load balancers follow it (scenario S10).

> [!WARNING]
> One part of the Contoso design cannot be shown with free licences: **strong IPsec encryption**. The free licence allows only DES, a weak 56-bit cipher. Every tunnel in this demo uses DES, including remote access with FortiClient (S9, tested on 20 Nov 2026).
>
> **FortiGate HA** (S10) is shown with a pair of free-licence FortiGates. A pair of two free-licence FortiGates formed a cluster and failed over successfully in the first build (20–21 Nov 2026) and in the rehearsal of 1 Dec 2026 ([Appendix F](appendix-f-free-licence-test-results.md)). [Section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form) gives a tested fallback in case the cluster doesn't form.
>
> Tell the customer this at the start of the session and explain that full or evaluation licences remove every limit. Never send real data through these tunnels.

## 1.2 Who this runbook is for

This runbook is written for **beginners**. You do not need previous experience with FortiGate, FortiWeb, ClickHouse or Kubernetes. You need only:

- A computer with a modern web browser (Microsoft Edge or Google Chrome). You use it only to open the Azure Portal – every test runs on virtual machines in Azure.
- An Azure subscription where you can create resources (Owner or Contributor role).
- The ability to copy and paste text carefully.

- For the FortiGate activations: the owner of the **five FortiCloud accounts** (one free FortiGate licence each), who types their passwords.

Every technical word is explained the first time it is used, and again in the Glossary ([Appendix D](appendix-d-glossary.md)). If a step does not give the expected result, do not continue: check the **Troubleshooting** chapter ([chapter 20](20-troubleshooting.md)) first.

## 1.3 How to read the steps

Each task in this runbook uses the same building blocks. Learn them once and the rest of the document is easy to follow:

| **You will see** | **What it means** |
|---|---|
| **📍 Where** | Tells you exactly **where** to do the step: which tool, which menu, which tab and which field. Read it before you start the step. |
| **Numbered steps** | Do them **in order**. Bullet points under a step belong to that step. |
| **▶ caption + code block** | A block of commands or configuration. The caption above the block says where to paste it (for example "Azure Cloud Shell (PowerShell)" or "FortiGate CLI Console"). Click the **copy** icon at the top-right of the block to copy all of it, paste it and press **Enter**. Long lines scroll sideways on GitHub, but they are still **one line** when you copy them. |
| **✅ Check** | How to confirm that the step worked. Always do the check before moving on. |
| **NOTE / TIP / WARNING** | Extra explanation, a shortcut, or something that can break the demo or cost money. |
| **Bold text** | A button, menu, tab or field name exactly as it appears on screen, for example **Review + create**. |
| **Menu path with ›** | "A › B › C" means: click A, then click B, then click C. |
| **&lt;angle brackets&gt;** | A placeholder. Replace the whole thing (including &lt; and &gt;) with your own value, for example `<EDGE_PIP>` becomes `203.0.113.10`. |
| **# text in code** | A comment. PowerShell, Linux shells and YAML ignore everything after # on a line. You can paste comments; they do nothing. |

> [!TIP]
> Before you paste a block that contains &lt;placeholders&gt;, paste it into **Notepad** first, replace the placeholders, then copy it again from Notepad. This avoids most mistakes.

## 1.4 The places where you will work

The WHERE box of every step names one of these places:

| Name used in this runbook | What it is | How to open it |
|---|---|---|
| Azure Portal | The Azure website where you click through menus and forms. | Open https://portal.azure.com and sign in. |
| Azure Cloud Shell (PowerShell) | A command window inside the Azure Portal. The Azure CLI (az commands) is installed and signed in. Every az command in this runbook is written for Cloud Shell in PowerShell mode. | Azure Portal › &gt;_ icon in the top blue bar › PowerShell ([section 3.4](03-before-you-start.md#34-open-azure-cloud-shell-powershell)). |
| Serial console | A text console of a VM inside the Azure Portal. It works even when the VM has no network access. You use it to activate the free FortiGate licences, to build the edge FortiGate cluster, to configure the DC and branch FortiGates and to reach a passive edge FortiGate. | Azure Portal › Virtual machines › &lt;VM name&gt; › Help › Serial console ([section 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console)). |
| Jump VM | A small Windows VM inside the hub. Its browser opens the private management pages (FortiGate, FortiWeb, Grafana, ClickHouse). | Azure Portal › Virtual machines › vm-lz-jump › Connect › Connect via Bastion ([section 6.5](06-phase-03-fortigate-ha-bastion-jump.md#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui)). |
| FortiGate GUI | The web management page of a hub FortiGate, opened in Edge on the jump VM. The free licence offers no usable HTTPS cipher, so the hub FortiGates are managed over **http** from the jump VM only. | Jump VM › Edge › http://10.6.0.68 (the active edge FortiGate, through the internal load balancer) or http://10.6.0.132 (VPN FortiGate). |
| FortiGate CLI Console | The FortiGate command line inside the FortiGate GUI. | FortiGate GUI › &gt;_ icon at the top right. |
| FortiWeb GUI | The web management page of the FortiWeb WAF. | Jump VM › Edge › https://10.6.1.36:8443 |
| Client VM | A Windows 11 VM in Southeast Asia that plays the internet user and the remote worker. It replaces your laptop. | Azure Portal › Virtual machines › vm-lz-client › Connect › Connect via Bastion (Bastion Developer, [section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop)). |
| Linux shell (Bastion SSH) | A command window on a Linux VM in the hub or a spoke. | Azure Portal › Virtual machines › &lt;VM name&gt; › Connect › Connect via Bastion › user/password › Connect. |
| Simulated server shell | A command window on the simulated DC or branch server (they have no public IP). | Serial console of the DC or branch FortiGate › execute ssh azureuser@&lt;server IP&gt;. |
| Grafana | A dashboard web page on top of the SIEM data in ClickHouse. | Jump VM › Edge › http://10.6.8.4:3000 |
| ClickHouse play page | A simple web page that runs SQL queries against the SIEM database. | Jump VM › Edge › http://10.6.8.5:8123/play (user grafana) |
| LZ Traffic Visualizer | The live traffic view of [chapter 18](18-traffic-visualizer.md): it starts test traffic between the demo machines and draws the path with firewall evidence. | Jump VM › desktop icon LZ Traffic Visualizer (http://localhost:8090) |

## 1.5 What is simplified in the demo

The demo follows the production design, but the free licences force these differences. Always tell the customer about them:

| Area | Production design (proposed to Contoso) | Demo v0.7 (this runbook) |
|---|---|---|
| Hub FortiGate | 2 medium VMs (for example Standard_D4s_v7) Active/Passive behind Azure load balancers | An Active/Passive pair of 1-vCPU **edge FortiGates** in zones 1 and 2 behind an internal and a public Azure load balancer (internet, web publishing, spoke-to-spoke, remote users), plus a single **VPN FortiGate** for the tunnels to the DC and branch. The 1-vCPU size allows only two network cards, so each edge FortiGate uses port1 for the HA heartbeat and port2 for all traffic ("one-arm"). |
| FortiGate licence | Full licences | Free permanent trial: 1 vCPU, 2 GB, 3 interfaces, 3 firewall policies, 3 static routes, low encryption only, no FortiGuard updates ([section 2.6](02-what-you-will-build.md#26-how-the-design-fits-the-free-licence)) |
| IPsec encryption | AES-256 | DES (56-bit), the only cipher the free licence allows. Test data only. |
| Web filtering and threat intelligence | FortiGuard web categories, IP reputation and daily signature updates | Static URL list plus two threat feeds published by the collector VM (your own entries, Spamhaus DROP, Block List Project ransomware domains – [section 11.9](11-phase-08-siem-clickhouse.md#119-threat-feeds-for-the-edge-fortigates-s5)); IPS and application control with 2015 signatures |
| Routing to on-premises | BGP over the SD-WAN overlay | Static routes on unnumbered tunnels (the free licence keeps tunnel addresses only for the first tunnels after a restart, [Appendix F](appendix-f-free-licence-test-results.md)) |
| FortiWeb | HA cluster sized with Fortinet | 1 FortiWeb VM on its built-in 15-day trial |
| On-premises DC and branch | Real FortiGate appliances with real ISP links | FortiGate VMs in Azure Southeast Asia; the DC has 2 public IPs as "ISP links", the branch has 1 |
| Users | Real internet users and remote staff | A Windows 11 client VM in Southeast Asia that reaches the hub over the internet |
| Management access | FortiManager and jump hosts; dedicated HA management ports; no public management IPs | Hub FortiGates: GUI from the jump VM only (the passive edge FortiGate through the active one or its serial console). DC and branch: Azure serial console only. No management port is open to the internet. |
| AKS | 3+ system nodes plus user node pools | 1 system node pool with 2 nodes (the AKS minimum) |
| ClickHouse / web tier | Clustered ClickHouse and several web VMs across zones | 1 ClickHouse VM, 1 web VM |
| App2 publishing | Internet → FortiGate → FortiWeb → APIM (internal) → AKS/App Service | FortiWeb publishes the AKS app directly on port 8080; APIM and App Service are tested privately |
| DR | Workloads spread over 3 availability zones | The edge FortiGate pair spans zones 1 and 2; all other demo VMs are in zone 1 |
| Defender for Cloud | Plans as agreed with Contoso | In the test subscription, paid plans were enabled subscription-wide by its owner and also covered the demo VMs (cost in [chapter 21](21-cost-control.md)). Use whatever your subscription owner has enabled. |
| SIEM ingestion of Azure logs | As designed with Contoso (for example ClickHouse reading Event Hubs directly) | A small consumer service on the ClickHouse VM reads Event Hubs with the VM's managed identity: the test subscription forced Event Hubs local (key) authentication off, as many enterprise subscriptions do ([section 11.4](11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse)) |
| Traffic visibility | Monitoring tools chosen by Contoso | The LZ Traffic Visualizer ([chapter 18](18-traffic-visualizer.md)) – a demo tool, not a production component |

## 1.6 What changed since version 0.1

| Area | Version 0.1 | Version 0.7 |
|---|---|---|
| Fortinet licences | Pay-as-you-go images (blocked in the test subscription) or evaluation licences | BYOL images with free licences: 5 FortiGate permanent trials (FortiCloud accounts 1–5) and the FortiWeb 15-day trial |
| Hub | Fortinet Active-Passive-ELB-ILB template: 2 FortiGates with 4 network cards each, external and internal load balancers, management public IPs | Created with az commands: an edge pair (2 FortiGates with 2 network cards each – port1 heartbeat, port2 all traffic) behind an internal and a public load balancer, plus a single VPN FortiGate (1 network card); no management public IPs ([chapter 5](05-phase-02-hub-network.md)) |
| FortiGate HA | FGCP Active/Passive with dedicated heartbeat and management ports | FGCP Active/Passive with unicast heartbeat on port1; tested standby switch as fallback ([sections 6.2](06-phase-03-fortigate-ha-bastion-jump.md#62-edge-fortigate-pair--health-check-and-activepassive-cluster) and 6.8) |
| Next hops | All spokes: 0.0.0.0/0 → FortiGate internal load balancer 10.6.0.68 | 0.0.0.0/0 → edge internal load balancer 10.6.0.68 (same address) and 172.16.0.0/12 → VPN FortiGate 10.6.0.132 |
| Web publishing | VIP on the hub public IP; 2 FortiWebs behind lb-lz-fwb (10.6.1.40) | VIP on &lt;EDGE_PIP&gt; (public load balancer with floating IP); 1 FortiWeb at 10.6.1.36 |
| Internet egress filtering | FortiGuard web categories in the default web filter profile | Static URL list plus two threat feeds from the collector VM ([section 11.9](11-phase-08-siem-clickhouse.md#119-threat-feeds-for-the-edge-fortigates-s5)) |
| Site-to-site VPN | AES-256 tunnels with tunnel IPs and BGP | DES tunnels without IPs, static routes, SD-WAN on the DC ([chapter 13](13-phase-10-sdwan-ipsec.md)) |
| Simulated DC | New VM with 3 network cards | vm-lz-dc-fgt with a second network card for ISP 2; the DC LAN is routed through port1 ([chapter 12](12-phase-09-simulated-dc-and-branch.md)) |
| Your laptop | Internet user, remote worker and FortiGate admin PC | Replaced by the client VM in Southeast Asia ([section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop)); the laptop only opens the Azure Portal |
| Management | FortiGate GUIs from your laptop's public IP | Jump VM and serial console only – governance automations in many enterprise subscriptions delete internet management rules |
| FortiCloud logins | Not covered | Serial-console activation and a tested clean-up procedure that removes the login from the console history ([sections 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console) and 5.6) |
| Remote access (S9) | FortiClient with strong encryption on licensed FortiGates | Free FortiClient VPN app (7.4.3 tested) over IPsec with DES, pre-shared key plus user login, split tunnel to Azure only ([chapter 14](14-phase-11-forticlient.md)) |
| Scenarios | 12 of 12 | 11 fully (S7, S8 and S9 with DES; S10 with a free-licence pair), S5 partly ([section 2.7](02-what-you-will-build.md#27-demo-scenarios-you-will-be-able-to-show)) |
| Live traffic view | Not available | LZ Traffic Visualizer: one-click tests between the demo machines with a live map and firewall evidence ([chapter 18](18-traffic-visualizer.md)) |
| Hub FortiGate management | HTTPS GUI | HTTP GUI from the jump VM only (the free licence offers no usable HTTPS cipher); admin login limited to the jump subnet ([section 6.5](06-phase-03-fortigate-ha-bastion-jump.md#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui)) |
| SIEM: Azure platform logs | ClickHouse Kafka engine with an Event Hubs connection string | Python consumer on the ClickHouse VM with the VM's managed identity – Event Hubs local authentication was forced off in the test subscription ([section 11.4](11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse)) |
| FortiGate size | Standard_D2s_v7 | Standard_F1als_v7 (x64) or, when it has no capacity, Standard_D1pls_v7 with the ARM64 image – the first build of 21 Nov 2026 runs the three hub FortiGates on D1pls_v7 ([section 3.6](03-before-you-start.md#36-check-that-the-1-vcpu-fortigate-size-can-be-created)) |
| Cost | ≈ US$ 830 for 2 weeks 24x7 plus Fortinet fees after the trial | ≈ US$ 915 for 2 weeks 24x7 including Defender for Cloud; no Fortinet fees; the visualizer adds nothing ([chapter 21](21-cost-control.md)) |
| Demo script | Short steps with placeholders | Step by step with the values of the first build, expected results, IF NOT boxes, a preparation checklist, a reset after the session and the known quirks ([chapter 17](17-demo-script.md), Appendices G–J) |

## 1.7 Safety rules for this demo

- Create everything only inside the seven resource groups whose names start with **rg-lz-demo-**. The subscription contains other people's demos – never change or delete resources outside these groups.
- Never open a management port (SSH 22, HTTPS 443, RDP 3389) to the internet. Many enterprise subscriptions run a governance automation that deletes such rules – in the test subscription one did so within an hour. Use the jump VM, Bastion and the serial console instead.
- Type FortiCloud passwords only into a serial console, and run the clean-up in [section 5.6](05-phase-02-hub-network.md#56-remove-the-forticloud-login-from-the-serial-console) after every activation. Anyone with Contributor access to the subscription can read a serial console.
- Never use real personal data, real Contoso passwords or other sensitive data: the site-to-site tunnels use DES.
- Record every password in **ENVIRONMENT.txt** – a private text file that you create yourself and never share or commit to Git – or in a password manager.
- If your subscription has a cost-governance automation that stops VMs, add the exemption tag it expects to $tags ([section 3.7](03-before-you-start.md#37-the-variables-block)) so that it leaves the demo running.
- Assign Azure Policy only at resource-group scope ([chapter 15](15-phase-12-governance.md)). Do not change Microsoft Defender plans.
- Stop the VMs when you are not demoing ([chapter 21](21-cost-control.md)). Before deleting the demo, read the FortiCloud warning in [chapter 22](22-clean-up.md).

## 1.8 What changed in version 0.7

Version 0.7 makes the demo script usable for someone who runs the demo for the first time. Every change comes from the rehearsal and the read-only regression test of 1 December 2026 on the first build (20–22 Nov 2026).

| Area | Change in version 0.7 | Found on 1 Dec 2026 |
|---|---|---|
| Demo script ([chapter 17](17-demo-script.md)) | Every scenario now says where to work, what to type or click, what you should see – with the values of the first build – and what to do if it is different (new **IF NOT** box). New preparation checklist (the day before, 60 and 15 minutes before), a read-once section about log screens, times and time-outs, and [section 17.13](17-demo-script.md#1713-after-the-session) After the session. | Questions about logins, URLs and log filters during the rehearsal |
| Real values | [Appendix G](appendix-g-demo-values-first-build.md) lists the values of the first build (public IPs and the name suffix appear as placeholders): private addresses, URLs, user names and the ENVIRONMENT.txt label of every password (never the password itself), plus a pre-filled variables block. | &lt;suffix&gt; and other placeholders in [chapter 17](17-demo-script.md) |
| FortiWeb traffic log (S1) | FortiWeb 7.0 and later log traffic only for server policies with **tlog** enabled, in addition to the global switch. [Section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector) now enables it on pol-app1 and pol-app2 (CLI or GUI), and its note about the GUI is corrected. | Log Access › Traffic stayed empty; the SIEM had no FortiWeb traffic rows |
| FortiWeb policy names | The blocks and GUI steps use **pol-app1** and **pol-app2** – the names in the first build (version 0.6 said sp-app1 and sp-app2). | Names on screen didn't match the runbook |
| Clocks | New [Appendix H](appendix-h-clocks-and-time-zones.md): the time zone of every component, how to switch the Fortinet devices and the Windows VMs to Jakarta time, the risks and how to avoid them. Optional steps in [sections 6.1](06-phase-03-fortigate-ha-bastion-jump.md#61-prepare-every-fortigate-delete-unused-default-interfaces) and 9.2. | Fortinet logs showed US/Pacific time, 15 hours behind WIB |
| Log screens (S4, S5, S9, S10) | Exact filters and FortiOS 7.6 menu paths (Security Profiles › Web Filter, IPsec monitor, System Events › Logs), and what values such as Policy ID 0, server-rst or the denied DNS lookups of VPN users mean. | Rehearsal questions |
| S6 private PaaS | Correct description of public access (Event Hubs: selected networks with default deny; API Management: internal mode), real names and expected results, and the exact visualizer custom test (10.4.2.5, TCP 1433) with its known wrong "Expected: blocked" line. | Rehearsal question; regression test |
| S8 branch to DC | **tracepath** or **mtr** instead of traceroute, which Ubuntu 24.04 doesn't include; expected output. | "Command 'traceroute' not found" |
| S9 FortiClient | Where the password is (ENVIRONMENT.txt label), how to show the user in the IPsec monitor and which buttons not to click. | Rehearsal question |
| S10 HA failover | How to make edge A active again (reset-uptime on B, which is then the active unit), checks before and after, timings measured on 1 Dec 2026, and why A's log memory is empty afterwards. | Rehearsal question |
| Checklist, troubleshooting, appendices | [Chapter 19](19-validation-checklist.md): new checks (FortiWeb trial and traffic log, Azure Service Health, Windows restarts, setup wizards, edge A active, FortiClient disconnected, AKS upgrades, clocks); the console-history check is replaced. [Chapter 20](20-troubleshooting.md): new rows. [Appendix C](appendix-c-fortigate-command-cheat-sheet.md): more commands. [Appendix D](appendix-d-glossary.md): new terms. New Appendices I (reset after the session) and J (known quirks). | Regression test |
| Governance ([chapter 15](15-phase-12-governance.md)) | The check after the policy block now expects **14** assignments (5 + 5 + 4), and a note explains a patch setting that governance automations may change. | Regression test |

> [!NOTE]
> The first build was tested end to end in November 2026 and regression-tested on 1 Dec 2026 ([Appendix F](appendix-f-free-licence-test-results.md)). [Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md) lists the quirks found and how to handle them.

---

<sub>[← Start here](00-start-here.md) · [Contents](README.md) · [2. What you will build →](02-what-you-will-build.md)</sub>
