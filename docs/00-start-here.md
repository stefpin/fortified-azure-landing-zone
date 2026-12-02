<sub>[← Back to the README](../README.md) · [Contents](README.md) · [Chapter 1 – About this runbook →](01-about-this-runbook.md)</sub>

# Start here – a beginner's guide

Welcome! This page is for you if you are new to Azure, to Fortinet, or to both. It explains, in simple words, what you
are going to build, what you need, the words you will meet and how to read the runbook. Read it once from top to
bottom before you start. It takes about 15 minutes.

## What you are going to build, in plain words

Imagine a **city with one security gate**:

- The **hub** is the gate. Every car (network packet) that enters the city, leaves it or drives between districts must
  pass the gate's guards: two **FortiGate firewalls** working as a team. One is on duty (**active**) and one waits next
  to it in another building (**passive**, in another Azure *availability zone*). If the guard on duty collapses, the
  other takes over within seconds.
- Behind the gate, a **FortiWeb** web application firewall checks every web request for attacks, such as an attempt to
  steal data from a database with a "SQL injection".
- The **spokes** are the districts: one for a classic web server with a database (App1), one for containers on
  Kubernetes (App2) and one for the security log system (SIEM).
- Far away, a simulated **data centre** and a **branch office** connect to the city through **encrypted tunnels**
  over the internet (SD-WAN). The data centre has two internet providers, so it stays connected when one fails.
- A **Windows 11 client VM** plays two roles: an internet user who visits the web apps, and an employee who works from
  home with **FortiClient**.
- Everything that happens is written to a **SIEM** (a security log database) and can be watched live on a map with the
  **Traffic Visualizer**.

<p align="center"><img src="images/architecture.png" alt="Architecture of the demo environment" width="100%"></p>

## What you need before you begin

| You need | Why | Details |
|---|---|---|
| An **Azure subscription** where you are **Owner** (or Contributor + User Access Administrator) | To create all resources and give AKS permission on its network | Use a demo or sandbox subscription, **never production**. [Section 3.1](03-before-you-start.md) |
| **vCPU quota** | Azure limits how many processor cores you may run | About 23 vCPUs in the main region and 8 in the second region. [Section 3.5](03-before-you-start.md) checks it with one command |
| **Five FortiCloud accounts** | Each free FortiGate licence (Fortinet's "permanent trial") needs its own FortiCloud account, and there are five FortiGates | Accounts are free at [support.fortinet.com](https://support.fortinet.com). An activation **cannot be undone**. [Section 3.3](03-before-you-start.md) |
| A **Windows 11 licence** for the client VM | Running Windows 11 in Azure needs an eligible licence | For example Microsoft 365 E3/E5 or Windows E3/E5. [Section 3.1](03-before-you-start.md) |
| A **computer with a web browser** | Everything is done in the Azure Portal and Azure Cloud Shell | Microsoft Edge or Google Chrome. You don't install anything |
| A **budget** | The demo uses about 13 VMs, AKS and several PaaS services | Roughly US$ 480 for two weeks if you stop it outside demo hours. [Chapter 21](21-cost-control.md) |
| **Time** | – | Plan **2 to 3 working days** for your first build |

> [!NOTE]
> The runbook uses the Azure regions **Indonesia Central** (the landing zone) and **Southeast Asia** (the simulated
> data centre, branch and client). You can use other regions: choose a main region **with availability zones**, then
> check the VM sizes with [section 3.6](03-before-you-start.md) before you build.

## Words you will meet

| Word | What it means here |
|---|---|
| **Azure Portal** | The Azure website ([portal.azure.com](https://portal.azure.com)) where you click through menus |
| **Azure Cloud Shell** | A command window that opens inside the Azure Portal (the **>_** icon). You paste the runbook's PowerShell blocks here |
| **Subscription / resource group** | The billing container in Azure / a folder inside it that holds related resources. The demo uses seven resource groups |
| **Region / availability zone** | A region is a group of Azure data centres in one area (for example Indonesia Central). A zone is a separate building inside a region with its own power and cooling |
| **Virtual network (VNet) / subnet** | Your private network in Azure / a smaller part of it |
| **Hub-and-spoke** | One central VNet (the hub, with the firewalls) connected to several application VNets (the spokes). Spokes talk to each other only through the hub |
| **Peering** | The connection between two VNets |
| **Route table (UDR)** | A rule that says "send this traffic to that next hop". Here it sends all spoke traffic to the firewalls |
| **Network security group (NSG)** | A simple allow/deny list on a subnet or network card |
| **Load balancer** | An Azure service that spreads or steers traffic. Here it always sends traffic to the **active** FortiGate |
| **Public IP / private IP** | An address reachable from the internet / an address that works only inside your networks |
| **Private endpoint / private DNS** | Gives a PaaS service (for example Azure SQL) a private IP in your VNet, and makes its name resolve to that private IP |
| **Azure Bastion** | Opens a remote desktop or SSH session to a VM in your browser, without exposing the VM to the internet |
| **Jump VM** | A Windows VM inside the hub. You use its browser to open the firewall consoles, Grafana and the Traffic Visualizer |
| **Serial console** | A text console to a VM that works even without any network. You use it to set up the FortiGates |
| **FortiGate** | Fortinet's firewall: it allows or blocks traffic, checks it for attacks (IPS), filters websites and builds VPN tunnels |
| **HA (Active/Passive)** | High availability: two FortiGates share one configuration; one works, the other takes over if it fails |
| **FortiWeb (WAF)** | Fortinet's web application firewall: it protects web apps against attacks such as SQL injection |
| **VIP** | "Virtual IP": a FortiGate rule that forwards traffic arriving on a public address to a server inside |
| **IPsec / SD-WAN** | IPsec builds encrypted tunnels over the internet. SD-WAN chooses the best tunnel and moves traffic when a link fails |
| **FortiClient** | Fortinet's VPN app for laptops; here it runs on the client VM |
| **AKS** | Azure Kubernetes Service: runs containers (App2) |
| **App Service / API Management (APIM)** | Azure's web-app hosting / Azure's API gateway |
| **SIEM** | Security information and event management: a database that collects security logs so you can search them |
| **ClickHouse / Grafana / Vector** | The SIEM database / the dashboard tool / the program that receives the firewall logs and writes them into ClickHouse |
| **Azure Policy** | Rules that Azure enforces automatically, for example "only this region is allowed" |

[Appendix D](appendix-d-glossary.md) has the full glossary.

## How to read the runbook

Every chapter is one phase of the build, split into small numbered steps. Coloured boxes tell you what to do:

| Box | Meaning |
|---|---|
| **📍 Where** | **Where** to work: which website, VM, console or window |
| **✅ Check** | What you **should see** now. Don't continue until it matches |
| **💡 Why** | The reason for the step. Optional, but it helps you learn |
| **NOTE** / **TIP** / **WARNING** | Background / a shortcut or good habit / something that can go wrong or cost money |
| **🎤 What to say** | (Demo script) A sentence you can say to your audience |
| **🎯 Expected result** | (Demo script) What the audience should see |
| **🛠️ If not** | (Demo script) What to do if it doesn't work |

A line that starts with **▶** sits above every code block and tells you **where to paste it**, for example
"Azure Cloud Shell (PowerShell)" or "FortiGate serial console – edge A".

> [!TIP]
> **Copying code on GitHub:** move the mouse over a code block and click the **copy** icon at its top-right corner.
> Then paste it into the window named on the ▶ line, press **Enter**, and **wait until the prompt comes back** before
> you paste the next block.

**Placeholders.** Anything in angle brackets, such as `<EDGE_PIP>` or `<Strong-Password-1>`, is a value you
choose or write down during the build. Replace the whole placeholder, **including the `<` and `>`**.

**Your private notebook.** Create a text file called `ENVIRONMENT.txt` in a private folder on your computer (or use a
password manager). Every time the runbook says "write it into ENVIRONMENT.txt", do it. Never share this file and never
commit it to Git.

**The variables block.** [Section 3.7](03-before-you-start.md) gives a block of variables, such as the region, the
resource group names and the passwords. Paste it **at the start of every Cloud Shell session**. Cloud Shell forgets
everything after about 20 minutes without activity.

## The places where you type

| Place | How you open it | What it looks like |
|---|---|---|
| **Azure Cloud Shell** (PowerShell) | Azure Portal › **>_** icon in the top bar | A prompt such as `PS /home/yourname>` |
| **FortiGate serial console** | Azure Portal › Virtual machines › the FortiGate VM › **Help › Serial console** | A prompt such as `LZ-HUB-EDGE-A #` |
| **Jump VM** (Windows) | Azure Portal › Virtual machines › vm-lz-jump › **Connect › Bastion** | A Windows desktop inside the hub. Its Edge browser opens the FortiGate and FortiWeb consoles, Grafana and the Traffic Visualizer |
| **FortiGate CLI Console** | Jump VM › Edge › FortiGate web page › **>_** icon | The same commands as the serial console, in a browser window |
| **Linux shell of a VM** | Bastion SSH, or `execute ssh` from a FortiGate (simulated sites) | A prompt such as `azureuser@vm-lz-app1-web:~$` |
| **Client VM** (Windows 11) | Azure Portal › vm-lz-client › Connect › Bastion | The "internet user" and the remote worker with FortiClient |

## Your build plan

| Step | Chapters | What you have at the end |
|---|---|---|
| Prepare | [3](03-before-you-start.md) | Quota and VM sizes checked, Cloud Shell ready, variables block filled in |
| Foundation | [4](04-phase-01-foundation.md) | Resource groups, Fortinet image terms, the client VM |
| Hub and firewalls | [5](05-phase-02-hub-network.md), [6](06-phase-03-fortigate-ha-bastion-jump.md) | Hub network, load balancers, the three licensed hub FortiGates with the HA pair, Bastion and the jump VM (the DC and branch FortiGates follow in chapter 12) |
| Applications | [7](07-phase-04-spokes-peering-dns.md), [8](08-phase-05-app1-sql-keyvault.md), [9](09-phase-06-fortiweb-waf.md), [10](10-phase-07-app2-aks-appservice-apim.md) | Spokes, App1 with SQL and Key Vault, FortiWeb publishing, App2 on AKS, App Service and APIM |
| Visibility | [11](11-phase-08-siem-clickhouse.md) | The SIEM with ClickHouse, Vector, Grafana and the threat feeds |
| Hybrid | [12](12-phase-09-simulated-dc-and-branch.md), [13](13-phase-10-sdwan-ipsec.md), [14](14-phase-11-forticlient.md) | Simulated DC and branch, SD-WAN tunnels, FortiClient remote access |
| Governance | [15](15-phase-12-governance.md) | Azure Policy guardrails and the security baseline |
| Optional | [16](16-phase-13-fortimanager-optional.md), [18](18-traffic-visualizer.md) | FortiManager; the Traffic Visualizer (strongly recommended for demos) |
| Validate | [19](19-validation-checklist.md) | Every scenario checked |
| Demo | [17](17-demo-script.md), [18.8](18-traffic-visualizer.md) | A rehearsed, step-by-step customer demo |
| Clean up | [22](22-clean-up.md) | Everything deleted, so no more cost |

## Safety rules (read them twice)

1. **Use a demo subscription**, never a production one.
2. **Never use real or personal data.** The free licence allows only DES encryption in the tunnels.
3. **Never open management ports** (SSH 22, RDP 3389, HTTPS 443) to the internet. The runbook never needs it.
4. **Keep secrets private.** Passwords, keys and your `ENVIRONMENT.txt` never go into Git, email or chat.
5. **FortiCloud activations can't be undone.** Type FortiCloud passwords only into a serial console and run the
   clean-up of [section 5.6](05-phase-02-hub-network.md) after each activation.
6. **FortiWeb's trial lasts 15 days from its first boot.** Create it close to your demo date.
7. **Stop what you don't use, and delete everything when you're done** ([chapter 21](21-cost-control.md),
   [chapter 22](22-clean-up.md)).

## When something doesn't work

- Every **✅ Check** tells you what you should see. If you see something else, **stop** and fix it before you
  continue: later steps depend on earlier ones.
- [Chapter 20 – Troubleshooting](20-troubleshooting.md) lists symptoms, causes and fixes.
- [Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md) lists known quirks of the tested build, and
  [Appendix F](appendix-f-free-licence-test-results.md) shows what the free licences can and cannot do.
- If Cloud Shell says a variable is empty, paste the variables block ([section 3.7](03-before-you-start.md)) again.

## Getting the files

- **Read online:** just click through the chapters on GitHub.
- **Download everything:** on the repository's main page click **Code › Download ZIP**.
- **In Azure Cloud Shell** (for example for the Traffic Visualizer installer):

  ```powershell
  git clone https://github.com/stefpin/fortified-azure-landing-zone.git
  ./fortified-azure-landing-zone/trafficviz/Install-LZTrafficViz.ps1 -Steps check
  ```

Ready? Continue with **[Chapter 1 – About this runbook](01-about-this-runbook.md)**.

---

<sub>[← Back to the README](../README.md) · [Contents](README.md) · [Chapter 1 – About this runbook →](01-about-this-runbook.md)</sub>
