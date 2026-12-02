<sub>[← 22. Clean-up (delete the demo)](22-clean-up.md) · [Contents](README.md) · [Appendix B – Traffic and port matrix →](appendix-b-traffic-and-port-matrix.md)</sub>

# Appendix A – Variables block

Same as [section 3.7](03-before-you-start.md#37-the-variables-block). Paste at the start of every Cloud Shell session after editing the &lt;...&gt; values.

**▶ Azure Cloud Shell (PowerShell)**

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

---

<sub>[← 22. Clean-up (delete the demo)](22-clean-up.md) · [Contents](README.md) · [Appendix B – Traffic and port matrix →](appendix-b-traffic-and-port-matrix.md)</sub>
