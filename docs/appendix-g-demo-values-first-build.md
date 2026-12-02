<sub>[← Appendix F – Free-licence test results](appendix-f-free-licence-test-results.md) · [Contents](README.md) · [Appendix H – Clocks and time zones →](appendix-h-clocks-and-time-zones.md)</sub>

# Appendix G – Demo values (first build)

These are the values of the environment built on 20–22 November 2026 and checked on 1 December 2026. Passwords are not in this document: the last table names the line of ENVIRONMENT.txt that holds each one.

| Item | Value |
|---|---|
| Azure Portal (demo tenant) | https://portal.azure.com – sign in to the tenant of your demo subscription |
| Subscription | Your demo subscription (name and ID) |
| Regions | indonesiacentral (landing zone), southeastasia (simulated DC, branch and client) |
| Name suffix ($suffix) | &lt;suffix&gt; |
| Owner tag | &lt;your-alias&gt; |

| Name | Value | Resource |
|---|---|---|
| &lt;EDGE_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | pip-lz-hub-edge – public load balancer lb-lz-edge-ext |
| &lt;CLIENT_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | pip-lz-client – client VM |
| &lt;VPN_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | pip-lz-hub-vpn – VPN FortiGate |
| &lt;DC_ISP1_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | pip-dc-wan – DC FortiGate, ISP 1 |
| &lt;DC_ISP2_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | pip-dc-isp2 – DC FortiGate, ISP 2 |
| &lt;BRANCH_PIP&gt; | Your value ([section 3.8](03-before-you-start.md#38-values-worksheet)) | pip-br-wan – branch FortiGate |

| Private address | What it is |
|---|---|
| 10.6.0.68 | Edge internal load balancer – GUI of the active edge FortiGate, next hop of the spokes |
| 10.6.0.69 / 10.6.0.4 | Edge A: port2 (traffic) / port1 (HA heartbeat) |
| 10.6.0.70 / 10.6.0.5 | Edge B: port2 / port1 |
| 10.6.0.132 | VPN FortiGate |
| 10.6.1.36 | FortiWeb (GUI https://10.6.1.36:8443) |
| 10.6.1.68 | Jump VM |
| 10.6.8.4 / 10.6.8.5 | SIEM collector (Vector, Grafana :3000, threat feeds) / ClickHouse (:8123) |
| 10.4.1.4 | App1 web VM (vm-lz-app1-web) |
| 10.5.3.250 / 10.5.3.251 | App2 on AKS (internal load balancer) / visualizer agent pod |
| 10.5.0.5, 10.5.0.6 | AKS nodes (source of App2 and AKS traffic in the FortiGate logs) |
| 10.4.2.5 | Private endpoint of Azure SQL – sql-lz-demo-&lt;suffix&gt;.database.windows.net |
| 10.4.2.4 | Private endpoint of Key Vault – kv-lz-demo-&lt;suffix&gt;.vault.azure.net |
| 10.5.5.4 | Private endpoint of App Service – app-lz-demo-&lt;suffix&gt;.azurewebsites.net |
| 10.5.4.4 | API Management (internal) – apim-lz-demo-&lt;suffix&gt;.azure-api.net |
| 10.6.9.4 | Private endpoint of Event Hubs – evhns-lz-demo-&lt;suffix&gt;.servicebus.windows.net |
| 172.16.10.4 / 172.16.11.10 | DC FortiGate (port1) / DC server |
| 172.16.20.4 / 172.16.21.10 | Branch FortiGate (port1) / branch server |
| 10.250.0.10–100 | Addresses for FortiClient users (first user: 10.250.0.10) |

| Screen or login | User | Password: ENVIRONMENT.txt label |
|---|---|---|
| All 5 FortiGates – GUI and serial console | fgtadmin | "FortiGate admin (all 5)" – the same as the DC FortiGate's "Admin password" |
| FortiWeb – GUI and serial console | fwbadmin | "FortiWeb admin" – the same as "VM admin password ($vmPass)" |
| Windows and Linux VMs (Bastion, execute ssh) | azureuser | "VM admin password ($vmPass)" |
| Grafana | admin | "Grafana admin password" |
| ClickHouse play page | grafana | "ClickHouse grafana password" |
| FortiClient VPN (S9) | demo.user1 | "VPN user demo.user1 password"; pre-shared key "RA pre-shared key" (already saved in the profile) |
| Azure Portal, Cloud Shell | Your account in the demo tenant | – |

**▶ Azure Cloud Shell (PowerShell) – variables block with the values of the first build**

```powershell
# ===== LZ DEMO v0.7 - VARIABLES OF THE FIRST BUILD (paste at the start of EVERY Cloud Shell session) =====
$sub      = "<your-subscription-id>"       # Azure subscription ID (a GUID)
az account set --subscription $sub
$loc      = "indonesiacentral"             # main region of the landing zone
$locSim   = "southeastasia"                # region that SIMULATES on-premises and the client
$suffix   = "<suffix>"          # 4-6 lowercase letters/digits, e.g. lz01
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

> **✅ Check:** The block ends with "Variables loaded for subscription: &lt;your-subscription-name&gt;" and "CLIENT_PIP=&lt;CLIENT_PIP&gt;  EDGE_PIP=&lt;EDGE_PIP&gt;  VPN_PIP=&lt;VPN_PIP&gt;".

> [!NOTE]
> $vmPass and $fgtPass are not needed during the demo – leave the placeholders. If you keep a filled copy with passwords (for example LZ_Demo_Variables.txt), protect it like ENVIRONMENT.txt.
>
> The hub FortiGates of the first build used the ARM64 image ([section 3.6](03-before-you-start.md#36-check-that-the-1-vcpu-fortigate-size-can-be-created)); the block above shows the default x64 lines. The image and size lines matter only when you create VMs, not during the demo.

---

<sub>[← Appendix F – Free-licence test results](appendix-f-free-licence-test-results.md) · [Contents](README.md) · [Appendix H – Clocks and time zones →](appendix-h-clocks-and-time-zones.md)</sub>
