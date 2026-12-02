<sub>[← 6. Phase 3 – FortiGate base configuration, HA cluster, Bastion and jump VM](06-phase-03-fortigate-ha-bastion-jump.md) · [Contents](README.md) · [8. Phase 5 – App1: web server, Azure SQL and Key Vault →](08-phase-05-app1-sql-keyvault.md)</sub>

# 7. Phase 4 – Spoke networks, peering and private DNS

Now you create the three spoke virtual networks (App1, App2, SIEM), connect them to the hub with **VNet peering**, and make sure every spoke sends its internet and spoke-to-spoke traffic to the edge FortiGate pair and its on-premises traffic to the VPN FortiGate.

> **💡 Why:** **WHY:  VNet peering** connects two virtual networks so that their VMs can talk with private IPs. Spokes are peered **only with the hub**, never with each other, so spoke-to-spoke traffic has to go through the FortiGate.
>
> **Network security groups (NSGs)** are simple allow/deny lists on a subnet. The FortiGate does the deep inspection; the NSG is a second, simple layer of protection ("defence in depth").

## 7.1 App1 network

> **📍 Where:** Azure Cloud Shell (PowerShell) – variables block loaded

**▶ Azure Cloud Shell (PowerShell) – App1 route table, NSG, VNet and subnets**

```powershell
az network route-table create -g $rgApp1 -n rt-app1 -l $loc --disable-bgp-route-propagation true --tags $tags -o none
az network route-table route create -g $rgApp1 --route-table-name rt-app1 -n default-to-fortigate --address-prefix 0.0.0.0/0 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtEdgeIp -o none
az network route-table route create -g $rgApp1 --route-table-name rt-app1 -n onprem-to-fortigate-vpn --address-prefix 172.16.0.0/12 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtVpnIp -o none
az network nsg create -g $rgApp1 -n nsg-app1-web -l $loc --tags $tags -o none
az network nsg rule create -g $rgApp1 --nsg-name nsg-app1-web -n Allow-HTTP-Internal --priority 100 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes 10.6.1.32/27 10.6.1.64/27 10.5.0.0/16 172.16.0.0/12 10.250.0.0/24 --destination-port-ranges 80 -o none
az network nsg rule create -g $rgApp1 --nsg-name nsg-app1-web -n Allow-ICMP-Internal --priority 110 --direction Inbound --access Allow --protocol Icmp --source-address-prefixes 10.0.0.0/8 172.16.0.0/12 --destination-port-ranges "*" -o none
az network nsg rule create -g $rgApp1 --nsg-name nsg-app1-web -n Allow-SSH-Bastion-Jump --priority 120 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes 10.6.2.0/26 10.6.1.64/27 --destination-port-ranges 22 -o none
az network nsg rule create -g $rgApp1 --nsg-name nsg-app1-web -n Deny-All-Other-Inbound --priority 4000 --direction Inbound --access Deny --protocol "*" --source-address-prefixes "*" --destination-port-ranges "*" -o none
az network vnet create -g $rgApp1 -n $app1Vnet -l $loc --address-prefixes 10.4.0.0/16 --tags $tags -o none
az network vnet subnet create -g $rgApp1 --vnet-name $app1Vnet -n snet-web --address-prefixes 10.4.1.0/24 --route-table rt-app1 --network-security-group nsg-app1-web -o none
az network vnet subnet create -g $rgApp1 --vnet-name $app1Vnet -n snet-pe --address-prefixes 10.4.2.0/24 -o none
```

> [!NOTE]
> The web subnet allows HTTP only from: FortiWeb (10.6.1.32/27), the jump VM subnet, App2, on-premises (172.16.0.0/12) and VPN users. Everything else is denied by rule 4000. The FortiGate still decides which of these flows are really allowed.

## 7.2 App2 network

**▶ Azure Cloud Shell (PowerShell) – App2 route table, NSG, VNet and subnets**

```powershell
az network route-table create -g $rgApp2 -n rt-app2 -l $loc --disable-bgp-route-propagation true --tags $tags -o none
az network route-table route create -g $rgApp2 --route-table-name rt-app2 -n default-to-fortigate --address-prefix 0.0.0.0/0 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtEdgeIp -o none
az network route-table route create -g $rgApp2 --route-table-name rt-app2 -n onprem-to-fortigate-vpn --address-prefix 172.16.0.0/12 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtVpnIp -o none
az network nsg create -g $rgApp2 -n nsg-app2-apim -l $loc --tags $tags -o none
az network nsg rule create -g $rgApp2 --nsg-name nsg-app2-apim -n Allow-APIM-Management --priority 100 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes ApiManagement --destination-address-prefixes VirtualNetwork --destination-port-ranges 3443 -o none
az network nsg rule create -g $rgApp2 --nsg-name nsg-app2-apim -n Allow-Azure-LB --priority 110 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes AzureLoadBalancer --destination-address-prefixes VirtualNetwork --destination-port-ranges 6390 -o none
az network nsg rule create -g $rgApp2 --nsg-name nsg-app2-apim -n Allow-HTTPS-Internal --priority 120 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes VirtualNetwork --destination-address-prefixes VirtualNetwork --destination-port-ranges 443 -o none
az network vnet create -g $rgApp2 -n $app2Vnet -l $loc --address-prefixes 10.5.0.0/16 --tags $tags -o none
az network vnet subnet create -g $rgApp2 --vnet-name $app2Vnet -n snet-aks --address-prefixes 10.5.0.0/22 --route-table rt-app2 -o none
az network vnet subnet create -g $rgApp2 --vnet-name $app2Vnet -n snet-apim --address-prefixes 10.5.4.0/27 --network-security-group nsg-app2-apim -o none
az network vnet subnet create -g $rgApp2 --vnet-name $app2Vnet -n snet-appsvc-int --address-prefixes 10.5.4.64/26 --route-table rt-app2 --delegations Microsoft.Web/serverFarms -o none
az network vnet subnet create -g $rgApp2 --vnet-name $app2Vnet -n snet-pe --address-prefixes 10.5.5.0/24 -o none
```

> [!NOTE]
> API Management (APIM) in a VNet needs inbound TCP 3443 from the **ApiManagement** service tag and TCP 6390 from the Azure load balancer. These are Microsoft requirements.
>
> Demo simplification: the APIM subnet has **no** route to the FortiGate, so APIM uses Azure’s own outbound path for its control-plane traffic. In production, APIM is force-tunnelled to the FortiGate with an extra route for the ApiManagement service tag.

## 7.3 SIEM network

**▶ Azure Cloud Shell (PowerShell) – SIEM route table, NSG, VNet and subnets**

```powershell
az network route-table create -g $rgSiem -n rt-siem -l $loc --disable-bgp-route-propagation true --tags $tags -o none
az network route-table route create -g $rgSiem --route-table-name rt-siem -n default-to-fortigate --address-prefix 0.0.0.0/0 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtEdgeIp -o none
az network route-table route create -g $rgSiem --route-table-name rt-siem -n onprem-to-fortigate-vpn --address-prefix 172.16.0.0/12 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtVpnIp -o none
az network nsg create -g $rgSiem -n nsg-siem -l $loc --tags $tags -o none
az network nsg rule create -g $rgSiem --nsg-name nsg-siem -n Allow-Syslog --priority 100 --direction Inbound --access Allow --protocol Udp --source-address-prefixes 10.0.0.0/8 172.16.0.0/12 --destination-address-prefixes 10.6.8.4 --destination-port-ranges 5514 -o none
az network nsg rule create -g $rgSiem --nsg-name nsg-siem -n Allow-ClickHouse-Grafana --priority 110 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes 10.6.8.0/24 10.6.1.64/27 --destination-port-ranges 8123 9000 3000 -o none
az network nsg rule create -g $rgSiem --nsg-name nsg-siem -n Allow-SSH-Bastion --priority 120 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes 10.6.2.0/26 --destination-port-ranges 22 -o none
az network nsg rule create -g $rgSiem --nsg-name nsg-siem -n Deny-All-Other-Inbound --priority 4000 --direction Inbound --access Deny --protocol "*" --source-address-prefixes "*" --destination-port-ranges "*" -o none
az network vnet create -g $rgSiem -n $siemVnet -l $loc --address-prefixes 10.6.8.0/22 --tags $tags -o none
az network vnet subnet create -g $rgSiem --vnet-name $siemVnet -n snet-siem --address-prefixes 10.6.8.0/24 --route-table rt-siem --network-security-group nsg-siem -o none
az network vnet subnet create -g $rgSiem --vnet-name $siemVnet -n snet-pe --address-prefixes 10.6.9.0/24 -o none
```

## 7.4 Peer the spokes with the hub

Peering is created **in both directions** (hub → spoke and spoke → hub). "Allow forwarded traffic" lets packets that the FortiGate forwards (for example from on-premises) enter the spoke.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$hubId  = az network vnet show -g $rgHub  -n $hubVnet  --query id -o tsv
$app1Id = az network vnet show -g $rgApp1 -n $app1Vnet --query id -o tsv
$app2Id = az network vnet show -g $rgApp2 -n $app2Vnet --query id -o tsv
$siemId = az network vnet show -g $rgSiem -n $siemVnet --query id -o tsv
az network vnet peering create -g $rgHub  -n peer-hub-to-app1 --vnet-name $hubVnet  --remote-vnet $app1Id --allow-vnet-access true --allow-forwarded-traffic true -o none
az network vnet peering create -g $rgApp1 -n peer-app1-to-hub --vnet-name $app1Vnet --remote-vnet $hubId  --allow-vnet-access true --allow-forwarded-traffic true -o none
az network vnet peering create -g $rgHub  -n peer-hub-to-app2 --vnet-name $hubVnet  --remote-vnet $app2Id --allow-vnet-access true --allow-forwarded-traffic true -o none
az network vnet peering create -g $rgApp2 -n peer-app2-to-hub --vnet-name $app2Vnet --remote-vnet $hubId  --allow-vnet-access true --allow-forwarded-traffic true -o none
az network vnet peering create -g $rgHub  -n peer-hub-to-siem --vnet-name $hubVnet  --remote-vnet $siemId --allow-vnet-access true --allow-forwarded-traffic true -o none
az network vnet peering create -g $rgSiem -n peer-siem-to-hub --vnet-name $siemVnet --remote-vnet $hubId  --allow-vnet-access true --allow-forwarded-traffic true -o none
az network vnet peering list -g $rgHub --vnet-name $hubVnet -o table --query "[].{Name:name, State:peeringState, Sync:peeringSyncLevel}"
```

> **✅ Check:** Three peerings are listed with **State = Connected** and **Sync = FullyInSync**.

## 7.5 Private DNS zones

A **private endpoint** gives an Azure PaaS service (for example Azure SQL) a private IP inside your VNet. A **private DNS zone** makes the normal service name (for example `sql-lz-demo-xxx.database.windows.net`) resolve to that private IP from inside the network. You create one zone per service type and link it to every VNet.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$hubId  = az network vnet show -g $rgHub  -n $hubVnet  --query id -o tsv
$app1Id = az network vnet show -g $rgApp1 -n $app1Vnet --query id -o tsv
$app2Id = az network vnet show -g $rgApp2 -n $app2Vnet --query id -o tsv
$siemId = az network vnet show -g $rgSiem -n $siemVnet --query id -o tsv
$vnetIds = @{ "hub" = $hubId; "app1" = $app1Id; "app2" = $app2Id; "siem" = $siemId }
$zones = "privatelink.database.windows.net","privatelink.vaultcore.azure.net","privatelink.azurewebsites.net","privatelink.servicebus.windows.net","azure-api.net"
foreach ($z in $zones) {
  az network private-dns zone create -g $rgMgmt -n $z --tags $tags -o none
  foreach ($k in $vnetIds.Keys) { az network private-dns link vnet create -g $rgMgmt -z $z -n "link-$k" -v $vnetIds[$k] -e false -o none }
}
az network private-dns zone list -g $rgMgmt -o table --query "[].{Zone:name, Links:numberOfVirtualNetworkLinks}"
```

> **✅ Check:** 5 zones are listed, each with **Links = 4**.

> [!WARNING]
> The zone **azure-api.net** is needed for the internal API Management instance. While it is linked, **all** \*.azure-api.net names resolve through this zone inside these VNets. That is fine in this isolated demo; in production use the API Management custom-domain approach agreed with Contoso.

> [!NOTE]
> Each spoke route table now has two routes: 0.0.0.0/0 → 10.6.0.68 (internal load balancer of the edge FortiGate pair) and 172.16.0.0/12 → 10.6.0.132 (VPN FortiGate).

---

<sub>[← 6. Phase 3 – FortiGate base configuration, HA cluster, Bastion and jump VM](06-phase-03-fortigate-ha-bastion-jump.md) · [Contents](README.md) · [8. Phase 5 – App1: web server, Azure SQL and Key Vault →](08-phase-05-app1-sql-keyvault.md)</sub>
