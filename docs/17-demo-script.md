<sub>[← 16. Phase 13 (optional) – FortiManager](16-phase-13-fortimanager-optional.md) · [Contents](README.md) · [18. LZ Traffic Visualizer – live traffic view (setup and demo scenes) →](18-traffic-visualizer.md)</sub>

# 17. Running the demo (script)

Use this chapter during the customer session. Each scenario tells you what to say, where to work, what to do, what the customer should see and what to do if something is different. Run the validation checklist ([chapter 19](19-validation-checklist.md)) the day before. The **LIVE VIEW** tips name the matching scene of the LZ Traffic Visualizer ([section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session)) – use it as the big picture, and the FortiGate and FortiWeb screens for the details.

| Box or element | What it tells you |
|---|---|
| WHAT TO SAY | A sentence you can say to the customer. |
| WHERE | The window to use: your laptop (Azure Portal, Cloud Shell, serial consoles), the jump VM or the client VM. |
| Numbered steps | What to type or click, and below each step what you should see. Names in angle brackets such as &lt;EDGE_PIP&gt; are the values of [section 3.8](03-before-you-start.md#38-values-worksheet), which you collected during your build (the first build's private addresses: [Appendix G](appendix-g-demo-values-first-build.md)). |
| EXPECTED RESULT | What the customer should see at the end. |
| IF NOT | The most likely reason and the quick fix. More in [chapter 20](20-troubleshooting.md) and [Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md). |
| LIVE VIEW | The visualizer scene that shows the same scenario. |

### Values you will use often (first build)

| Name | Value | What it is |
|---|---|---|
| &lt;EDGE_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | Public IP of the web apps (public load balancer in front of the edge FortiGates) |
| &lt;CLIENT_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | Public IP of the client VM – the "internet user" |
| &lt;VPN_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | Public IP of the VPN FortiGate (tunnels to the DC and branch) |
| $suffix / &lt;suffix&gt; | Your value ([section 3.7](03-before-you-start.md#37-the-variables-block)) | Ending of the PaaS names, for example sql-lz-demo-&lt;suffix&gt; |
| Edge FortiGate GUI | http://10.6.0.68 | Always the active edge unit (internal load balancer) |
| VPN FortiGate GUI | http://10.6.0.132 |  |
| FortiWeb GUI | https://10.6.1.36:8443 | Certificate warning: Advanced › Continue |
| Grafana | http://10.6.8.4:3000/d/lz-siem-demo | Dashboard LZ SIEM demo |
| ClickHouse play page | http://10.6.8.5:8123/play | User grafana |
| Visualizer | http://localhost:8090 | Desktop icon on the jump VM |

### Prepare the day before

1. Run the validation checklist ([chapter 19](19-validation-checklist.md)) and fix what fails.
2. FortiWeb trial: FortiWeb GUI › **Dashboard** › System Information – note the days left.
   - The trial of the first build started on 20 Nov 2026 (VM created 22:30 UTC) and ends around **5–6 Dec 2026**. After that, S1, S2 and S3 can't be shown – plan the demo before that date or rebuild FortiWeb ([chapter 9](09-phase-06-fortiweb-waf.md)).
3. Azure Portal › **Service Health** › **Planned maintenance**: look for the demo date in Indonesia Central and Southeast Asia.
   - On 1 Dec 2026 it listed App Service maintenance from 7 to 21 Dec 2026.
4. Restart the jump VM and the client VM if Windows is waiting for a restart (on 1 Dec 2026 both were).
   - Azure Portal › VM › **Restart**, or Cloud Shell: `az vm restart -g $rgMgmt -n vm-lz-jump` and `az vm restart -g $rgClient -n vm-lz-client`.
   - Afterwards open the visualizer: its tasks start by themselves at boot; the agent list must show 8 of 8 green.
5. Edge A must be the active unit: http://10.6.0.68 shows the hostname **LZ-HUB-EDGE-A**. If it shows LZ-HUB-EDGE-B (after an S10 rehearsal), follow [section 17.10](#1710-s10--fortigate-ha-failover-across-availability-zones) step 8.
6. If you decided to switch the clocks to Jakarta time, do it now, not on the demo day ([Appendix H](appendix-h-clocks-and-time-zones.md)).

### Prepare 60 minutes before – open every screen

Open the screens in this order. Log in to FortiWeb last: it logs you out after 5 minutes without activity. Every password is in ENVIRONMENT.txt under the label in the third column. Use https://portal.azure.com and sign in to the tenant of your demo subscription.

| Where | Open | Log in (ENVIRONMENT.txt label) | You should see |
|---|---|---|---|
| Your laptop › browser tab 1 | Azure Portal of the demo tenant (link above) | Your account in the demo tenant | Your demo subscription |
| Your laptop › tab 2 | Virtual machines › **vm-lz-dc-fgt** › Help › **Serial console** › press Enter | fgtadmin – "FortiGate admin (all 5)" | Prompt LZ-DC-FGT # |
| Your laptop › tab 3 | Virtual machines › **vm-lz-br-fgt** › Help › **Serial console** › press Enter | Same as tab 2 | Prompt LZ-BR-FGT # |
| Your laptop › tab 4 | https://shell.azure.com › **PowerShell** › paste the pre-filled variables block ([Appendix G](appendix-g-demo-values-first-build.md)) | Your account | "Variables loaded …" and CLIENT_PIP=&lt;CLIENT_PIP&gt; EDGE_PIP=&lt;EDGE_PIP&gt; VPN_PIP=&lt;VPN_PIP&gt;. Then `Get-LbHealth`: 10.6.0.69 **Up**, 10.6.0.70 **Down** on both load balancers |
| Jump VM (Portal › vm-lz-jump › Connect › Bastion) | Edge tab 1: LZ Traffic Visualizer (desktop icon) | Bastion: azureuser – "VM admin password ($vmPass)"; the visualizer needs no login | 8 of 8 agents green; click **Clear finished** |
| Jump VM › Edge tab 2 | http://10.6.0.68 (edge FortiGate) | fgtadmin – "FortiGate admin (all 5)" | Hostname LZ-HUB-EDGE-A; **System › HA**: A Primary, B Secondary, in sync. First login: setup wizard (see below) |
| Jump VM › Edge tab 3 | http://10.6.0.132 (VPN FortiGate) | Same | Hostname LZ-HUB-VPN; the same setup wizard at the first login |
| Jump VM › Edge tab 4 | http://10.6.8.4:3000/d/lz-siem-demo?kiosk (Grafana) | admin – "Grafana admin password" | Dashboard LZ SIEM demo: 6 panels, last 6 hours, refresh 30 s. Esc leaves kiosk mode |
| Jump VM › Edge tab 5 | http://10.6.8.5:8123/play (ClickHouse) | User **grafana** – "ClickHouse grafana password" (fields at the top right) | Run `SELECT devname, count(), max(ts) FROM siem.fortinet_logs GROUP BY devname` – 6 devices, newest rows only seconds old. One query at a time |
| Jump VM › Edge tab 6 (last) | https://10.6.1.36:8443 (FortiWeb) › certificate warning › Advanced › Continue | fwbadmin – "FortiWeb admin" (= "VM admin password ($vmPass)") | Dashboard with the trial days left. Three wrong passwords lock the login for 60 seconds |
| Client VM (Portal › vm-lz-client › Connect › Bastion) | Edge: http://&lt;EDGE_PIP&gt; and http://&lt;EDGE_PIP&gt;:8080; FortiClient VPN open | azureuser – "VM admin password ($vmPass)" | App1 and App2 pages; FortiClient profile LZ-Demo **not connected** |

At the first GUI login FortiOS 7.6 shows a setup wizard. Choose these answers on both hub FortiGates:

- **Migrate Config with FortiConverter**: skip it (Later).
- **Automatic Patch Upgrades**: keep automatic upgrades **off** – the free licence gets no updates. In the first build the wizard switched them off on 1 Dec 2026 (and the edge pair copied it to B).
- **Dashboard Setup**: **Optimal**, then **OK** (Later is also fine).
- **Change Your Password** shows a grey ✓ – no change is needed. If FortiOS ever forces a new password, write it into ENVIRONMENT.txt first; the edge pair copies it to B, the other FortiGates keep their password.

<p align="center"><img src="images/fgt-setup-wizard.png" alt="FortiOS setup wizard at the first GUI login (edge FortiGate, 1 Dec 2026): choose Optimal, then OK" width="754"></p>

<p align="center"><em>FortiOS setup wizard at the first GUI login (edge FortiGate, 1 Dec 2026): choose Optimal, then OK</em></p>

> [!WARNING]
> Serial consoles show their whole history when you scroll up. It contains build commands, including the HA password and a pre-shared key typed during the build. Don't scroll up while the customer watches.
>
> Closing a serial console tab does **not** log you out – type `exit` first ([Appendix I](appendix-i-reset-after-the-session.md)). A paste into the serial console is limited to 2,048 characters.

### Prepare 15 minutes before

1. Log in again where a session ended: FortiWeb (5 minutes without activity), Cloud Shell (20 minutes – paste the variables block again), FortiGate GUIs (30 minutes).
2. Fill the FortiGate log memory with fresh lines: in the visualizer click **S1** and **S5 · App1 → facebook.com** for 30 seconds, then **Stop all** and **Clear finished**.
3. Remove any filter left in a FortiGate log view: right-click a column header › **Remove All Filters**.
4. FortiClient on the client VM is **not** connected; no visualizer test is running.

### Read once: log screens, times and time-outs

> [!NOTE]
> The edge and VPN FortiGates have no log disk. Their GUI shows logs kept in **memory**: new lines push old ones out within minutes to hours, and a unit that was stopped (S10) starts empty. Run each test just before you show its logs. The SIEM (S11) keeps every log for 30 days.

| To do this in a FortiGate log view | Do this (FortiOS 7.6) |
|---|---|
| Add a filter | Click **Add Filter** in the search bar › choose the field (Source, Destination, Policy ID, Hostname …) › type the value › **Apply**. Several filters can be combined. |
| Filter by a value you see | Right-click the cell › **Filter by &lt;column&gt;**. |
| Remove all filters | Right-click a column header (or the gear icon at the left of the header row) › **Remove All Filters**. |
| See every field of a line | Double-click the line – the Log Details pane opens. |
| Show new lines | Click the refresh icon above the list – the list doesn't refresh by itself. |

| Value in a log line | Meaning |
|---|---|
| Policy ID **0** / Implicit Deny | No policy allowed the session; it is logged because the prep block switched on fwpolicy-implicit-log ([section 6.1](06-phase-03-fortigate-ha-bastion-jump.md#61-prepare-every-fortigate-delete-unused-default-interfaces)). |
| Action **accept** / **close** | Allowed; close = the session ended normally. |
| Action **start** | Logged when the session started (logtraffic-start, [chapter 18](18-traffic-visualizer.md)). |
| Action **server-rst** / **client-rst** | The server (or the client) ended the session with a TCP reset – still allowed traffic, often an idle connection being closed. |
| Action **deny** | Blocked by a policy or by the implicit deny. |
| Action **blocked** (Security Events › Web Filter) | Blocked by the web filter: the static URL filter or a threat-feed category. |
| **Alert_Deny** (FortiWeb attack log) | FortiWeb logged and blocked the request. |

| Screen | Clock in the first build | 15:00 WIB shows as |
|---|---|---|
| FortiGate and FortiWeb GUIs and logs | US/Pacific (UTC−8) | 00:00 the same day |
| Client VM | Pacific Standard Time (UTC−8) | 00:00 |
| Jump VM, Grafana, ClickHouse play page, visualizer, Linux servers | UTC | 08:00 |
| Your laptop, Azure Portal | WIB (UTC+7) | 15:00 |

Example: a FortiWeb attack at 09:09 WIB on 1 Dec appears as **18:09 on 30 Nov**. [Appendix H](appendix-h-clocks-and-time-zones.md) explains the clocks and how to switch them to Jakarta time.

| Screen | Logs you out after | Note |
|---|---|---|
| FortiGate GUI | 30 minutes without activity | Log in again |
| FortiWeb GUI | 5 minutes without activity | Log in last; [Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md) |
| Cloud Shell | 20 minutes without activity | The variables are lost – paste the block again |
| Serial console | Not when you close the tab | Type exit before you close it |

This demo runs on Fortinet's free licences. It shows the real Contoso design – one security hub with an Active/Passive FortiGate pair, FortiWeb, SD-WAN to the data centre and branch, ClickHouse SIEM – with two limits: DES instead of AES on the tunnels, and no FortiGuard updates. Production uses full licences. Say this at the start ([section 1.1](01-about-this-runbook.md#11-purpose)).

## 17.1 S1 – Publish App1 through the edge FortiGate and FortiWeb

> **🎤 What to say:** All internet traffic enters through one public IP on an Azure load balancer, which hands it to the active edge FortiGate. The FortiGate does network firewalling and IPS, then FortiWeb inspects the web request before it reaches the private web server.

> **📍 Where:** Client VM › Microsoft Edge (step 1), then the jump VM: edge FortiGate GUI (step 2) and FortiWeb GUI (step 3)

1. Client VM › Edge: open **http://&lt;EDGE_PIP&gt;**.
   - The page **LZ Demo - App1 web server (10.4.1.4)** opens.
2. Jump VM › edge GUI › **Log &amp; Report › Forward Traffic** › Add Filter › **Source** `<CLIENT_PIP>` › Apply.
   - Newest lines: policy **internet-to-fortiweb** (ID 1), service HTTP, action start, accept or close.
   - Destination **&lt;EDGE_PIP&gt;** (the public address). Double-click a line: the details show that the destination was translated to FortiWeb **10.6.1.36** port 80 (VIP vip-fwb-http).
3. Jump VM › FortiWeb GUI › **Log &amp; Report › Log Access › Traffic** › refresh.
   - The same request: source **&lt;CLIENT_PIP&gt;** – the client's real public IP – policy **pol-app1**, return code **200**.
   - This list stays empty until traffic logging is on for the server policy ([section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector), `set tlog enable`). On 1 Dec 2026 it was still off in the first build – then show the Attack log of S2 instead.

> **🎯 Expected result:** The App1 page loads. The edge FortiGate and FortiWeb both show the session with the client's real public IP &lt;CLIENT_PIP&gt;.

> **🛠️ If not:** The page times out: [chapter 20](20-troubleshooting.md), row "http://&lt;EDGE_PIP&gt; times out" (most often the NSG rule Allow-Web-From-Client, [section 15.5](15-phase-12-governance.md#155-check-that-the-governance-automation-left-the-demo-rules-in-place)).
>
> Forward Traffic shows no line: refresh the App1 page, then the log list (memory logs move quickly), and remove old filters.
>
> FortiWeb Traffic shows **No results**: traffic logging is off – [Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md), item 1.

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 4: button S1 · Internet user → App1 (HTTP).

## 17.2 S2 – Block a web attack with FortiWeb

> **🎤 What to say:** FortiWeb understands HTTP and blocks attacks such as SQL injection that a network firewall cannot see.

> **📍 Where:** Client VM › Microsoft Edge (step 1), then the jump VM › FortiWeb GUI (step 2)

1. Client VM › Edge: open **http://&lt;EDGE_PIP&gt;/?id=1%27%20OR%20%271%27=%271**
   - FortiWeb's block page appears (or the connection is reset).
2. Jump VM › FortiWeb GUI › **Log &amp; Report › Log Access › Attack** › refresh › double-click the newest line.
   - Source **&lt;CLIENT_PIP&gt;**, policy **pol-app1**, destination 10.4.1.4.
   - Main type **Signature Detection**, sub type **SQL Injection**, URL **/?id=1' OR '1'='1**, action **Alert_Deny**.
3. Optional: the same event in Grafana, panel **Latest web attacks** (S11).

> **🎯 Expected result:** The request is blocked; the attack log shows SQL injection, the client IP and action Alert_Deny.

> [!WARNING]
> Send at most 4 attacks per minute: FortiWeb's rule Vulnerability-Scanning blocks the client IP for **10 minutes** after 10 attacks within 60 seconds – then S1 and S3 fail too.
>
> FortiWeb shows US/Pacific time in the first build, so the date can be the **previous day** (09:09 WIB on 1 Dec = 18:09 on 30 Nov).

> **🛠️ If not:** The request times out instead of showing a block page: the edge IPS dropped it first – policy 1 must use the sensor lz-web-in (block 6-D).
>
> No new line in the Attack log: refresh, and look at the newest lines rather than today's date.

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 5: button S2 (at most twice per minute – FortiWeb blocks the client for 10 minutes after 10 attacks).

## 17.3 S3 – Publish App2 (AKS) through the same security chain

> **🎤 What to say:** Container workloads on AKS are private. They are published through the same FortiGate + FortiWeb chain, and AKS outbound traffic also goes through the FortiGate.

> **📍 Where:** Client VM › Edge (step 1), your laptop › Azure Portal (step 2), jump VM › edge GUI (step 3)

1. Client VM › Edge: open **http://&lt;EDGE_PIP&gt;:8080**.
   - The page **LZ Demo - App2 on AKS** opens.
2. Azure Portal › **aks-lz-demo** › Overview: show that it is a private cluster.
   - Look for **Private cluster: Enabled** – the Kubernetes API has only a private address.
3. Jump VM › edge GUI › **Log &amp; Report › Forward Traffic** › Add Filter › **Policy ID** `2` › Apply.
   - Lines with source **10.5.0.5** or **10.5.0.6** are the two AKS nodes going to the internet (policy azure-to-internet).

> **🎯 Expected result:** The page "LZ Demo - App2 on AKS" loads; AKS egress is visible in the FortiGate logs.

> **🛠️ If not:** Port 8080 shows the FortiWeb login page: FortiWeb's HTTP admin port wasn't moved to 8081 ([section 10.3](10-phase-07-app2-aks-appservice-apim.md#103-publish-app2-through-fortiweb-port-8080)).

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 4: button S3 · Internet user → App2 (HTTP 8080); scene 7: AKS → www.microsoft.com.

## 17.4 S4 – East-west segmentation between spokes

> **🎤 What to say:** Spokes are not connected to each other. Spoke-to-spoke traffic must pass the FortiGate, which allows only what the application needs.

> **📍 Where:** Your laptop › Cloud Shell (step 1), Bastion SSH to vm-lz-app1-web (step 2), jump VM › edge GUI (step 3)

1. Cloud Shell (variables block loaded) – App2 → App1 HTTP is allowed:
   - `az aks command invoke -g $rgApp2 -n aks-lz-demo --command "kubectl run ew-test --rm -i --restart=Never --image=mcr.microsoft.com/cbl-mariner/busybox:2.0 -- wget -qO- -T 5 http://10.4.1.4"`
   - After 30–60 seconds it prints the HTML of the App1 page ("LZ Demo - App1 web server").
2. Azure Portal › **vm-lz-app1-web** › Connect › **Connect via Bastion** (azureuser – "VM admin password ($vmPass)") – App1 → App2 is blocked:
   - `curl -m 5 http://10.5.3.250`
   - After 5 seconds: **curl: (28) Connection timed out**.
3. Jump VM › edge GUI › **Log &amp; Report › Forward Traffic** – show both directions:
   - **Allowed (App2 → App1):** Add Filter › Destination `10.4.1.4` and Policy ID `3`. Source **10.5.0.5** or **10.5.0.6** (the AKS node – pods leave with their node's address), service HTTP, policy **east-west-and-vpn**, action accept or close.
   - Right-click a column header › **Remove All Filters**.
   - **Denied (App1 → App2):** Add Filter › Source `10.4.1.4` and Destination `10.5.3.250`. Policy ID **0** (Implicit Deny), action **deny**, service HTTP, interfaces port2 → port2. One curl creates a few lines (TCP retries).

> **🎯 Expected result:** App2 → App1 is allowed on HTTP; App1 → App2 is blocked and logged.

> [!NOTE]
> Show S4 before S10: each edge unit keeps its own logs in memory, and after a failover the logs of the old active unit are no longer on screen.

> **🛠️ If not:** The aks command says pod ew-test already exists (an earlier run was interrupted): run it with --command "kubectl delete pod ew-test", then repeat step 1.
>
> No lines in Forward Traffic: run the test again and click refresh.

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 6: the two S4 buttons show both directions side by side (Figure 9).

## 17.5 S5 – Controlled internet egress

> **🎤 What to say:** Servers in Azure reach the internet only through the FortiGate, with one known public IP, a URL filter, threat feeds, application control and IPS. The threat feeds are block lists that Contoso's security team controls, enriched with free public lists of criminal networks and ransomware sites, and the FortiGate updates them automatically. With full licences FortiGuard adds web categories, IP reputation and daily signature updates.

> **📍 Where:** Bastion SSH to vm-lz-app1-web (steps 1–3), then the jump VM › edge GUI (steps 4–7)

1. Allowed: `curl -sI https://www.microsoft.com | head -1`, then `curl -s https://ifconfig.me`.
   - The first prints **HTTP/1.1 200 OK** or **HTTP/2 200**, the second **&lt;EDGE_PIP&gt;** – every server leaves through the one known public IP.
2. Static URL filter: `curl -sI -m 5 https://www.facebook.com`.
   - Nothing is printed (-s hides the error): the FortiGate reset the connection. With certificate inspection the FortiGate reads the site name without decrypting, so it can block HTTPS sites but can't show a block page.
3. Threat feeds: `curl -sI -m 5 http://example.org | head -1` and `curl -sI -m 5 https://1.0.0.1`.
   - example.org: **HTTP/1.1 403 Forbidden** (feed lz-block-urls). 1.0.0.1: no answer after 5 seconds (feed lz-block-ips).
4. Edge GUI › **Security Profiles › Web Filter** › open **wf-demo**.
   - Section **Static URL Filter**: the entry `*facebook.com`, Type **Wildcard**, Action **Block**.
   - Higher up, the category list blocks **lz-block-urls** (the URL threat feed).
5. Edge GUI › **Policy &amp; Objects › Firewall Policy**: policy 2 **azure-to-internet**.
   - Its security profiles: web filter **wf-demo** and SSL inspection **certificate-inspection**.
6. Edge GUI › **Security Fabric › External Connectors**: open **lz-block-ips** › **View Entries** – the Spamhaus ranges and your own entry, refreshed every 5 minutes.
7. Edge GUI › **Log &amp; Report › Security Events** › card **Web Filter** › Add Filter › **Hostname** `www.facebook.com`.
   - Action **blocked**, event type urlfilter, URL https://www.facebook.com/, profile wf-demo, message "URL was blocked because it is in the URL filter list"; the details name the list **uf-demo-block**.
   - Without the filter: example.org shows category **lz-block-urls** and "URL belongs to a denied category in policy".
   - **Log &amp; Report › Forward Traffic** › Destination `1.0.0.1`: action **deny**, Policy ID **0** – the address is on the IP feed, so policy 2 doesn't match it.

> **🎯 Expected result:** Microsoft works; ifconfig.me shows &lt;EDGE_PIP&gt;; facebook.com is blocked by the static URL filter; example.org and 1.0.0.1 are blocked by the threat feeds.

> [!TIP]
> If **Web Filter** is missing under Security Profiles, the GUI hides it (System › Feature Visibility). Turning it on only changes the menu, but it is a configuration change. The CLI shows the same without any change: `show webfilter urlfilter 1` and `show webfilter profile wf-demo`.

> [!NOTE]
> Explain the limit honestly: the feeds block only what is on the lists. FortiGuard categories also cover new and unknown sites, which the free licence can't do ([section 2.7](02-what-you-will-build.md#27-demo-scenarios-you-will-be-able-to-show)). If a threat-feed block didn't work in [section 11.9](11-phase-08-siem-clickhouse.md#119-threat-feeds-for-the-edge-fortigates-s5) step 4, skip that part of the demo.

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 7: the four S5 buttons.

## 17.6 S6 – Private PaaS services

> **🎤 What to say:** Azure SQL, Key Vault and App Service accept connections only through private endpoints – their public access is switched off. API Management runs inside the network (internal mode), and Event Hubs accepts no public addresses: only its private endpoint and trusted Microsoft services, which deliver the platform logs to the SIEM.

> **📍 Where:** Jump VM › PowerShell (steps 1, 3 and 4) and the client VM › Edge (step 2)

1. Jump VM › PowerShell: `Resolve-DnsName sql-lz-demo-<suffix>.database.windows.net`
   - The answer goes through **sql-lz-demo-&lt;suffix&gt;.privatelink.database.windows.net** and ends with the address **10.4.2.5** – the private endpoint in the App1 spoke.
2. Client VM › Edge: open **https://app-lz-demo-&lt;suffix&gt;.azurewebsites.net**
   - **Error 403 - Forbidden** – public access is off. On the jump VM the same address opens the page: there the name resolves to the private endpoint 10.5.5.4.
3. Jump VM › PowerShell: `(Invoke-WebRequest -UseBasicParsing https://apim-lz-demo-<suffix>.azure-api.net/status-0123456789abcdef).StatusCode`
   - **200** – API Management answers on its private address 10.5.4.4.
4. Optional, for S11 – one API call creates a GatewayLogs entry in the SIEM a few minutes later: `try { Invoke-WebRequest -UseBasicParsing "https://apim-lz-demo-<suffix>.azure-api.net/echo/resource?param1=sample" } catch { $_.Exception.Response.StatusCode.value__ }`
   - **401** is fine: the call has no subscription key, but it is logged.

> **🎯 Expected result:** Private names resolve to private IPs inside the network; from the internet, access is refused.

> **🛠️ If not:** Resolve-DnsName returns a public address: the private DNS zone privatelink.database.windows.net isn't linked to the hub VNet ([chapter 7](07-phase-04-spokes-peering-dns.md)).

> [!TIP]
> LIVE VIEW – [section 18.7](18-traffic-visualizer.md#187-run-a-test-and-read-the-result), custom test: **From** App1 web VM, **Probe** TCP connect, port **1433**, **Target** **10.4.2.5** (an IP address – the agent refuses names that aren't on its list), **Every / for** 1 s / 30 s.
>
> Expect 0 % loss. The red line "Expected: blocked at App1 web VM – NSG nsg-app1-web blocks TCP 1433" is a known mistake of the visualizer's prediction ([Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md)) – trust the loss and the bars. Key Vault: the same with 10.4.2.4 and port 443.

## 17.7 S7 – DC to Azure over SD-WAN with ISP failover

> **🎤 What to say:** The data centre has two internet links. SD-WAN prefers ISP 1; if it fails, traffic moves to ISP 2 automatically. In this demo the tunnels use DES because of the free licence; production uses AES-256.

> **📍 Where:** Bastion SSH to vm-lz-app1-web (ping), your laptop › serial console of vm-lz-dc-fgt (logged in as fgtadmin), jump VM › VPN FortiGate GUI http://10.6.0.132 › &gt;_ CLI Console

1. Bastion SSH to vm-lz-app1-web and start `ping 172.16.11.10` (the DC server). Leave it running.
2. DC serial console: `diagnose sys sdwan member` – both members up; `diagnose sys sdwan service4` – member 1 is used.
3. DC serial console: paste the block **ISP 1 down** of [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 2 (simulates an ISP 1 failure).
4. Watch the ping continue (a few packets may be lost). VPN FortiGate CLI: `get router info routing-table all` now shows 172.16.10.0/23 only via to-dc-isp2.
5. Restore: paste the block **ISP 1 up** ([section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 2). Stop the ping with Ctrl+C.

> **🎯 Expected result:** Traffic keeps flowing over ISP 2 during the failure and returns to ISP 1 afterwards.

> [!WARNING]
> Always run the restore (step 5). If you forget it, the DC stays on ISP 2 – [Appendix I](appendix-i-reset-after-the-session.md).

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scenes 1 and 2: the map switches to the ISP 2 tunnel within about 5 seconds (Figure 8). This is the strongest live scene – use it instead of the ping window if you can.

## 17.8 S8 – Branch to DC directly over the internet

> **🎤 What to say:** Branch-to-DC traffic does not go through Azure. It uses a direct SD-WAN tunnel over the internet, as Contoso requires.

> **📍 Where:** Your laptop › Azure Portal › serial console of **vm-lz-br-fgt** (logged in as fgtadmin), then the jump VM › VPN FortiGate GUI http://10.6.0.132

1. Branch serial console (prompt LZ-BR-FGT #): `execute ssh azureuser@172.16.21.10`
   - The first time, answer **yes** to the host-key question. Password: ENVIRONMENT.txt "VM admin password ($vmPass)" – it isn't shown while you type. The prompt changes to azureuser@vm-lz-br-srv.
2. `tracepath -n 172.16.11.10` (or `mtr -n -r -c 3 172.16.11.10`)
   - Ubuntu 24.04 doesn't include traceroute – use tracepath or mtr; neither needs sudo.
   - Hops: **172.16.20.4** (branch FortiGate) › **172.16.10.4** (DC FortiGate, "pmtu 1438") › **172.16.11.10** "reached". Only 172.16.x addresses – no 10.6.x hub address.
   - Talking point: the packet size limit (pmtu) drops from 1500 to 1438 bytes at hop 2 – that is where the packet enters the encrypted tunnel.
3. `curl -s http://172.16.11.10`
   - The page **LZ Demo - DC server (172.16.11.10)**.
4. Type `exit` to leave the server and return to the FortiGate prompt.
5. Jump VM › VPN FortiGate GUI › **Log &amp; Report › Forward Traffic** › Add Filter › Source `172.16.21.10` and Destination `172.16.11.10`.
   - **No results** – that is the proof: the hub never sees branch-to-DC traffic. Remove the filters afterwards.

> **🎯 Expected result:** The trace shows only 172.16.x addresses; the hub has no log entries for this flow.

> **🛠️ If not:** "Command 'traceroute' not found": use tracepath or mtr as in step 2.
>
> mtr without -r opens a full-screen view: press q to leave it.
>
> The password prompt comes back: the password was mistyped – type it again or run execute ssh again.

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 3: Branch → App1 versus S8 · Branch → DC direct.

## 17.9 S9 – Remote user with FortiClient

> **🎤 What to say:** Remote staff use FortiClient to reach only the approved Azure applications. Their traffic is inspected like any other.

> **📍 Where:** Client VM › FortiClient VPN and Edge (steps 1–2), then the jump VM › edge GUI (steps 3–4)

1. Client VM › FortiClient VPN: VPN Name **LZ-Demo**, Username **demo.user1**, Password: ENVIRONMENT.txt "VPN user demo.user1 password" (paste it with the Bastion clipboard, [section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop)) › **Connect**.
   - If the password box appears a second time with Cancel and Connect, that is the user login (XAuth): paste the same password again › Connect.
   - The pre-shared key is already saved in the profile (ENVIRONMENT.txt "RA pre-shared key" if FortiClient ever asks for it).
   - Connected: the tray icon shows the VPN as connected; `ipconfig` shows 10.250.0.x on the Fortinet adapter.
2. Client VM › Edge: open **http://10.4.1.4** (App1's private address).
   - The App1 page opens over the VPN.
3. Jump VM › edge GUI › **Dashboard › Network** › hover over the **IPsec** widget › **Expand to Full Screen** (or **VPN › VPN Tunnels** › View tunnel connections).
   - The dial-up tunnel **ra-forticlient** shows user **demo.user1**, remote gateway **&lt;CLIENT_PIP&gt;** (the client VM), assigned address **10.250.0.10** and status Up.
   - A warning icon says that two-factor authentication isn't enabled – this is a demo user; production uses FortiToken or Microsoft Entra ID MFA.
   - Don't click **Bring Down**, **Reset Statistics** or disconnect – they end the VPN.
4. Edge GUI › **Log &amp; Report › Forward Traffic** › Add Filter › **Policy ID** `3` and **Source** `10.250.0.10`.
   - Source interface **ra-forticlient**, destination 10.4.1.4, HTTP, policy **east-west-and-vpn**, action accept.
   - These lines don't contain the user name. To show who had 10.250.0.10: **Log &amp; Report › System Events** › **Logs** tab › **VPN Events** – "IPsec connection status changed", tunnel-up, XAuth user demo.user1, assigned IP 10.250.0.10. (The Summary tab needs a log disk and stays empty here.)

> **🎯 Expected result:** The private App1 page opens over the VPN and the session is logged.

> [!NOTE]
> With only the Source filter you also see red **deny** lines from 10.250.0.10 to 96.45.45.45 and 96.45.46.46 (UDP 53) and to 10.250.0.255 (UDP 137). They are the client's own DNS lookups and Windows name broadcasts: the VPN hands out the FortiGate's DNS servers, and policy 3 allows App1 only. A good talking point – VPN users reach App1 and nothing else.
>
> **server-rst** on some HTTP lines means the web server closed an idle connection – still allowed.
>
> Disconnect FortiClient after this scenario (tray icon › Disconnect). S10 would drop the tunnel anyway.

> [!NOTE]
> Tell the customer that this tunnel uses DES only because of the free licence; with full licences FortiClient and the FortiGate use AES-256.

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 8: the two S9 buttons (FortiClient connected first).

## 17.10 S10 – FortiGate HA failover across availability zones

> **🎤 What to say:** Contoso's hub runs an Active/Passive FortiGate pair across availability zones 1 and 2. The active unit handles all traffic and copies its configuration and sessions to the passive unit. If the active unit fails, the passive unit takes over and the Azure load balancers follow it within seconds – no route or public IP changes. Here we stop the whole active FortiGate VM to simulate a failure.

> **📍 Where:** Jump VM › edge GUI http://10.6.0.68; your laptop › Cloud Shell (variables loaded); client VM › Edge

1. Jump VM › edge GUI › **System › HA**: LZ-HUB-EDGE-A is Primary, LZ-HUB-EDGE-B Secondary, both in sync. (CLI: `get system ha status`.)
2. Cloud Shell: `Get-LbHealth` – 10.6.0.69 Up, 10.6.0.70 Down on both load balancers.
3. Client VM: open http://&lt;EDGE_PIP&gt; and keep it ready to refresh. Disconnect FortiClient if it is still connected.
4. Simulate the failure – Cloud Shell: `az vm stop -g $rgHub -n vm-lz-hub-edge-a --no-wait`.
5. Watch the load balancers for 2 minutes: `1..12 | % { Get-LbHealth; Start-Sleep 10 }`
   - After about 10–20 seconds 10.6.0.70 is Up and 10.6.0.69 Down. Refresh the browser on the client VM: App1 loads again – now through edge B in zone 2.
6. Jump VM: reload http://10.6.0.68 and log in again – the hostname is now **LZ-HUB-EDGE-B**, and System › HA shows it as Primary.
   - **Log &amp; Report › System Events** › **Logs** tab › **HA Events**: "Virtual cluster member state moved" – B became primary.
   - A's last log line was "Device shutdown – User admin shutdown the device from console": that is how FortiOS records the az vm stop.
7. Afterwards: `az vm start -g $rgHub -n vm-lz-hub-edge-a`. A joins again as the passive unit; B stays active because override is disabled.
   - On 1 Dec 2026 A rejoined about 6 minutes after it went down and was in sync 2 minutes later. Wait until System › HA shows both members in sync.
8. Make A active again – run this on **B**, which is now the active unit:
   - Jump VM › http://10.6.0.68 (it always leads to the active unit) › check that the hostname is **LZ-HUB-EDGE-B** › &gt;_ CLI Console. If the GUI doesn't load: serial console of vm-lz-hub-edge-b.
   - Check first: `get system ha status` (B primary, A secondary, in sync) and `diagnose sys ha checksum cluster` (equal numbers).
   - Type `diagnose sys ha reset-uptime` and press Enter. Don't run it on A, and don't use execute ha manage for it.
   - Within seconds A becomes Primary again (higher HA uptime, or priority 200 against B's 100). This is a second short interruption of about 10–20 seconds; the CLI tab freezes – reload http://10.6.0.68 and log in: hostname LZ-HUB-EDGE-A.
   - Check: `Get-LbHealth` shows 10.6.0.69 Up and 10.6.0.70 Down; App1 loads on the client VM; the visualizer's status box shows Edge active A. The command isn't saved in the configuration – there is nothing to undo.

> **🎯 Expected result:** The web page works again within about 20 seconds, without any change to Azure routes or public IPs. Open connections and FortiClient tunnels reconnect.

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 9: the status box changes from Edge active A to B.

> [!NOTE]
> Azure keeps sending an already open TCP connection to the failed unit, so the browser may need one refresh. Sessions with source NAT can't continue on the other unit, because each unit has its own port2 address.
>
> A stopped VM loses its log memory: after the switch back, Forward Traffic on A starts almost empty. Run S10 after the other FortiGate scenarios and use the SIEM (S11) for older events.
>
> A gentler test is `execute reboot` in the active unit's CLI. With the fallback of [section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form) the switch takes about 17 seconds, and nothing is copied between the units.
>
> If the two free-licence units never formed a cluster ([section 6.2](06-phase-03-fortigate-ha-bastion-jump.md#62-edge-fortigate-pair--health-check-and-activepassive-cluster)), say that the demo uses the tested standby switch instead of FGCP; production uses FGCP with session synchronisation.

## 17.11 S11 – SIEM with ClickHouse and Grafana

> **🎤 What to say:** Firewall, WAF, on-premises FortiGate and Azure platform logs are collected in one place: ClickHouse, the SIEM database Contoso selected. Grafana gives dashboards on top.

> **📍 Where:** Jump VM › Grafana tab and ClickHouse play page tab

1. A few minutes before: create fresh events – S2 (attack), S5 (blocks), S6 step 4 (API call). Azure platform logs arrive 2–10 minutes later than the Fortinet logs.
2. Grafana: http://10.6.8.4:3000/d/lz-siem-demo?kiosk – dashboard **LZ SIEM demo** (folder LZ).
   - Panels: Events per minute by device, Blocked web attacks (FortiWeb), Latest web attacks, Denied and blocked traffic (FortiGates), Azure platform logs (Event Hubs), Events by device. Last 6 hours, refresh 30 s.
   - Times follow the jump VM's browser: UTC in the first build ([Appendix H](appendix-h-clocks-and-time-zones.md)). Esc leaves kiosk mode.
3. ClickHouse play page http://10.6.8.5:8123/play (user grafana): run the queries of [section 11.8](11-phase-08-siem-clickhouse.md#118-check-that-logs-arrive) one at a time – the last one shows Jakarta time (toTimeZone).
   - Show the devname values LZ-HUB-EDGE-A (or -B after a failover), LZ-HUB-VPN, LZ-HUB-FWB, LZ-DC-FGT and LZ-BR-FGT – on-premises logs arrive too.
   - azure_logs: categories AppServiceHTTPLogs, AuditEvent (Key Vault) and GatewayLogs (API Management, after an API call).

> **🎯 Expected result:** All log sources are visible and searchable in one place.

> [!NOTE]
> While FortiGate GUIs are open, Events per minute rises: the GUIs poll the FortiGate, and each poll writes an event (log ID 0100038420). Mention it if the customer asks.
>
> FortiWeb rows: attack and event logs, and traffic rows only after the tlog step of [section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector). FortiWeb event messages show only their first word in the msg column – the full text is in raw ([Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md)).

> [!TIP]
> LIVE VIEW – [section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 10: the Firewall evidence feed shows the same logs about one second after the traffic.

## 17.12 S12 – Governance guardrails

> **🎤 What to say:** Azure Policy enforces Contoso's rules automatically: data stays in Indonesia, no public IPs on servers, and every resource is tagged for cost tracking.

> **📍 Where:** Your laptop › Cloud Shell (variables loaded) and Azure Portal

1. Cloud Shell: run the tests in [section 15.2](15-phase-12-governance.md#152-test-the-guardrails-scenario-s12) – each one is refused with **RequestDisallowedByPolicy**, so nothing is created.
2. Azure Portal › **Policy › Assignments**, scope the demo resource groups: the **14** lz- assignments (allowed region and Project tag in five groups, no public IP on network cards in four).
3. Azure Portal › **Policy › Compliance**: show the assignments and their compliance state.

> **🎯 Expected result:** Non-compliant requests are denied with RequestDisallowedByPolicy.

## 17.13 After the session

Put the demo back into its starting state, so the next session (or rehearsal) starts cleanly. The full list with commands is [Appendix I](appendix-i-reset-after-the-session.md):

- Visualizer: **Stop all**, **Clear finished**. FortiClient: disconnect.
- DC: ISP 1 up again if S7 was interrupted. Edge: A active again ([section 17.10](#1710-s10--fortigate-ha-failover-across-availability-zones) step 8) if S10 ran.
- FortiGate GUIs: remove filters and log out. Serial consoles: type `exit`, then close the tabs.
- Not demoing for a while: stop the VMs ([chapter 21](21-cost-control.md)) – the FortiWeb trial keeps counting.

---

<sub>[← 16. Phase 13 (optional) – FortiManager](16-phase-13-fortimanager-optional.md) · [Contents](README.md) · [18. LZ Traffic Visualizer – live traffic view (setup and demo scenes) →](18-traffic-visualizer.md)</sub>
