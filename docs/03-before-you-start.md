<sub>[← 2. What you will build](02-what-you-will-build.md) · [Contents](README.md) · [4. Phase 1 – Foundation →](04-phase-01-foundation.md)</sub>

# 3. Before you start

## 3.1 What you need

| Item | Why you need it | How to get it |
|---|---|---|
| Azure subscription with Owner, or Contributor + User Access Administrator | To create resources and give AKS permission on its network | Use a demo subscription in which you may create these resources (not a production subscription). |
| Enough vCPU quota | Each VM uses vCPU quota | [Section 3.5](#35-check-vcpu-quota) |
| Azure capacity for Standard_F1als_v7 (or Standard_D1pls_v7) | The free licence allows only 1 vCPU and 2 GB | [Section 3.6](#36-check-that-the-1-vcpu-fortigate-size-can-be-created) |
| Fortinet Marketplace terms for the BYOL images | Azure needs them once per image plan | [Section 4.3](04-phase-01-foundation.md#43-check-the-fortinet-marketplace-terms-byol-images) |
| Five FortiCloud accounts (1 to 5), and the person who owns them and types their passwords | One free FortiGate licence per account | Free at https://support.fortinet.com. If the accounts belong to a customer, ask them to confirm with Fortinet or the partner that five trial copies – two of them in an HA cluster – are fine for this proof of concept. |
| ENVIRONMENT.txt | Every password and IP address you create | Create it yourself in a private folder (never share it, never commit it to Git) |
| Microsoft 365 E3/E5 or Windows E3/E5 licence | Running Windows 11 on the client VM in Azure | Your Microsoft licence |
| FortiClient VPN (free) | Scenario S9 on the client VM | [Section 14.2](14-phase-11-forticlient.md#142-install-forticlient-on-the-client-vm-and-connect) – downloaded on the client VM from https://www.fortinet.com/support/product-downloads (version 7.4.3 tested) |
| LZ-TrafficVisualizer.zip | The live traffic view ([chapter 18](18-traffic-visualizer.md)) | Zip the trafficviz folder of this repository (see trafficviz/README.md) |

## 3.2 Understand the cost before you start

Running the whole demo 24 hours a day costs roughly **US$ 915 for two weeks** (Azure list prices, including about US$ 160 for Microsoft Defender for Cloud plans, if your subscription has them enabled). If you stop the VMs and AKS outside demo hours, it is roughly **US$ 480**. All Fortinet software is free in this design. [Chapter 21](21-cost-control.md) shows the calculation and the stop/start scripts.

## 3.3 How the free licences work

| Product | Free option | What you must know |
|---|---|---|
| FortiGate | BYOL image (no software charge) + Fortinet's permanent trial licence, activated with a FortiCloud login on the serial console | One copy per FortiCloud account, tied to that VM. Limits: 1 vCPU / 2 GB; 3 interfaces, 3 firewall policies, 3 static routes, 3 policy routes; low encryption only (IPsec: DES; the hub FortiGates of the first build accepted no HTTPS cipher, so their GUI is used over HTTP from the jump VM); no FortiGuard updates; no FortiCare support. HA (FGCP Active/Passive) is available: tested as a one-unit cluster on 20 Nov 2026 and as the two-unit edge pair of the first build ([Appendix F](appendix-f-free-licence-test-results.md)) – it needs an HA password, and the heartbeat port can't carry other traffic. Threat feeds (block lists downloaded from a web server) are available: 256 allowed. The licence survives VM stop/start and restarts (tested). |
| FortiWeb | BYOL image with a built-in 15-day trial (tested on Azure with FortiWeb 8.0.8) | The 15 days start at the first boot and cover every feature except HA, FortiGuard updates and support. Create the FortiWeb close to the demo date. |
| FortiManager (optional) | Free trial with a FortiCloud account | Manages up to 3 devices; no FortiGuard. |
| FortiClient VPN | Free download | IPsec with DES works – FortiClient VPN 7.4.3 was tested against a free-licence FortiGate on 20 Nov 2026. Its defaults (Aggressive mode, AES, DH group 20) must be changed ([section 14.2](14-phase-11-forticlient.md#142-install-forticlient-on-the-client-vm-and-connect)). |

| FortiCloud account | FortiGate | Status |
|---|---|---|
| Account 1 | DC FortiGate vm-lz-dc-fgt | [Section 12.1](12-phase-09-simulated-dc-and-branch.md#121-create-the-dc-network-and-the-dc-fortigate) |
| Account 2 | Edge FortiGate A vm-lz-hub-edge-a | [Section 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console) |
| Account 3 | VPN FortiGate vm-lz-hub-vpn | [Section 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console) |
| Account 4 | Branch FortiGate vm-lz-br-fgt | [Section 12.5](12-phase-09-simulated-dc-and-branch.md#125-activate-the-branch-licence-and-clean-the-serial-console) |
| Account 5 | Edge FortiGate B vm-lz-hub-edge-b | [Section 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console) |

> [!WARNING]
> An activation cannot be undone and uses up that account's free copy. Activate only VMs you intend to keep, and, if the accounts belong to a customer, get their confirmation ([section 3.1](#31-what-you-need)) before you use them.

> [!NOTE]
> Pay-as-you-go Fortinet images are blocked in the test subscription (tested 19 Nov 2026), so this runbook uses only BYOL images.

## 3.4 Open Azure Cloud Shell (PowerShell)

> **📍 Where:** Azure Portal ([https://portal.azure.com](https://portal.azure.com)) › top blue bar › **&gt;_** icon (Cloud Shell)

1. Sign in to [https://portal.azure.com](https://portal.azure.com) with your Azure account.
1. In the top blue bar, click the **&gt;_** icon (tooltip "Cloud Shell"). A panel opens at the bottom of the page.
1. If you are asked to choose **Bash** or **PowerShell**, click **PowerShell**. If the panel already shows Bash, use the drop-down at the top-left of the panel and select **PowerShell**, then confirm **Switch**.
1. If you are asked about storage, choose **No storage account required**, select your demo subscription and click **Apply**. (You can create files during the session, but they are deleted when the session ends. That is fine for this runbook.)
1. Wait until you see a prompt that starts with `PS /home/...>`.

> [!TIP]
> To paste into Cloud Shell use **Ctrl+V** (or **Shift+Insert**, or right-click › **Paste**). Long blocks are pasted line by line; wait until the prompt comes back before pasting the next block.
>
> Cloud Shell closes after about **20 minutes without activity**. When it reconnects, all variables are lost: paste the variables block ([section 3.7](#37-the-variables-block)) again before you continue.

> **✅ Check:** Type `az account show -o table` and press Enter. You should see your subscription name. If it is the wrong subscription you will fix it in [section 3.7](#37-the-variables-block).

## 3.5 Check vCPU quota

Azure limits how many vCPUs you can run per region and per VM family. The demo needs about 23 vCPUs in Indonesia Central (27 with FortiManager) and 8 in Southeast Asia.

> **📍 Where:** Azure Cloud Shell (PowerShell)

**▶ Azure Cloud Shell (PowerShell) – show regional vCPU usage and limits**

```powershell
az vm list-usage -l indonesiacentral -o table --query "[?contains(localName,'vCPUs')].{Name:localName, Used:currentValue, Limit:limit}"
az vm list-usage -l southeastasia -o table --query "[?contains(localName,'vCPUs')].{Name:localName, Used:currentValue, Limit:limit}"
```

| Quota line to check | Region | Needed for the demo |
|---|---|---|
| Total Regional vCPUs | Indonesia Central | Free (Limit – Used) ≥ 23 (27 with FortiManager) |
| Standard FALSv7 Family vCPUs (the line that contains Falsv7) | Indonesia Central | ≥ 3 (edge A, edge B and VPN FortiGates) |
| Standard dplsv7 Family vCPUs | Indonesia Central | ≥ 3 – only if you use the ARM64 fallback of [section 3.6](#36-check-that-the-1-vcpu-fortigate-size-can-be-created) (the first build did) |
| Standard DSv5 Family vCPUs | Indonesia Central | ≥ 10 (FortiWeb, web VM, collector, ClickHouse) + 4 for FortiManager |
| Standard DLSv5 Family vCPUs | Indonesia Central | ≥ 8 (AKS nodes) |
| Standard BSv2 Family vCPUs | Indonesia Central | ≥ 2 (jump VM) |
| Total Regional vCPUs | Southeast Asia | Free ≥ 8 |
| Standard FALSv7 Family vCPUs | Southeast Asia | Free ≥ 2 (DC and branch FortiGates, 1 each) |
| Standard BASv2 Family vCPUs | Southeast Asia | ≥ 6 (2 simulated servers + client VM). If the client VM needs its fallback size, it uses 2 Standard DSv5 Family vCPUs instead ([section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop)) |

> [!NOTE]
> If a line does not have enough free quota: Azure Portal › search **Quotas** › **Compute** › filter the region › select the family › **Request quota increase**. Small increases are often approved automatically within minutes.

## 3.6 Check that the 1-vCPU FortiGate size can be created

The free FortiGate licence accepts at most 1 vCPU and 2 GB of memory. The only sizes that match and support the Generation 2 FortiGate image are **Standard_F1als_v7** and **Standard_F1alds_v7** (both 1 vCPU, 2 GB, at most 2 network cards).

**▶ Azure Cloud Shell (PowerShell) – is the size offered to this subscription?**

```powershell
az vm list-skus -l indonesiacentral --size Standard_F1al -o table
az vm list-skus -l southeastasia --size Standard_F1al -o table
```

> **✅ Check:** Both regions list Standard_F1als_v7 and Standard_F1alds_v7 with Restrictions = None.

> [!WARNING]
> list-skus shows what the subscription may use, not whether Azure has free hardware right now. On 19 Nov 2026 Standard_F1als_v7 failed with **AllocationFailed** in Indonesia Central (zones 1 and 2), while Southeast Asia worked.
>
> If that happens in [section 5.4](05-phase-02-hub-network.md#54-create-the-three-fortigate-vms), try the other zone (1 or 2 – Standard_F1als_v7 exists only in zones 1 and 2 there), then no zone, then Standard_F1alds_v7. Never choose a bigger size: the free licence would not accept it.

### Fallback: the ARM64 FortiGate on Standard_D1pls_v7

When neither x64 size has capacity – as on 20 Nov 2026 – use Fortinet's **ARM64** FortiGate image on **Standard_D1pls_v7** (1 vCPU, 2 GB, 2 network cards, zones 1–3 in Indonesia Central, US$ 0.0507 per hour). The first build of 20–21 Nov 2026 runs edge A, edge B and the VPN FortiGate this way: the free licences, HA, IPsec and every scenario work exactly as described in this runbook.

**▶ Azure Cloud Shell (PowerShell) – check the size and accept the ARM64 image terms (once)**

```powershell
az vm list-skus -l indonesiacentral --size Standard_D1pls_v7 -o table
az vm image terms accept --urn fortinet:fortinet_fortigate-vm:fortinet_fg-vm_byol_76_arm64:7.6.7 -o none
```

Then, before [section 5.4](05-phase-02-hub-network.md#54-create-the-three-fortigate-vms), set the two variables of [section 3.7](#37-the-variables-block) to the ARM64 values (the lines are already in the variables block as comments):

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$fgtImage = "fortinet:fortinet_fortigate-vm:fortinet_fg-vm_byol_76_arm64:7.6.7"
$fgtSize  = "Standard_D1pls_v7"
```

> [!NOTE]
> The DC and branch FortiGates ([sections 12.1](12-phase-09-simulated-dc-and-branch.md#121-create-the-dc-network-and-the-dc-fortigate) and 12.4) use the same two variables. The first build created them in Southeast Asia with the x64 values (Standard_F1als_v7 had capacity there), so paste the variables block again before [section 12.1](12-phase-09-simulated-dc-and-branch.md#121-create-the-dc-network-and-the-dc-fortigate) if you switched to ARM64 for the hub.

## 3.7 The variables block

A variable is a named value (for example $rgHub) that later commands reuse, so you type each value only once. Edit the lines with &lt;placeholders&gt;, then paste the whole block into Cloud Shell. Paste it again every time Cloud Shell restarts. A copy is also in [Appendix A](appendix-a-variables-block.md).

> **📍 Where:** Notepad (to edit), then Azure Cloud Shell (PowerShell) (to run)

**▶ Azure Cloud Shell (PowerShell) – variables block (edit the &lt;...&gt; values first)**

```powershell
# ===== LZ DEMO v0.7 - VARIABLES (paste at the start of EVERY Cloud Shell session) =====
$sub      = "<your-subscription-id>"       # Azure subscription ID (a GUID)
az account set --subscription $sub
$loc      = "indonesiacentral"             # main region of the landing zone
$locSim   = "southeastasia"                # region that SIMULATES on-premises and the client
$suffix   = "<short-unique-text>"          # 4-6 lowercase letters/digits, e.g. lz01
$owner    = "<your-alias>"                 # your alias, written into tags
$vmUser   = "azureuser"                    # admin user for Linux/Windows VMs
$vmPass   = "<Strong-Password-1>"          # 12+ chars with upper, lower, digit and symbol
$fgtPass  = "<FortiGate-Password-1>"       # FortiGates: 12+ chars, upper, lower, digit and - or _
$tags     = @("Project=LZ-Demo", "Owner=$owner", "DeleteAfter=2026-12-31")
# Resource groups
$rgHub  = "rg-lz-demo-hub";  $rgMgmt = "rg-lz-demo-mgmt"
$rgApp1 = "rg-lz-demo-app1"; $rgApp2 = "rg-lz-demo-app2"
$rgSiem = "rg-lz-demo-siem"; $rgSim  = "rg-lz-demo-onprem"; $rgClient = "rg-lz-demo-client"
# Virtual networks
$hubVnet = "vnet-lz-hub"; $app1Vnet = "vnet-lz-app1"; $app2Vnet = "vnet-lz-app2"; $siemVnet = "vnet-lz-siem"
$dcVnet  = "vnet-lz-sim-dc"; $brVnet = "vnet-lz-sim-branch"
$fgtEdgeIp = "10.6.0.68"                   # edge internal load balancer = next hop for 0.0.0.0/0
$fgtVpnIp  = "10.6.0.132"                  # VPN FortiGate = next hop for 172.16.0.0/12
# Fortinet BYOL images (free licences) and the 1-vCPU size
$fgtImage = "fortinet:fortinet_fortigate-vm:fortinet_fg-vm_byol_76_g2:7.6.7"
$fwbImage = "fortinet:fortinet_fortiweb-vm_v5:fortinet_fw-vm:latest"
$fgtSize  = "Standard_F1als_v7"            # 1 vCPU / 2 GB = the free-licence maximum
# ARM64 fallback (section 3.6) - remove the # of the next two lines only if F1als_v7/F1alds_v7 have no capacity:
# $fgtImage = "fortinet:fortinet_fortigate-vm:fortinet_fg-vm_byol_76_arm64:7.6.7"
# $fgtSize  = "Standard_D1pls_v7"
# Values that exist only after they are created (empty before)
$clientPip = az network public-ip show -g $rgClient -n pip-lz-client --query ipAddress -o tsv 2>$null
$edgePip   = az network public-ip show -g $rgHub -n pip-lz-hub-edge --query ipAddress -o tsv 2>$null
$vpnPip    = az network public-ip show -g $rgHub -n pip-lz-hub-vpn --query ipAddress -o tsv 2>$null
# Helper (used from section 6.2 on): which edge FortiGate do the load balancers send traffic to? Up = receives traffic
function Get-LbHealth {
  foreach ($x in "lb-lz-edge-int,ha-ports", "lb-lz-edge-ext,web-80") {
    $lb, $rule = $x.Split(",")
    $id  = az network lb show -g $rgHub -n $lb --query id -o tsv
    $hdr = @{ Authorization = "Bearer " + (az account get-access-token --query accessToken -o tsv) }
    $r = Invoke-WebRequest -UseBasicParsing -Method Post -Headers $hdr -Body "{}" -ContentType "application/json" -Uri "https://management.azure.com$id/loadBalancingRules/$rule/health?api-version=2024-05-01"
    $body = if ($r.StatusCode -eq 200) { $r.Content } else { $null }
    for ($i = 0; (-not $body) -and $i -lt 30; $i++) {
      Start-Sleep -Seconds 2
      $g = Invoke-WebRequest -UseBasicParsing -Headers $hdr -Uri ([string]@($r.Headers["Location"])[0])
      if ($g.StatusCode -eq 200 -and $g.Content) { $body = $g.Content }
    }
    ($body | ConvertFrom-Json).loadBalancerBackendAddresses | ForEach-Object { "{0,-16} {1,-12} {2}" -f $lb, $_.ipAddress, $_.state }
  }
}
"Variables loaded for subscription: " + (az account show --query name -o tsv)
"CLIENT_PIP=$clientPip  EDGE_PIP=$edgePip  VPN_PIP=$vpnPip"
```

> **✅ Check:** The last line prints **Variables loaded for subscription: &lt;your subscription name&gt;**. If you see an error about the subscription, copy the correct ID from Azure Portal › **Subscriptions** and fix `$sub`.

> [!WARNING]
> The variables block contains a password. Do not save it in a shared location and do not put it in an email. Use a test password that you use nowhere else.

## 3.8 Values worksheet

You will collect several values while you build. Write each one into **ENVIRONMENT.txt** as you go. Later blocks ask for these values by the names in the first column.

| Name in this runbook | Where you get it | Your value |
|---|---|---|
| &lt;CLIENT_PIP&gt; | [Section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop) (public IP of the client VM, pip-lz-client) |  |
| &lt;EDGE_PIP&gt; | [Section 5.3](05-phase-02-hub-network.md#53-public-ips-load-balancers-and-network-cards) (public IP of the public load balancer lb-lz-edge-ext, pip-lz-hub-edge) |  |
| &lt;VPN_PIP&gt; | [Section 5.3](05-phase-02-hub-network.md#53-public-ips-load-balancers-and-network-cards) (public IP of the VPN FortiGate, pip-lz-hub-vpn) |  |
| &lt;FGT_PASSWORD&gt; | You choose it ($fgtPass in [section 3.7](#37-the-variables-block)): admin password of all five FortiGates | ENVIRONMENT.txt |
| &lt;HA_PASSWORD&gt; | You choose it: HA group password of the edge pair ([section 6.2](06-phase-03-fortigate-ha-bastion-jump.md#62-edge-fortigate-pair--health-check-and-activepassive-cluster); 12+ letters and digits) |  |
| &lt;DC_ISP1_PIP&gt; | [Section 12.1](12-phase-09-simulated-dc-and-branch.md#121-create-the-dc-network-and-the-dc-fortigate) (public IP pip-dc-wan) |  |
| &lt;DC_ISP2_PIP&gt; | [Section 12.2](12-phase-09-simulated-dc-and-branch.md#122-add-the-second-isp-link-to-the-dc-fortigate) (public IP pip-dc-isp2) |  |
| &lt;BRANCH_PIP&gt; | [Section 12.3](12-phase-09-simulated-dc-and-branch.md#123-branch-network) (public IP pip-br-wan) |  |
| &lt;S2S_PSK&gt; | You choose it: pre-shared key for all site-to-site tunnels (20+ letters and digits) |  |
| &lt;RA_PSK&gt; | You choose it: pre-shared key for FortiClient users (letters and digits only) |  |
| &lt;VPN_USER_PASSWORD&gt; | You choose it for the FortiClient test user demo.user1 ([chapter 14](14-phase-11-forticlient.md)) |  |
| &lt;CH_DEFAULT_PASSWORD&gt;, &lt;CH_VECTOR_PASSWORD&gt;, &lt;CH_GRAFANA_PASSWORD&gt;, &lt;CH_EHCONSUMER_PASSWORD&gt; | You choose them in [section 11.4](11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse) (letters and digits only) |  |
| &lt;GRAFANA_ADMIN_PASSWORD&gt; | You choose it at the first Grafana login ([section 11.6](11-phase-08-siem-clickhouse.md#116-install-grafana-on-the-collector)) |  |
| &lt;AKS_ILB_IP&gt; | Fixed in the AKS service ([section 10.2](10-phase-07-app2-aks-appservice-apim.md#102-deploy-the-app2-sample-application)) | 10.5.3.250 |
| &lt;APIM_PRIVATE_IP&gt; | [Section 10.5](10-phase-07-app2-aks-appservice-apim.md#105-api-management-internal-mode) |  |
| Traffic agent HMAC key, ClickHouse trafficviz password | Printed by the visualizer installer ([section 18.3](18-traffic-visualizer.md#183-install-the-agents-and-the-controller-from-azure-cloud-shell)) |  |

The values of the first build (20–22 Nov 2026) are in [Appendix G](appendix-g-demo-values-first-build.md) – the passwords only by their label in ENVIRONMENT.txt.

> [!TIP]
> Use only letters and digits in pre-shared keys and ClickHouse passwords. Symbols such as $ " ' &amp; ; can be interpreted by shells and break the commands.

## 3.9 Order of work and time plan

Follow the chapters in order – later chapters depend on earlier ones (for example, spoke VMs need the edge FortiGates' internet policy to download software).

| Chapter | What you build | Typical time (beginner) |
|---|---|---|
| 4 | Foundation: resource groups, Marketplace terms, Log Analytics, client VM | 45 min |
| 5 | Hub network, load balancers, edge FortiGate pair and VPN FortiGate, licence activation and clean-up | 2 h (with the FortiCloud account owner) |
| 6 | FortiGate base configuration and HA cluster, Bastion and jump VM | 1.5 h |
| 7 | Spoke networks, peering, route tables, NSGs, private DNS | 45 min |
| 8 | App1: web VM, Azure SQL, Key Vault with private endpoints | 45 min |
| 9 | FortiWeb and publishing App1 | 1 h |
| 10 | App2: AKS, App Service, API Management | 2 h (API Management takes ~45 min) |
| 11 | SIEM: Event Hubs, ClickHouse, Vector, Grafana, threat feeds | 2.5 h |
| 12 | Simulated DC (two ISP links) and branch, servers | 2 h (with the FortiCloud account owner for accounts 1 and 4) |
| 13 | SD-WAN, IPsec and static routes between hub, DC and branch | 1.5 h |
| 14 | Remote users with FortiClient | 45 min |
| 15 | Governance, security baseline and governance-automation check | 45 min |
| 16 | FortiManager (optional) | 1 h |
| 17–18 | Rehearse the demo script; install and try the LZ Traffic Visualizer | 1.5–2.5 h |
| 19 | Validation checklist | 30 min |

Plan 2 to 3 working days for the first build. Book the FortiCloud account owner for about 45 minutes in [chapter 5](05-phase-02-hub-network.md) and 30 minutes in [chapter 12](12-phase-09-simulated-dc-and-branch.md).

---

<sub>[← 2. What you will build](02-what-you-will-build.md) · [Contents](README.md) · [4. Phase 1 – Foundation →](04-phase-01-foundation.md)</sub>
