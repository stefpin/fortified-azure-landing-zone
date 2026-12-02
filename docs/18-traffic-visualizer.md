<sub>[← 17. Running the demo (script)](17-demo-script.md) · [Contents](README.md) · [19. Validation checklist →](19-validation-checklist.md)</sub>

# 18. LZ Traffic Visualizer – live traffic view (setup and demo scenes)

The **LZ Traffic Visualizer** is a small web application for this demo. With one click it sends test traffic – ping, TCP or web (HTTP) requests – from one demo machine to another, for example from the simulated data centre to App1 in Azure. While the test runs, it draws the path on a map of the landing zone, shows every test packet as a moving dot and proves each step with the real FortiGate and FortiWeb log lines from the SIEM. Customers see in real time that traffic really goes where the design says – and that forbidden traffic stops at the firewall.

This chapter explains how the visualizer works (18.1), how to install it (18.2 to 18.4), how to open and read it (18.5 to 18.7) and how to use it in the customer session (18.8, one scene per demo scenario). [Sections 18.9](#189-after-the-demo-restarts-and-the-nightly-shutdown) and 18.10 cover restarts, limits and switching it off.

<p align="center"><img src="images/fig4-tour.png" alt="Figure 4 – The LZ Traffic Visualizer on the jump VM during scenario S7 (the numbers are explained in section 18.6)" width="826"></p>

<p align="center"><em>Figure 4 – The LZ Traffic Visualizer on the jump VM during scenario S7 (the numbers are explained in [section 18.6](#186-a-tour-of-the-screen))</em></p>

## 18.1 What the visualizer is and how it works

The visualizer has three parts. You don't need to understand the program code – the installer in [section 18.3](#183-install-the-agents-and-the-controller-from-azure-cloud-shell) sets everything up.

| Part | Where it runs | What it does |
|---|---|---|
| **Traffic agent** (tvagent.py) | 8 places: DC server 172.16.11.10, branch server 172.16.21.10, App1 web VM 10.4.1.4, a small container (pod) in AKS next to App2 (reached at 10.5.3.251), SIEM collector 10.6.8.4, ClickHouse VM 10.6.8.5, jump VM and client VM | Sends the test traffic on request: **ping** (ICMP echo), **TCP connect** (opens a connection to a port) or **HTTP(S) GET** (loads a web page). It listens on TCP port 7799 and accepts only requests that are signed with the shared agent key. |
| **Controller and web page** (tvcontroller.py, ui/index.html) | Jump VM only, at http://localhost:8090 | Starts the tests on the agents, collects the results, works out the path through the landing zone, reads the firewall logs and sends everything live to the web page. |
| **Firewall evidence** | ClickHouse (the SIEM of [chapter 11](11-phase-08-siem-clickhouse.md)) and the FortiGates | The FortiGates and FortiWeb send their logs to the SIEM ([section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector)). The controller reads the newest lines every second with a read-only ClickHouse user (**trafficviz**) and shows which device and policy allowed or blocked each test. |

What happens when you start a test:

1. You click a scenario button, for example **S7 · DC server → App1 (ping)**.
2. The controller asks the agent on the DC server to ping 10.4.1.4 once per second for 5 minutes.
3. The agent reports every answer (or the missing answer) back to the controller.
4. The controller knows the address plan and the live state of the network – which edge FortiGate is active and which internet link the DC uses. It draws the path and moves a dot along it for every ping.
5. Every second it reads new FortiGate and FortiWeb log lines from ClickHouse. When a line matches the test (same addresses and port), it shows it as **evidence**, for example "DC FortiGate: ✓ policy 1 → to-hub-isp1".

> **💡 Why:** The controller runs on the jump VM because the hub network is connected directly (VNet peering) to every spoke. Its own control traffic therefore needs no extra FortiGate policy – the free licence allows only 3 policies per FortiGate. It reaches the DC and branch agents through the existing VPN tunnels, and the client VM agent through the edge FortiGate's internet exit.
>
> The test traffic itself follows the normal routes of the landing zone, so it passes the same FortiGates, FortiWeb and network security groups as real traffic.

> [!NOTE]
> Safety: the agents only test private addresses, the demo's own public IPs and a short list of harmless test web sites (www.microsoft.com, facebook.com, example.org, 1.0.0.1 and a few others). A test stops by itself after at most 15 minutes, and each agent runs at most 8 tests at a time.
>
> The web page is reachable only on the jump VM itself (address localhost). Nobody on the internet can open it. Never open TCP 7799 or 8090 to the internet.

## 18.2 Before you start

| ☐ | What must be ready | How to check |
|---|---|---|
| ☐ | [Chapters 4](04-phase-01-foundation.md) to 15 are finished and work | Run the validation checklist ([chapter 19](19-validation-checklist.md)). At least: the IPsec tunnels are up, App1 and App2 load from the client VM, and ClickHouse receives logs ([section 11.8](11-phase-08-siem-clickhouse.md#118-check-that-logs-arrive)). |
| ☐ | The SIEM was built with [chapter 11](11-phase-08-siem-clickhouse.md) of version 0.6 or later | The table siem.fortinet_logs has the columns ts and fields. The installer checks it for you (step [2/6] prints 2). |
| ☐ | All 7 VMs with an agent and the AKS cluster are running | Azure Portal › Virtual machines: vm-lz-dc-srv, vm-lz-br-srv, vm-lz-app1-web, vm-lz-collector, vm-lz-clickhouse, vm-lz-jump and vm-lz-client show **Running**; Kubernetes services › aks-lz-demo shows **Running**. If not, start them with [section 21.3](21-cost-control.md#213-start-everything-before-the-next-demo). |
| ☐ | The installation package | The file **LZ-TrafficVisualizer.zip** – zip the [trafficviz](../trafficviz) folder of this repository as described in its README. Keep it on the computer where you open the Azure Portal. |
| ☐ | Time | About 30 minutes: 10 for the installer, 15 for the FortiGates, 5 to check. |

## 18.3 Install the agents and the controller from Azure Cloud Shell

One script installs everything: the network rules, the read-only SIEM user, the 8 agents and the controller. It uses only Azure commands (az) that you are allowed to run, and it changes only resources in the **rg-lz-demo-**\* resource groups. You can run it again at any time – it simply writes the same settings again.

> **📍 Where:** Azure Portal › &gt;_ (Cloud Shell) in the top blue bar › PowerShell

1. Open https://portal.azure.com in your browser and sign in.
2. Click the **&gt;_** icon in the blue bar at the top of the page. The Cloud Shell window opens at the bottom. If it asks **Bash or PowerShell**, choose **PowerShell**. If it asks about storage, see the NOTE below the steps.
3. Check the shell type at the top left of the Cloud Shell window: it must say **PowerShell**. If it says Bash, click **Switch to PowerShell** in the Cloud Shell toolbar.
4. Check that Cloud Shell uses the demo subscription. Type the command below and press **Enter**:
   - `az account show --query name -o tsv`
   - It must print the name of the demo subscription. If it prints another name, type `az account set --subscription "<demo subscription name or ID>"` and press Enter.
5. Upload the package: in the Cloud Shell toolbar click **Manage files › Upload**. In the file window select **LZ-TrafficVisualizer.zip** and click **Open**. Wait until the message at the bottom right says the upload is complete. (You can also drag the file into the Cloud Shell window.) The file lands in your home folder.
6. Unpack it. Type (or paste with **Ctrl+V**) these two commands, pressing **Enter** after each:
   - `Expand-Archive ./LZ-TrafficVisualizer.zip -DestinationPath ./lz-trafficviz -Force`
   - `Get-ChildItem ./lz-trafficviz`
   - The list shows Install-LZTrafficViz.ps1, README.md, tvagent.py, tvagent-aks.yaml, tvcontroller.py and the folder ui.
7. Start the installer:
   - `./lz-trafficviz/Install-LZTrafficViz.ps1`
8. Wait 5 to 8 minutes. The script prints its progress as **[1/6]** to **[6/6]**. Don't close the browser tab and don't press Ctrl+C while it runs. Cloud Shell closes after 20 minutes without input, which is longer than the installer needs.
9. At the end the script prints two **secrets** in yellow. Select each value with the mouse, press **Ctrl+C** (with text selected this copies; without a selection Ctrl+C would stop a running command) and paste it into ENVIRONMENT.txt on the lines **Traffic agent HMAC key** and **ClickHouse trafficviz password**.

> [!TIP]
> **No zip needed.** Cloud Shell has Git, so you can also get the files straight from this repository: `git clone https://github.com/stefpin/fortified-azure-landing-zone.git` and then `./fortified-azure-landing-zone/trafficviz/Install-LZTrafficViz.ps1` (instead of steps 5 to 7).

**▶ What a good run looks like (shortened)**

```text
LZ Traffic Visualizer installer
Subscription: <demo subscription> (<subscription ID>)
Public IPs: edge <EDGE_PIP>, VPN <VPN_PIP>, client <CLIENT_PIP>, DC <DC_ISP1_PIP> / <DC_ISP2_PIP>, branch <BRANCH_PIP>
All 7 VMs and the AKS cluster are running.
[1/6] NSG rules (TCP 7799 to the agents)
[2/6] SIEM: ClickHouse user trafficviz (read-only) and Vector batch timeout 1 s
login test: 1
columns ts+fields (2 = SIEM of runbook v0.6 chapter 11): 2
[3/6] Linux agents (systemd service tvagent)
[4/6] Windows agents (scheduled task 'LZ Traffic Agent', embedded Python 3.13.9)
[5/6] AKS agent (deployment tvagent, internal load balancer 10.5.3.251)
  ---- dc-srv  OK        (one block for each of the 8 agents)
[6/6] Controller and web page on vm-lz-jump
controller: version 1.1.0, task Running
agents up: 8 of 8
firewall evidence: ok
Secrets (copy them into your worksheet / ENVIRONMENT.txt ...)
```

> **✅ Check:** The last lines say **agents up: 8 of 8** and **firewall evidence: ok**.
>
> Every agent block says **OK** (green). A yellow **CHECK THE MESSAGES BELOW** means that one machine failed – see the table at the end of this section.

What the installer changed – useful when you explain the demo or look for a problem:

| Step | What it creates or changes | Where |
|---|---|---|
| [1/6] | Network security group rules that let the controller reach the agents on TCP 7799: **Allow-TrafficViz-Agent** in nsg-app1-web (priority 130) and nsg-siem (140), both from 10.6.1.68 (jump VM); **Allow-TrafficViz-From-Edge** in nsg-lz-client (200) from &lt;EDGE_PIP&gt; | rg-lz-demo-app1, -siem, -client |
| [2/6] | ClickHouse user **trafficviz**: read-only, only database siem, only from the jump subnet 10.6.1.64/27 (file /etc/clickhouse-server/users.d/trafficviz.xml). Vector sends log batches every 1 second instead of 5 (only if needed). | vm-lz-clickhouse, vm-lz-collector |
| [3/6] | Agent program /opt/trafficviz/tvagent.py, its settings /etc/trafficviz/agent.json (readable only by root) and the service **tvagent**, which starts with the VM | DC server, branch server, App1, collector, ClickHouse |
| [4/6] | Folder C:\ProgramData\TrafficViz with a private copy of Python 3.13.9 (downloaded from python.org; the script checks its fingerprint), the agent and the scheduled task **LZ Traffic Agent** (runs at start-up as SYSTEM). Client VM: Windows Firewall rule TCP 7799 only from &lt;EDGE_PIP&gt;. Jump VM: Windows Firewall rule that answers ping from 10.0.0.0/8 and 172.16.0.0/12. | vm-lz-jump, vm-lz-client |
| [5/6] | In AKS: configmap tvagent-code, secret tvagent-config, deployment **tvagent** (1 pod) and an internal load balancer service at 10.5.3.251 | aks-lz-demo (namespace default) |
| [6/6] | Controller in C:\ProgramData\TrafficViz\controller, scheduled task **LZ Traffic Visualizer** (starts with the VM) and the desktop icon **LZ Traffic Visualizer** | vm-lz-jump |

> [!NOTE]
> The script saves the two secrets in lz-trafficviz/lz-trafficviz-secrets.json in your Cloud Shell home folder (readable only by you) and reuses them when you run it again. Delete that folder after the demo ([chapter 22](22-clean-up.md)).
>
> If Cloud Shell runs as an **ephemeral session** (no storage account), all files are removed when the session ends. Next time, upload the zip again and pass the secrets from ENVIRONMENT.txt: `./lz-trafficviz/Install-LZTrafficViz.ps1 -AgentKey <key> -ClickHousePassword <password>`.

| If the script says … | Do this |
|---|---|
| Resource group rg-lz-demo-… not found | Cloud Shell uses the wrong subscription – step 4 above. |
| These are not running: … | Start the listed VMs (Azure Portal › Virtual machines › select › **Start**) or AKS (Kubernetes services › aks-lz-demo › **Start**), wait 5 minutes and run the script again. |
| CHECK THE MESSAGES BELOW for one agent | Run that part again, for example `./lz-trafficviz/Install-LZTrafficViz.ps1 -Steps linux -Only app1` (names: dc-srv, br-srv, app1, collector, clickhouse; -Steps windows with jump or client; -Steps aks). Still failing: [chapter 20](20-troubleshooting.md), row "Traffic agent down". |
| python zip hash mismatch (Windows agents) | The download from python.org was damaged. Run `-Steps windows` again. |
| columns ts+fields … 0 | The SIEM was built with an older runbook. Rebuild the tables with [section 11.4](11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse) step C of this version (the old tables are replaced), then run the script again. |
| agents up: 7 of 8 – client DOWN | The client agent is reached through the edge FortiGate's internet exit. Check edge policy 2 and the NSG rule Allow-TrafficViz-From-Edge ([section 15.5](15-phase-12-governance.md#155-check-that-the-governance-automation-left-the-demo-rules-in-place)), then run `-Steps check`. |
| firewall evidence: error | The controller can't read ClickHouse: run `-Steps siem,controller`. |

## 18.4 Let the FortiGates log each session when it starts

A FortiGate normally writes a traffic log line when a connection (a **session**) **ends**. A ping test keeps one session open for minutes, so its proof would appear far too late. The setting **logtraffic-start** adds one more log line at the **start** of every session, so the visualizer can show the evidence within 1–2 seconds. You set it on the firewall policies of all four FortiGate configurations (the edge pair counts as one). It slightly increases the number of log lines; that is fine for the demo.

### Part A – Edge FortiGate pair (policies 1, 2 and 3)

> **📍 Where:** Jump VM ([section 6.5](06-phase-03-fortigate-ha-bastion-jump.md#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui)) › Microsoft Edge › http://10.6.0.68 › log in as fgtadmin › &gt;_ icon at the top right (CLI Console)

1. In the Azure Portal open **Virtual machines › vm-lz-jump › Connect › Connect via Bastion** and connect as azureuser (details in [section 18.5](#185-open-the-visualizer-on-the-jump-vm), steps 1–4).
2. On the jump VM open **Microsoft Edge** and type **http://10.6.0.68** in the address bar (http, not https – see [section 6.5](06-phase-03-fortigate-ha-bastion-jump.md#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui)). Log in with **fgtadmin** and &lt;FGT_PASSWORD&gt;.
3. Click the **&gt;_** icon at the top right. A black **CLI Console** panel opens.
4. Paste the block below (right-click › Paste, or Ctrl+V) and press **Enter** after the last line if the prompt doesn't come back by itself.

**▶ FortiGate CLI Console – active edge FortiGate (FGCP copies it to the passive unit)**

```text
config firewall policy
    edit 1
        set logtraffic-start enable
    next
    edit 2
        set logtraffic-start enable
    next
    edit 3
        set logtraffic-start enable
    next
end
show firewall policy | grep -f logtraffic-start
```

> **✅ Check:** The last command prints the three policies, each with the line **set logtraffic-start enable**.

### Part B – VPN FortiGate (policies 1 and 2)

> **📍 Where:** Jump VM › Microsoft Edge › http://10.6.0.132 › log in as fgtadmin › &gt;_ CLI Console

**▶ FortiGate CLI Console – VPN FortiGate**

```text
config firewall policy
    edit 1
        set logtraffic-start enable
    next
    edit 2
        set logtraffic-start enable
    next
end
show firewall policy | grep -f logtraffic-start
```

> **✅ Check:** The two policies onprem-to-azure and azure-to-onprem show **set logtraffic-start enable**.

### Part C – DC FortiGate and branch FortiGate (policies 1, 2 and 3)

> **📍 Where:** Azure Portal › Virtual machines › vm-lz-dc-fgt (then vm-lz-br-fgt) › Help › Serial console

1. In the Azure Portal search bar type **Virtual machines** and open it. Click **vm-lz-dc-fgt**.
2. In the left menu click **Help › Serial console**. A black console opens. Press **Enter** until you see **LZ-DC-FGT login:**.
3. Type **fgtadmin**, press Enter, type &lt;FGT_PASSWORD&gt; (nothing is shown while you type) and press Enter.
4. Paste the same block as in Part A (it has three policies). Wait for the prompt **LZ-DC-FGT #**.
5. Type `exit` to log out. Repeat steps 1–5 on **vm-lz-br-fgt** (prompt LZ-BR-FGT).

**▶ FortiGate serial console – DC FortiGate and branch FortiGate**

```text
config firewall policy
    edit 1
        set logtraffic-start enable
    next
    edit 2
        set logtraffic-start enable
    next
    edit 3
        set logtraffic-start enable
    next
end
show firewall policy | grep -f logtraffic-start
```

> **✅ Check:** On both FortiGates the last command prints three policies with **set logtraffic-start enable**.

> [!NOTE]
> The web management of the DC and branch FortiGates doesn't work over the tunnels ([Appendix F](appendix-f-free-licence-test-results.md)), so use the serial console. Paste one block at a time.

## 18.5 Open the visualizer on the jump VM

> **📍 Where:** Azure Portal › Virtual machines › vm-lz-jump › Connect › Connect via Bastion

1. In the Azure Portal search bar type **Virtual machines** and open it. Click **vm-lz-jump**.
2. In the left menu click **Connect**, then **Bastion** (on some portal versions: **Connect via Bastion**).
3. Fill in the form (Figure 5): **Authentication Type** VM Password; **Username** azureuser; **VM Password** your $vmPass (ENVIRONMENT.txt, line "VM admin password"). Tick **Open in new browser tab**.
4. Click **Connect**. A new browser tab opens with the Windows desktop of the jump VM. If the browser asks to allow the clipboard, click **Allow**. Close Server Manager if it opens.
5. On the desktop, double-click **LZ Traffic Visualizer** (Figure 6). Microsoft Edge opens http://localhost:8090. (You can also open Edge and type **http://localhost:8090**.)
6. If Edge shows welcome or sign-in pages the first time, close them or choose **Continue without signing in** / **Start without your data**. Then go back to the tab **Azure landing zone · live traffic**.

<p align="center"><img src="images/fig5-bastion.png" alt="Figure 5 – Azure Portal: connect to the jump VM with Azure Bastion" width="624"></p>

<p align="center"><em>Figure 5 – Azure Portal: connect to the jump VM with Azure Bastion</em></p>

<p align="center"><img src="images/fig6-desktop-icon.png" alt="Figure 6 – The desktop icon on the jump VM" width="156"></p>

<p align="center"><em>Figure 6 – The desktop icon on the jump VM</em></p>

> **✅ Check:** The four status boxes at the top show **Controller live**, **Edge active A** (or B), **DC uplink ISP1** and **Firewall evidence ok · 0–2 s behind**. DC uplink shows **?** until DC traffic has been seen – start scenario S7 and it changes to ISP1 within a few seconds.
>
> Scroll the right-hand panel to **Traffic agents**: all 8 agents have a green dot.

> [!TIP]
> For the audience, make the Bastion browser tab full screen (**F11**, or the full-screen button at the top right of the Bastion window) and zoom the page so that the whole map fits (**Ctrl** and **-** or **+**).
>
> Click **Hide panel** (top right) to give the map the whole width; **Show panel** brings the panel back.
>
> To share the screen in Microsoft Teams, share the browser window that shows the Bastion session.

## 18.6 A tour of the screen

The numbers refer to Figure 4 at the start of this chapter.

| No. | Part of the screen | What it tells you |
|---|---|---|
| 1 | Status boxes | **Controller live**: the page is connected to the controller ("reconnecting…" means the controller is restarting – wait). **Edge active A/B**: which edge FortiGate handles traffic now, taken from its newest log lines. **DC uplink ISP1/ISP2**: which internet link the DC FortiGate uses towards Azure; it turns orange on ISP2. **Firewall evidence ok · N s behind**: log lines arrive N seconds after the event ("error" = ClickHouse can't be read). |
| 2 | Hide panel / Show panel | Hides the side panel so the map uses the whole width. |
| 3 | Map | Left: the simulated on-premises sites (data centre with 2 internet links, branch). Middle: the internet and the client VM ("Internet user"). Right: Azure – the hub with the jump VM, VPN FortiGate, FortiWeb, edge FortiGate pair and public load balancer, and the spokes App1, App2 (AKS) and SIEM. A small green dot on a machine = its agent is up (red = down). Line types are explained at the bottom of the map: dashed = IPsec tunnel, solid = routed through a firewall, dotted = VNet peering or internet. |
| 4 | Path and packets | A running test colours its path. Every probe is a dot that travels along it: it reaches the target when an answer came back, stops at a firewall with a red ✗ when the traffic was blocked there, or fades out halfway in grey when no answer came and the reason is unknown (**lost**). Small labels under the devices repeat the evidence, for example "✓ policy 1 → to-hub-isp1". |
| 5 | Running test card | Name of the test; source → target, interval and time left; **sent / ok / loss**; the last round-trip time and the number of routed hops (from the TTL value); a small bar chart of the last answers (a red bar = failed); the path in words; **Expected: allowed** or **Expected: blocked at …** (what the design says). **Stop** ends this test. |
| 6 | Evidence pills | The FortiGate or FortiWeb log lines that match this test: ✓ = allowed by that policy (with the interfaces in and out), ✗ = denied. **Seen blocked: …** in red means a firewall really logged the block. |
| 7 | Scenarios | One button per demo scenario, grouped by theme (Figure 7, A). Hover over a button to see the source machine. One click starts the test with the right settings; a blue dot marks a running scenario. |

<p align="center"><img src="images/fig7-panel.png" alt="Figure 7 – The side panel: scenario buttons (A), custom test with the evidence feed (B) and the evidence feed with the traffic agents (C)" width="826"></p>

<p align="center"><em>Figure 7 – The side panel: scenario buttons (A), custom test with the evidence feed (B) and the evidence feed with the traffic agents (C)</em></p>

- **Running tests** (top of the panel): the cards of point 5. **Stop all** ends every test; **Clear finished** removes the cards of finished tests.
- **Custom test** (Figure 7, B): build your own test – [section 18.7](#187-run-a-test-and-read-the-result).
- **Firewall evidence** (Figure 7, B and C): the newest FortiGate and FortiWeb log lines that match a running test – time, device (HUB-EDGE-A, HUB-VPN, DC-FGT, BR-FGT, HUB-FWB = FortiWeb), policy, action (accept, deny, start), addresses and interfaces. Policy 0 means "no policy allowed it" (implicit deny).
- **Traffic agents** (Figure 7, C): all 8 agents with their address, response time, operating system and version. A red dot shows the reason why an agent can't be reached.

## 18.7 Run a test and read the result

> **📍 Where:** Jump VM › LZ Traffic Visualizer (http://localhost:8090)

### Start a scenario

1. In the side panel, scroll to **Scenarios** and click a button, for example **S7 · DC server → App1 (ping)**.
2. A card appears under **Running tests** and the path lights up on the map within 1–2 seconds.
3. Read the card from top to bottom: is the loss 0 %? Does **Expected** match what you see? Do the evidence pills name the right FortiGates and policies?
4. Click **Stop** on the card when you have shown it (most scenarios stop by themselves after 5 minutes).

### Build a custom test

1. Scroll to **Custom test**.
2. **From**: the machine that sends the traffic (for example App1 web VM).
3. **Probe**: **ping (ICMP)**, **TCP connect** (then type the port number in the small box next to it) or **HTTP(S) GET**.
4. **Target**: an IP address for ping and TCP (for example 10.4.2.5), or a full web address for HTTP (for example http://10.5.3.250/). The agents accept names only from a short allow list (for example www.microsoft.com, facebook.com, example.org, ifconfig.me) – a TCP test to sql-lz-demo-&lt;suffix&gt;.database.windows.net is refused, so type its IP address.
5. **Every / for**: seconds between two probes (at least 0.2) and how long the test runs (5 to 900 seconds).
6. Click **Start test**. If the agent refuses the target (not allowed), a red message appears under the button.

| Example custom test | From | Probe / target | What it shows |
|---|---|---|---|
| Private SQL endpoint (S6) | App1 web VM | TCP connect, port **1433**, target **10.4.2.5** (pe-sql-lz; Azure Portal › Private endpoints), every 1 s for 30 s | 0 % loss: Azure SQL answers on its private address inside the spoke – no internet. The "Expected" line wrongly says blocked (see the warning below) |
| Key Vault over its private endpoint (S6) | App1 web VM | TCP connect, port **443**, target **10.4.2.4** (pe-kv-lz) | Same for Key Vault, with the same wrong "Expected" line |
| Branch to App2 | Branch server | HTTP(S) GET, http://10.5.3.250/ | Branch → hub VPN FortiGate → AKS; the App2 page answers |
| DC server to the internet | DC server | HTTP(S) GET, https://www.microsoft.com/ | The DC uses its own internet link (local breakout), not Azure |

> [!NOTE]
> How to read a test card: **Expected** is the visualizer's prediction from the design; **Seen blocked** means a firewall log line proves a block; **sent / ok / loss** and the small bars are what really happened. When they disagree, trust the real result.
>
> Known case ([Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md), item 8): for targets in 10.4.2.0/24 – the private endpoints of SQL and Key Vault – the card says "Expected: blocked at App1 web VM – NSG nsg-app1-web blocks …" although the test succeeds with 0 % loss. The visualizer treats all of 10.4.0.0/16 as the App1 VM. Explain it as a prediction mistake, or skip the custom test and use the Resolve-DnsName step of S6.

## 18.8 Demo scenes for the customer session

Each scene matches a scenario of [chapter 17](17-demo-script.md). Use the visualizer as the "big picture" and, where the customer wants details, open the FortiGate or FortiWeb screen named in [chapter 17](17-demo-script.md). Before the session: open the visualizer (18.5), click **Clear finished**, and check that the 8 agents are green.

> [!WARNING]
> Run at most 4–5 tests at the same time – the map stays readable and the 1-vCPU FortiGates stay fast.
>
> Don't click **S2** more than twice within one minute (scene 5).

### Scene 1 – Data centre to Azure over SD-WAN (S7, normal state)

> **🎤 What to say:** The data centre connects to Azure over the internet with SD-WAN. Here the DC server pings App1 every second. You see the path: DC FortiGate, the IPsec tunnel over ISP 1, the VPN FortiGate in the hub and App1. The green labels are the real firewall log lines of this traffic.

1. Click **S7 · DC server → App1 (ping)**.
2. Point at the status box **DC uplink ISP1**, the dashed tunnel **IPsec via ISP1** and the evidence pills **DC FortiGate: ✓ policy 1 → to-hub-isp1** and **VPN FortiGate: ✓ policy 1 ← to-dc-isp1**.

> **🎯 Expected result:** 0 % loss, about 20 ms, 2 routed hops. Leave the test running for scene 2.

### Scene 2 – An ISP fails and SD-WAN moves the traffic (S7, failover live)

> **🎤 What to say:** Now we simulate a failure of ISP 1 at the data centre. Watch the path: SD-WAN moves the traffic to ISP 2 by itself, and the ping keeps running.

> **📍 Where:** Azure Portal (second browser tab) › Virtual machines › vm-lz-dc-fgt › Help › Serial console, logged in as fgtadmin – prepare it before the session

1. Keep scene 1 running. Arrange the windows so that the customer sees the visualizer.
2. In the DC serial console paste the block **ISP 1 down** below.
   - Within about 5 seconds the box **DC uplink** turns orange and shows **ISP2**, the path moves to the tunnel **IPsec via ISP2** and the evidence pills change to **to-hub-isp2** / **to-dc-isp2** (Figure 8).
   - The card may count a few lost pings during the switch (0–8 in the tests).
3. After about one minute paste the block **ISP 1 up**. Within a few seconds the path and the box return to ISP1.
4. Click **Stop** on the S7 card.

**▶ FortiGate serial console – DC FortiGate: ISP 1 down**

```text
config system interface
    edit "to-hub-isp1"
        set status down
    next
end
```

**▶ FortiGate serial console – DC FortiGate: ISP 1 up**

```text
config system interface
    edit "to-hub-isp1"
        set status up
    next
end
```

<p align="center"><img src="images/fig8-s7-isp2.png" alt="Figure 8 – Scene 2: with ISP 1 down, the DC reaches Azure through the ISP 2 tunnel (22 Nov 2026: no ping lost)" width="826"></p>

<p align="center"><em>Figure 8 – Scene 2: with ISP 1 down, the DC reaches Azure through the ISP 2 tunnel (22 Nov 2026: no ping lost)</em></p>

> **🎯 Expected result:** The ping continues over ISP 2 and returns to ISP 1 after the restore. Tested on 21 and 22 Nov 2026: the drawing switched within about 5 seconds; 0–7 pings were lost.

> [!WARNING]
> Always bring ISP 1 back up (block **ISP 1 up**). While it is down, the DC self-repair stitch may run ([section 13.4](13-phase-10-sdwan-ipsec.md#134-dc-fortigate)) – that is harmless.

### Scene 3 – Branch to data centre directly, not through Azure (S8)

> **🎤 What to say:** Branch-to-DC traffic should not travel through Azure. Compare two tests: the branch to App1 goes through the hub, but the branch to the DC uses the direct tunnel between the two sites.

1. Click **Branch → App1 (ping)**: the path goes Branch FortiGate › IPsec branch – hub › VPN FortiGate › App1.
2. Click **S8 · Branch → DC direct (ping)**: the path uses the curved tunnel **IPsec DC – branch** and never touches the hub. The evidence shows only BR-FGT and DC-FGT, no HUB-VPN line.
3. Stop both tests.

> **🎯 Expected result:** Two different paths on the map; the hub VPN FortiGate logs only the branch → App1 test.

### Scene 4 – Internet users reach the apps only through FortiGate and FortiWeb (S1, S3)

> **🎤 What to say:** An internet user – our client VM in Southeast Asia – opens App1 and App2. Every request enters through the public load balancer, the active edge FortiGate and FortiWeb; the web servers themselves have no public address.

1. Click **S1 · Internet user → App1 (HTTP)** and **S3 · Internet user → App2 (HTTP 8080)**.
2. Point at the path Internet user › Internet › Public LB › Edge FortiGate HA › FortiWeb WAF › App1 (or App2) and at the evidence: edge policy 1 (internet-to-fortiweb) and the FortiWeb log line.
3. Stop both tests.

> **🎯 Expected result:** HTTP 200 on every request. The FortiWeb evidence shows the real public IP of the client – only when FortiWeb traffic logging is on ([section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector); still off in the first build on 1 Dec 2026, so only the edge FortiGate pill appears).

### Scene 5 – FortiWeb blocks a web attack (S2)

> **🎤 What to say:** Now the internet user sends a SQL-injection attack. The network firewall lets the web request through to FortiWeb, and FortiWeb, which understands web applications, blocks it.

1. Click **S2 · SQL-injection attack on App1** (it sends 4 attack requests in 40 seconds).
2. Point at the red ✗ at **FortiWeb WAF** and the evidence pill **FortiWeb WAF: ✗ …** (SQL injection).

> **🎯 Expected result:** Every attack request is blocked at FortiWeb; the edge FortiGate logs it as allowed (policy 1), because blocking web attacks is FortiWeb's job.

> [!WARNING]
> FortiWeb's rule **Vulnerability-Scanning** blocks a client for **10 minutes** after 10 attacks within 60 seconds. During that time even scene 4 fails from the client VM. Click S2 at most twice per minute; if it happened, show scene 4 again after 10 minutes.

### Scene 6 – Segmentation between spokes (S4)

> **🎤 What to say:** The application spokes can't talk to each other freely. App2 may call App1's web page, because the application needs it. App1 may not call App2, and the SIEM spoke may not ping App1. The edge FortiGate decides – and logs it.

1. Click **S4 · App2 → App1 (HTTP, allowed)**: the path goes through the edge FortiGate (policy 3, east-west-and-vpn).
2. Click **S4 · App1 → App2 (HTTP, denied)**: the dots stop at **Edge FortiGate HA** with a red ✗; the card says **Seen blocked: HUB-EDGE-A: no policy allows it (implicit deny)** (Figure 9).
3. Optional: **SIEM → App1 (ping, denied)** – also blocked at the edge.
4. Stop the tests.

<p align="center"><img src="images/fig9-s4-blocked.png" alt="Figure 9 – Scene 6: App1 → App2 is blocked at the edge FortiGate (implicit deny, logged)" width="826"></p>

<p align="center"><em>Figure 9 – Scene 6: App1 → App2 is blocked at the edge FortiGate (implicit deny, logged)</em></p>

> **🎯 Expected result:** Allowed one way, blocked the other way – both visible and both logged.

### Scene 7 – Controlled internet egress (S5)

> **🎤 What to say:** Servers in Azure reach the internet only through the edge FortiGate, which filters web sites and blocks known malicious addresses with threat feeds.

1. Click **S5 · App1 → www.microsoft.com**: allowed (edge policy 2, azure-to-internet).
2. Click **S5 · App1 → facebook.com (URL filter)**: blocked by the static URL filter.
3. Click **S5 · App1 → example.org (threat feed)** and **S5 · App1 → 1.0.0.1 (IP threat feed)**: blocked by the two threat feeds of [section 11.9](11-phase-08-siem-clickhouse.md#119-threat-feeds-for-the-edge-fortigates-s5).
4. Optional: **AKS → www.microsoft.com** (container egress also passes the FortiGate) and **DC → internet (local breakout)** (the DC uses its own internet link, not Azure).
5. Stop the tests.

> **🎯 Expected result:** Microsoft works; facebook.com, example.org and 1.0.0.1 stop at the edge FortiGate with a red ✗ and the reason (URL filter or threat feed).

### Scene 8 – Remote user with FortiClient (S9)

> **🎤 What to say:** A remote employee connects with FortiClient. The VPN gives access to App1 only – App2 stays closed.

1. On the client VM connect FortiClient **LZ-Demo** as demo.user1 ([section 14.2](14-phase-11-forticlient.md#142-install-forticlient-on-the-client-vm-and-connect)). Leave it connected.
2. In the visualizer click **S9 · FortiClient user → App1 (ping)**: the path goes through the VPN to the edge FortiGate and App1 (policy 3).
3. Click **S9 · FortiClient user → App2 (denied)**: blocked at the edge FortiGate.
4. Stop the tests and disconnect FortiClient.

> **🎯 Expected result:** App1 answers over the VPN; App2 is blocked. Without FortiClient, the S9 App1 test fails – a good way to show that the private address is reachable only through the VPN.

### Scene 9 – Edge FortiGate failover (S10)

> **🎤 What to say:** Now the active edge FortiGate fails. The passive unit in the other availability zone takes over, and the traffic continues without any change to routes or public IPs.

1. Click **S4 · App2 → App1 (HTTP, allowed)** and **S1 · Internet user → App1 (HTTP)**. The box shows **Edge active A**.
2. Run the failure of [section 17.10](17-demo-script.md#1710-s10--fortigate-ha-failover-across-availability-zones) (Cloud Shell: `az vm stop -g $rgHub -n vm-lz-hub-edge-a --no-wait`).
3. After 10–20 seconds a few probes fail, then the tests continue. The box changes to **Edge active B** and the evidence names **HUB-EDGE-B**.
4. Start edge A again as described in [section 17.10](17-demo-script.md#1710-s10--fortigate-ha-failover-across-availability-zones). Stop the tests.

> **🎯 Expected result:** A short interruption (about 10–20 seconds), then the same paths through edge B.

> [!NOTE]
> The client VM's agent is controlled through the edge FortiGate's internet exit, so its results can pause for up to a minute during the switch. That pause is the control connection, not the test traffic. The App2 → App1 test is controlled over VNet peering and shows the switch most clearly.

### Scene 10 – One SIEM for all logs (S11)

> **🎤 What to say:** Everything you saw came from the SIEM: the FortiGates, FortiWeb and the on-premises sites send their logs to ClickHouse, and the visualizer reads them within about a second.

1. Start any test (for example S7) and scroll to **Firewall evidence**: new lines from DC-FGT, HUB-VPN, HUB-EDGE-A and FortiWeb appear every second.
2. Point at the box **Firewall evidence ok · 1 s behind**.
3. Switch to Grafana (dashboard LZ SIEM demo, [section 11.6](11-phase-08-siem-clickhouse.md#116-install-grafana-on-the-collector)) to show the same data as charts.

> **🎯 Expected result:** Log lines from all sources, about one second behind real time.

## 18.9 After the demo, restarts and the nightly shutdown

- **After the demo**: click **Stop all**, then **Clear finished**. Close the Bastion tab – the visualizer keeps running on the jump VM, and that is fine.
- **After the VMs were stopped** ([chapter 21](21-cost-control.md) or the subscription's nightly shutdown): the agents and the controller start by themselves with their VMs. After starting everything ([section 21.3](21-cost-control.md#213-start-everything-before-the-next-demo)), wait 5 minutes, open the visualizer and check that the 8 agents are green.
- **Quick check from Cloud Shell**: `./lz-trafficviz/Install-LZTrafficViz.ps1 -Steps check` prints the agents and the evidence state without changing anything.
- **Repair**: run the installer again without -Steps; it rewrites the same settings.
- **After &lt;EDGE_PIP&gt; or &lt;CLIENT_PIP&gt; changed** (for example after a rebuild): run the installer again – it reads the current public IPs and updates the map, the NSG rule and the agents.

## 18.10 Limits, good to know and switching it off

| Topic | Details |
|---|---|
| Number of tests | At most 16 tests in the page, 8 per agent at the same time, 15 minutes per test, at least 0.2 seconds between probes. |
| Drawn path vs. evidence | The path is worked out from the design and the live state (active edge unit, DC uplink). The evidence pills are the proof from real log lines. If they disagree, trust the evidence and check the routes ([chapter 20](20-troubleshooting.md)). |
| Pings from Windows machines | Windows (jump VM, client VM) reuses one ping session, so its evidence appears once at the start of a test, not every second. |
| "lost" vs. "blocked" | Blocked = a firewall reset the connection or logged a deny. Lost = no answer and no log line; look at the path and the devices around the place where the dots fade. |
| Client VM tests | Controlled through the edge FortiGate's internet exit: they pause during an edge failover and need edge policy 2 and the NSG rule Allow-TrafficViz-From-Edge. |
| FortiWeb blocking period | 10 attacks within 60 s block the client IP for 10 minutes (scene 5). |
| Cost | No extra Azure resources and no extra cost – the visualizer runs on the existing VMs. logtraffic-start adds a few log lines per test to ClickHouse. |
| Security | The page is local to the jump VM; agents accept only signed requests from the controller and test only allowed targets. Don't open TCP 7799 or 8090 to the internet. |

### Switch the visualizer off without deleting anything

> **📍 Where:** Jump VM › Start › type PowerShell › right-click Windows PowerShell › Run as administrator

**▶ Jump VM – Windows PowerShell (as administrator)**

```powershell
Stop-ScheduledTask -TaskName 'LZ Traffic Visualizer'
Disable-ScheduledTask -TaskName 'LZ Traffic Visualizer'
# to switch it on again:
# Enable-ScheduledTask -TaskName 'LZ Traffic Visualizer'; Start-ScheduledTask -TaskName 'LZ Traffic Visualizer' 
```

The agents then wait idle and use almost no resources. Everything is deleted together with the demo resource groups in [chapter 22](22-clean-up.md).

---

<sub>[← 17. Running the demo (script)](17-demo-script.md) · [Contents](README.md) · [19. Validation checklist →](19-validation-checklist.md)</sub>
