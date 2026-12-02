<sub>[← 7. Phase 4 – Spoke networks, peering and private DNS](07-phase-04-spokes-peering-dns.md) · [Contents](README.md) · [9. Phase 6 – FortiWeb WAF and publishing App1 →](09-phase-06-fortiweb-waf.md)</sub>

# 8. Phase 5 – App1: web server, Azure SQL and Key Vault

## 8.1 Create the App1 web VM

The web VM is an Ubuntu Linux server. **cloud-init** is a small script that Azure runs at the first boot; here it installs the nginx web server and writes a simple web page. The VM downloads nginx from the internet **through the FortiGate** – this works because of policy "azure-to-internet" from [section 6.6](06-phase-03-fortigate-ha-bastion-jump.md#66-edge-fortigate-configuration).

**▶ Azure Cloud Shell (PowerShell)**

```powershell
@'
#cloud-config
package_update: true
packages:
  - nginx
runcmd:
  - echo "<h1>LZ Demo - App1 web server (10.4.1.4)</h1><p>Published through FortiGate and FortiWeb.</p>" > /var/www/html/index.html
'@ | Set-Content -Path ./cloud-init-app1.txt
$app1WebSubnetId = az network vnet subnet show -g $rgApp1 --vnet-name $app1Vnet -n snet-web --query id -o tsv
az vm create -g $rgApp1 -n vm-lz-app1-web -l $loc --image Canonical:ubuntu-24_04-lts:server:latest --size Standard_D2s_v5 --zone 1 --subnet $app1WebSubnetId --private-ip-address 10.4.1.4 --public-ip-address "" --nsg "" --admin-username $vmUser --admin-password $vmPass --authentication-type password --custom-data ./cloud-init-app1.txt --tags $tags -o table
```

> [!NOTE]
> The block starts with `@'` and ends with `'@`. In PowerShell this is a "here-string": everything between them is written into the file `cloud-init-app1.txt`. The closing `'@` must be at the very beginning of its line.

> **✅ Check:** Wait 3–5 minutes after the VM is created (cloud-init needs time).
>
> On the **jump VM**, open Edge → http://10.4.1.4. You see **"LZ Demo - App1 web server (10.4.1.4)"**.
>
> Effective routes of the VM: `az network nic show-effective-route-table -g $rgApp1 -n vm-lz-app1-webVMNic -o table` shows **0.0.0.0/0 → VirtualAppliance 10.6.0.68**.

## 8.2 Azure SQL Database with a private endpoint

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$sqlServer = "sql-lz-demo-$suffix"
$me = az ad signed-in-user show -o json | ConvertFrom-Json; az sql server create -g $rgApp1 -n $sqlServer -l $loc --enable-ad-only-auth --external-admin-principal-type User --external-admin-name $me.userPrincipalName --external-admin-sid $me.id -o none
az sql db create -g $rgApp1 -s $sqlServer -n sqldb-lz-demo --service-objective Basic --backup-storage-redundancy Local -o none
$sqlId = az sql server show -g $rgApp1 -n $sqlServer --query id -o tsv
az network private-endpoint create -g $rgApp1 -n pe-sql-lz -l $loc --vnet-name $app1Vnet --subnet snet-pe --private-connection-resource-id $sqlId --group-id sqlServer --connection-name pec-sql-lz -o none
$zoneSql = az network private-dns zone show -g $rgMgmt -n privatelink.database.windows.net --query id -o tsv
az network private-endpoint dns-zone-group create -g $rgApp1 --endpoint-name pe-sql-lz -n default --private-dns-zone $zoneSql --zone-name sql -o none
az sql server update -g $rgApp1 -n $sqlServer --enable-public-network false -o none
"SQL server: $sqlServer.database.windows.net"
```

> [!NOTE]
> `--backup-storage-redundancy Local` is used because Indonesia Central has no paired region, so geo-redundant backup storage is not available there.

## 8.3 Key Vault with a private endpoint

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$kvName = "kv-lz-demo-$suffix"
az keyvault create -g $rgApp1 -n $kvName -l $loc --enable-rbac-authorization true --public-network-access Disabled --tags $tags -o none
$kvId = az keyvault show -n $kvName --query id -o tsv
az network private-endpoint create -g $rgApp1 -n pe-kv-lz -l $loc --vnet-name $app1Vnet --subnet snet-pe --private-connection-resource-id $kvId --group-id vault --connection-name pec-kv-lz -o none
$zoneKv = az network private-dns zone show -g $rgMgmt -n privatelink.vaultcore.azure.net --query id -o tsv
az network private-endpoint dns-zone-group create -g $rgApp1 --endpoint-name pe-kv-lz -n default --private-dns-zone $zoneKv --zone-name vault -o none
$lawId = az monitor log-analytics workspace show -g $rgMgmt -n law-lz-demo --query id -o tsv
az monitor diagnostic-settings create -n to-law --resource $kvId --workspace $lawId --logs '[{"categoryGroup":"allLogs","enabled":true}]' -o none
"Key Vault: $kvName.vault.azure.net"
```

## 8.4 Test private access from the jump VM

> **📍 Where:** Jump VM (Bastion) › Start menu › type **PowerShell** › open **Windows PowerShell**

**▶ Jump VM – Windows PowerShell (replace &lt;suffix&gt;)**

```powershell
Resolve-DnsName sql-lz-demo-<suffix>.database.windows.net
Test-NetConnection sql-lz-demo-<suffix>.database.windows.net -Port 1433
Resolve-DnsName kv-lz-demo-<suffix>.vault.azure.net
Test-NetConnection kv-lz-demo-<suffix>.vault.azure.net -Port 443
```

> **✅ Check:** Both names resolve through a **privatelink** name to a private IP in **10.4.2.x**.
>
> **TcpTestSucceeded : True** for ports 1433 and 443.
>
> From the client VM, the same names resolve to public IPs, but access is refused because public network access is disabled – this is scenario S6.

> [!NOTE]
> The SQL server uses **Microsoft Entra-only authentication** with you as its administrator: it is the more secure choice, and policies in many enterprise subscriptions (including the test subscription) block SQL logins with a password. Nothing else in the demo logs in to SQL – scenario S6 only shows that the private endpoint answers on port 1433.

---

<sub>[← 7. Phase 4 – Spoke networks, peering and private DNS](07-phase-04-spokes-peering-dns.md) · [Contents](README.md) · [9. Phase 6 – FortiWeb WAF and publishing App1 →](09-phase-06-fortiweb-waf.md)</sub>
