<sub>[← 4. Phase 1 – Foundation](04-phase-01-foundation.md) · [Contents](README.md) · [6. Phase 3 – FortiGate base configuration, HA cluster, Bastion and jump VM →](06-phase-03-fortigate-ha-bastion-jump.md)</sub>

# 5. Phase 2 – Hub network, load balancers and the hub FortiGates

You now build the hub network, the two load balancers of the edge pair, the two edge FortiGates and the VPN FortiGate, activate their free licences and remove the FortiCloud login from the serial console.

## 5.1 What you are about to build

| Item | Edge FortiGate A | Edge FortiGate B | VPN FortiGate |
|---|---|---|---|
| VM name / hostname | vm-lz-hub-edge-a / LZ-HUB-EDGE-A | vm-lz-hub-edge-b / LZ-HUB-EDGE-B | vm-lz-hub-vpn / LZ-HUB-VPN |
| Availability zone | 1 | 2 | 1 |
| Free licence | FortiCloud account 2 | FortiCloud account 5 | FortiCloud account 3 |
| port1 | 10.6.0.4 (snet-fgt-hasync) – HA heartbeat only | 10.6.0.5 (snet-fgt-hasync) – HA heartbeat only | 10.6.0.132 (snet-fgt-vpn) – all traffic |
| port2 | 10.6.0.69 (snet-fgt-internal) – all traffic | 10.6.0.70 (snet-fgt-internal) – all traffic | – |
| Public IP | None – the public load balancer owns &lt;EDGE_PIP&gt; | None | pip-lz-hub-vpn = &lt;VPN_PIP&gt; (site tunnels) |
| Role | Active unit: internet edge, web publishing, spoke-to-spoke, egress, FortiClient | Passive unit: takes over when A fails | IPsec / SD-WAN hub for the DC and branch |
| Azure next hop for | 0.0.0.0/0, through the internal load balancer 10.6.0.68 (whichever unit is active) | (same) | 172.16.0.0/12 (on-premises) |

| Load balancer | Front end | Rules | Back end |
|---|---|---|---|
| lb-lz-edge-int (internal, Standard) | 10.6.0.68 in snet-fgt-internal | ha-ports: every protocol and port, floating IP off | port2 of edge A and B |
| lb-lz-edge-ext (public, Standard) | pip-lz-hub-edge = &lt;EDGE_PIP&gt; | web-80 and web-8080 (TCP, floating IP on); ike-500 and ike-4500 (UDP, floating IP off); an outbound rule for internet access | port2 of edge A and B |
| Both | – | Health check TCP 8008 every 5 seconds: 2 answers = Up, 2 misses = Down | – |

> **💡 Why:** A free FortiGate allows only 3 interfaces, 3 policies and 3 static routes, and its 1-vCPU size takes at most two network cards. Splitting the hub into an edge pair and a VPN FortiGate keeps each FortiGate inside those limits ([section 2.6](02-what-you-will-build.md#26-how-the-design-fits-the-free-licence)).
>
> The HA heartbeat needs a network card of its own: in the test on 20 Nov 2026 FortiOS moved the heartbeat port into a hidden HA domain without routing. So each edge FortiGate sends and receives all traffic on port2 (Figure 2).

## 5.2 Hub network, NSGs and route table

> **📍 Where:** Azure Cloud Shell (PowerShell) – variables block loaded; $clientPip must not be empty ([section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop))

**▶ Azure Cloud Shell (PowerShell)**

```powershell
# Network security groups
az network nsg create -g $rgHub -n nsg-hub-fgt-hasync -l $loc --tags $tags -o none
az network nsg create -g $rgHub -n nsg-hub-fgt-int -l $loc --tags $tags -o none
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fgt-int -n Allow-Web-From-Client --priority 200 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes $clientPip --destination-port-ranges 80 8080 -o none
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fgt-int -n Allow-IPsec-From-Client --priority 210 --direction Inbound --access Allow --protocol Udp --source-address-prefixes $clientPip --destination-port-ranges 500 4500 -o none
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fgt-int -n Allow-Azure-Transit --priority 300 --direction Inbound --access Allow --protocol "*" --source-address-prefixes 10.4.0.0/14 --destination-port-ranges "*" -o none
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fgt-int -n Allow-Transit-To-Azure --priority 300 --direction Outbound --access Allow --protocol "*" --destination-address-prefixes 10.4.0.0/14 --destination-port-ranges "*" -o none
az network nsg create -g $rgHub -n nsg-hub-fgt-vpn -l $loc --tags $tags -o none
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fgt-vpn -n Allow-Azure-To-OnPrem --priority 300 --direction Inbound --access Allow --protocol "*" --source-address-prefixes 10.4.0.0/14 --destination-address-prefixes 172.16.0.0/12 --destination-port-ranges "*" -o none
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fgt-vpn -n Allow-OnPrem-To-Azure --priority 300 --direction Outbound --access Allow --protocol "*" --source-address-prefixes 172.16.0.0/12 --destination-address-prefixes 10.4.0.0/14 --destination-port-ranges "*" -o none
az network nsg create -g $rgHub -n nsg-hub-fwb -l $loc --tags $tags -o none
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fwb -n Allow-Web-To-FortiWeb --priority 100 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes "*" --destination-address-prefixes 10.6.1.32/27 --destination-port-ranges 80 8080 -o none
az network nsg create -g $rgHub -n nsg-hub-mgmt -l $loc --tags $tags -o none
# Route table for the hub subnets behind the FortiGates
az network route-table create -g $rgHub -n rt-hub-to-fgt -l $loc --disable-bgp-route-propagation true --tags $tags -o none
az network route-table route create -g $rgHub --route-table-name rt-hub-to-fgt -n default-to-edge --address-prefix 0.0.0.0/0 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtEdgeIp -o none
az network route-table route create -g $rgHub --route-table-name rt-hub-to-fgt -n onprem-to-vpn --address-prefix 172.16.0.0/12 --next-hop-type VirtualAppliance --next-hop-ip-address $fgtVpnIp -o none
# Hub VNet and subnets
az network vnet create -g $rgHub -n $hubVnet -l $loc --address-prefixes 10.6.0.0/22 --tags $tags -o none
az network vnet subnet create -g $rgHub --vnet-name $hubVnet -n snet-fgt-hasync --address-prefixes 10.6.0.0/26 --network-security-group nsg-hub-fgt-hasync --default-outbound-access false -o none
az network vnet subnet create -g $rgHub --vnet-name $hubVnet -n snet-fgt-internal --address-prefixes 10.6.0.64/26 --network-security-group nsg-hub-fgt-int -o none
az network vnet subnet create -g $rgHub --vnet-name $hubVnet -n snet-fgt-vpn --address-prefixes 10.6.0.128/26 --network-security-group nsg-hub-fgt-vpn -o none
az network vnet subnet create -g $rgHub --vnet-name $hubVnet -n snet-fwb --address-prefixes 10.6.1.32/27 --route-table rt-hub-to-fgt --network-security-group nsg-hub-fwb -o none
az network vnet subnet create -g $rgHub --vnet-name $hubVnet -n snet-mgmt --address-prefixes 10.6.1.64/27 --route-table rt-hub-to-fgt --network-security-group nsg-hub-mgmt -o none
az network vnet subnet create -g $rgHub --vnet-name $hubVnet -n AzureBastionSubnet --address-prefixes 10.6.2.0/26 -o none
az network vnet subnet list -g $rgHub --vnet-name $hubVnet -o table --query "[].{Name:name, Prefix:addressPrefix}"
```

> **✅ Check:** The hub VNet has 6 subnets: snet-fgt-hasync, snet-fgt-internal, snet-fgt-vpn, snet-fwb, snet-mgmt and AzureBastionSubnet. az network nsg rule list -g $rgHub --nsg-name nsg-hub-fgt-int -o table shows four rules; the two ...-From-Client rules have your &lt;CLIENT_PIP&gt; as the source.

> **💡 Why:** The three FortiGate subnets have **no** route table: a route that points back to the FortiGates would create a loop. The FortiWeb and management subnets send 0.0.0.0/0 to the edge pair (10.6.0.68) and 172.16.0.0/12 to the VPN FortiGate. The heartbeat subnet has no internet access at all.
>
> A network security group also checks the traffic that a FortiGate forwards for other machines, and its default rules only allow traffic between VNet addresses. The FortiGate subnets therefore get explicit rules: Azure ranges to anywhere (internet egress), anything to Azure (web traffic after the VIP and FortiClient users), and Azure ↔ on-premises on the VPN FortiGate. The FortiGates decide what is really allowed.
>
> Only the client VM may reach the web ports and FortiClient ports from the internet. The VPN FortiGate's IPsec rules are added in [section 13.2](13-phase-10-sdwan-ipsec.md#132-allow-ipsec-between-the-sites-network-security-groups), when the DC and branch public IPs are known.

> [!WARNING]
> If a rule command fails with an empty source address, $clientPip is empty: paste the variables block ([section 3.7](03-before-you-start.md#37-the-variables-block)) again and repeat the two ...-From-Client rule commands.

## 5.3 Public IPs, load balancers and network cards

The edge public IP belongs to the public load balancer, not to a FortiGate. Both load balancers send traffic only to the edge FortiGate that answers their health check on TCP port 8008 – the active unit.

**▶ Azure Cloud Shell (PowerShell) – public IPs and the two load balancers**

```powershell
az network public-ip create -g $rgHub -n pip-lz-hub-edge -l $loc --sku Standard --allocation-method Static --zone 1 2 3 --tags $tags -o none
az network public-ip create -g $rgHub -n pip-lz-hub-vpn  -l $loc --sku Standard --allocation-method Static --tags $tags -o none
# Internal load balancer: 10.6.0.68 = next hop of the spokes; one rule for every protocol and port (HA ports)
az network lb create -g $rgHub -n lb-lz-edge-int -l $loc --sku Standard --vnet-name $hubVnet --subnet snet-fgt-internal --private-ip-address $fgtEdgeIp --frontend-ip-name fe-int --backend-pool-name bp-edge --tags $tags -o none
az network lb probe create -g $rgHub --lb-name lb-lz-edge-int -n probe-fgt-8008 --protocol Tcp --port 8008 --interval 5 --probe-threshold 2 -o none
az network lb rule create -g $rgHub --lb-name lb-lz-edge-int -n ha-ports --protocol All --frontend-port 0 --backend-port 0 --frontend-ip fe-int --backend-pool-name bp-edge --probe-name probe-fgt-8008 --floating-ip false -o none
# Public load balancer: web ports and FortiClient in, internet access out
az network lb create -g $rgHub -n lb-lz-edge-ext -l $loc --sku Standard --public-ip-address pip-lz-hub-edge --frontend-ip-name fe-ext --backend-pool-name bp-edge --tags $tags -o none
az network lb probe create -g $rgHub --lb-name lb-lz-edge-ext -n probe-fgt-8008 --protocol Tcp --port 8008 --interval 5 --probe-threshold 2 -o none
foreach ($r in "web-80,Tcp,80,true", "web-8080,Tcp,8080,true", "ike-500,Udp,500,false", "ike-4500,Udp,4500,false") {
  $n, $p, $port, $fip = $r.Split(",")
  az network lb rule create -g $rgHub --lb-name lb-lz-edge-ext -n $n --protocol $p --frontend-port $port --backend-port $port --frontend-ip fe-ext --backend-pool-name bp-edge --probe-name probe-fgt-8008 --floating-ip $fip --disable-outbound-snat true -o none
}
az network lb outbound-rule create -g $rgHub --lb-name lb-lz-edge-ext -n outbound-internet --frontend-ip-configs fe-ext --address-pool bp-edge --protocol All --outbound-ports 10000 --idle-timeout 15 -o none
az network lb rule list -g $rgHub --lb-name lb-lz-edge-ext -o table --query "[].{Name:name, Protocol:protocol, Port:frontendPort, FloatingIP:enableFloatingIP}"
```

> **✅ Check:** The last command lists web-80 and web-8080 with FloatingIP True, and ike-500 and ike-4500 with FloatingIP False.

**▶ Azure Cloud Shell (PowerShell) – network cards (port1 = heartbeat card, port2 = traffic card)**

```powershell
foreach ($u in "a,10.6.0.4,10.6.0.69", "b,10.6.0.5,10.6.0.70") {
  $x, $hb, $int = $u.Split(",")
  az network nic create -g $rgHub -n nic-lz-edge-$x-hb  -l $loc --vnet-name $hubVnet --subnet snet-fgt-hasync --private-ip-address $hb --accelerated-networking true --tags $tags -o none
  az network nic create -g $rgHub -n nic-lz-edge-$x-int -l $loc --vnet-name $hubVnet --subnet snet-fgt-internal --private-ip-address $int --ip-forwarding true --accelerated-networking true --tags $tags -o none
  az network nic ip-config address-pool add -g $rgHub --nic-name nic-lz-edge-$x-int -n ipconfig1 --lb-name lb-lz-edge-int --address-pool bp-edge -o none
  az network nic ip-config address-pool add -g $rgHub --nic-name nic-lz-edge-$x-int -n ipconfig1 --lb-name lb-lz-edge-ext --address-pool bp-edge -o none
}
az network nic create -g $rgHub -n nic-lz-vpn -l $loc --vnet-name $hubVnet --subnet snet-fgt-vpn --private-ip-address $fgtVpnIp --public-ip-address pip-lz-hub-vpn --ip-forwarding true --accelerated-networking true --tags $tags -o none
foreach ($lb in "lb-lz-edge-int", "lb-lz-edge-ext") { "$lb pool members: " + (az network lb address-pool show -g $rgHub --lb-name $lb -n bp-edge --query "length(backendIPConfigurations)" -o tsv) }
$edgePip = az network public-ip show -g $rgHub -n pip-lz-hub-edge --query ipAddress -o tsv
$vpnPip  = az network public-ip show -g $rgHub -n pip-lz-hub-vpn  --query ipAddress -o tsv
"EDGE_PIP = $edgePip"; "VPN_PIP = $vpnPip"
```

> **✅ Check:** Both load balancers report 2 pool members, and two public IPs are printed. Write them into ENVIRONMENT.txt as &lt;EDGE_PIP&gt; and &lt;VPN_PIP&gt;.

> **💡 Why:** **Floating IP** (web ports): the public load balancer delivers web traffic with its original destination &lt;EDGE_PIP&gt;, so the FortiGate VIP listens on &lt;EDGE_PIP&gt; itself ([section 6.6](06-phase-03-fortigate-ha-bastion-jump.md#66-edge-fortigate-configuration)). The FortiClient ports use normal translation to port2's own address.
>
> **HA ports** (internal load balancer): one rule forwards every protocol and port – what a firewall next hop needs. Azure documents this combination of one internal HA-ports load balancer and one public load balancer on the same back end.
>
> **Outbound rule**: both edge FortiGates reach the internet through &lt;EDGE_PIP&gt; – for their licence check and for the spokes' internet traffic. IP forwarding is enabled only on the traffic cards.

> [!NOTE]
> Azure's outbound translation carries TCP and UDP but **not ping (ICMP)**. From now on a ping from Azure to an internet address fails even when internet access works – test with a browser or curl instead.
>
> Until [chapter 6](06-phase-03-fortigate-ha-bastion-jump.md) no FortiGate answers the health check, so the load balancers show both FortiGates as Down. That is expected.

## 5.4 Create the three FortiGate VMs

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az vm create -g $rgHub -n vm-lz-hub-edge-a -l $loc --image $fgtImage --size $fgtSize --zone 1 --nics nic-lz-edge-a-hb nic-lz-edge-a-int --admin-username fgtadmin --admin-password $fgtPass --authentication-type password --security-type Standard --tags $tags -o table
az vm boot-diagnostics enable -g $rgHub -n vm-lz-hub-edge-a -o none
az vm create -g $rgHub -n vm-lz-hub-edge-b -l $loc --image $fgtImage --size $fgtSize --zone 2 --nics nic-lz-edge-b-hb nic-lz-edge-b-int --admin-username fgtadmin --admin-password $fgtPass --authentication-type password --security-type Standard --tags $tags -o table
az vm boot-diagnostics enable -g $rgHub -n vm-lz-hub-edge-b -o none
az vm create -g $rgHub -n vm-lz-hub-vpn -l $loc --image $fgtImage --size $fgtSize --zone 1 --nics nic-lz-vpn --admin-username fgtadmin --admin-password $fgtPass --authentication-type password --security-type Standard --tags $tags -o table
az vm boot-diagnostics enable -g $rgHub -n vm-lz-hub-vpn -o none
az vm list -g $rgHub -d -o table --query "[].{Name:name, Size:hardwareProfile.vmSize, Zone:zones[0], Power:powerState}"
```

> **✅ Check:** The three FortiGates show VM running and the size you chose (Standard_F1als_v7, or Standard_D1pls_v7 with the ARM64 fallback of [section 3.6](03-before-you-start.md#36-check-that-the-1-vcpu-fortigate-size-can-be-created)): edge A and the VPN FortiGate in zone 1, edge B in zone 2.

> [!WARNING]
> If a VM fails with **AllocationFailed**, Azure has no free 1-vCPU hardware in that zone right now. Delete the failed VM (az vm delete -g $rgHub -n &lt;VM name&gt; --yes; the network cards stay), then run its two lines again with the other zone (1 or 2), then without --zone. Keep the two edge FortiGates in different zones if you can – that is what the HA demo shows. Next set $fgtSize = "Standard_F1alds_v7" and try again. If that fails too, use the ARM64 fallback of [section 3.6](03-before-you-start.md#36-check-that-the-1-vcpu-fortigate-size-can-be-created) – the first build did.
>
> The FortiGate password must have 12+ characters with upper case, lower case, a digit and a special character (FortiOS 7.6.5 and later). Otherwise FortiOS forces a password change at the first login.

> [!NOTE]
> Boot diagnostics (with Azure-managed storage) is required by the serial console. The network card listed first becomes port1 – for the edge FortiGates that is the heartbeat card (-hb).

## 5.5 Activate the free licences on the serial console

An unlicensed FortiGate on Azure refuses management over the network, so the licence is activated on the serial console. The edge FortiGates have no public IP: they reach FortiCloud through the public load balancer's outbound rule, so they first get their port addresses and a route (step 4). You log in; the FortiCloud account owner types only the two FortiCloud lines.

> **📍 Where:** Azure Portal › Virtual machines › vm-lz-hub-edge-a (then vm-lz-hub-edge-b, then vm-lz-hub-vpn) › Help › Serial console

**▶ FortiGate serial console – edge FortiGates only, step 4 (edge B: 10.6.0.5 and 10.6.0.70)**

```text
config system interface
    edit "port1"
        set mode static
        set ip 10.6.0.4 255.255.255.192
        set allowaccess ping
    next
    edit "port2"
        set mode static
        set ip 10.6.0.69 255.255.255.192
        set allowaccess ping https ssh
    next
end
config router static
    edit 1
        set gateway 10.6.0.65
        set device "port2"
        set comment "One-arm: everything via the Azure gateway of port2"
    next
end
execute ping www.fortinet.com
```

| FortiGate | FortiCloud account | Step 4: port1 / port2 |
|---|---|---|
| vm-lz-hub-edge-a | Account 2 | 10.6.0.4 / 10.6.0.69 |
| vm-lz-hub-edge-b | Account 5 | 10.6.0.5 / 10.6.0.70 |
| vm-lz-hub-vpn | Account 3 | Skip step 4 (its public IP gives it internet access) |

1. Open the serial console of the FortiGate. Press **Enter** until the last line ends with **login:**.
2. Log in as **fgtadmin** with &lt;FGT_PASSWORD&gt;. If FortiOS asks for a new password, type the old one, then a new compliant one twice, and update ENVIRONMENT.txt.
3. Type `get system status` and press Enter. Expected: **License Status: Invalid** and **VM Resources: 1 CPU/1 allowed, … 2048 MB allowed**.
4. Edge FortiGates only: paste the block above with that unit's addresses. The last line must show an IP address for www.fortinet.com ("PING www.fortinet.com (x.x.x.x)"). The ping replies themselves time out – that is normal, because Azure's outbound translation carries no ping.
5. Hand the keyboard to the FortiCloud account owner. They type these two lines with the FortiCloud account from the table, pressing Enter after each:
   - `execute vm-license-options account-id <LZ-account-email>`
   - `execute vm-license-options account-password <LZ-account-password>`
6. Type `execute vm-license` and answer **y**. The FortiGate restarts (about 3 minutes).
7. Log in again and type `get system status`. Expected: **License Status: Valid**.
8. Repeat steps 1–7 on the next FortiGate in the table.

> **✅ Check:** All three hub FortiGates show License Status: Valid and VM Resources: 1 CPU/1 allowed.

> [!TIP]
> The password is visible while it is typed – don't type it during a screen share. If it contains a space, put it in double quotes. If it contains ?, press Ctrl+V just before typing the ? (otherwise FortiOS shows help).
>
> If the bottom of the black console area is cut off, zoom the browser out (Ctrl and -). If the page shows a 504 error, reload it.

> [!WARNING]
> If step 4 says "Unable to resolve hostname", the edge FortiGate has no internet access: check the outbound rule and the pool members ([section 5.3](#53-public-ips-load-balancers-and-network-cards)) and the route in the block. Don't start the activation before the name resolves.
>
> Never paste a FortiCloud password into a chat, an email or any document. Do [section 5.6](#56-remove-the-forticloud-login-from-the-serial-console) straight after the activations.

## 5.6 Remove the FortiCloud login from the serial console

The serial console keeps a replay of everything that was typed – including the FortiCloud email and password – and anyone with Contributor access to the subscription can read it. Switching boot diagnostics off and on is **not** enough (tested on 20 Nov 2026). The procedure below, tested on the DC FortiGate, clears both the boot log and the console replay. The licence is kept.

**▶ Azure Cloud Shell (PowerShell) – about 3 minutes per FortiGate**

```powershell
foreach ($vm in "vm-lz-hub-edge-a", "vm-lz-hub-edge-b", "vm-lz-hub-vpn") {
  az vm boot-diagnostics disable -g $rgHub -n $vm -o none
  az vm deallocate -g $rgHub -n $vm -o none
  az vm boot-diagnostics enable -g $rgHub -n $vm -o none
  az vm start -g $rgHub -n $vm -o none
  "$vm restarted with an empty serial console history"
}
```

> **✅ Check:** Open each serial console again: it starts with the boot messages of the new start and a login prompt – none of the earlier commands. After logging in, get system status still shows License Status: Valid.

> [!NOTE]
> Ask the account owner to change the FortiCloud account passwords after the activations. The licences keep working.

---

<sub>[← 4. Phase 1 – Foundation](04-phase-01-foundation.md) · [Contents](README.md) · [6. Phase 3 – FortiGate base configuration, HA cluster, Bastion and jump VM →](06-phase-03-fortigate-ha-bastion-jump.md)</sub>
