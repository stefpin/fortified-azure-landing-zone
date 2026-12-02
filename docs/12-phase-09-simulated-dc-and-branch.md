<sub>[← 11. Phase 8 – SIEM with ClickHouse](11-phase-08-siem-clickhouse.md) · [Contents](README.md) · [13. Phase 10 – SD-WAN, IPsec and static routes →](13-phase-10-sdwan-ipsec.md)</sub>

# 12. Phase 9 – Simulated on-premises data centre and branch

Contoso's real data centre and branches connect to Azure over the internet with FortiGate SD-WAN. The demo simulates them in another Azure region (Southeast Asia), so the traffic really crosses the internet. You create the DC FortiGate with its two "ISP" links, build the branch and create one small server at each site.

> [!NOTE]
> The simulated sites have no VNet peering to Indonesia Central. They reach Azure only through IPsec tunnels over the internet, exactly like a real site.

## 12.1 Create the DC network and the DC FortiGate

The simulated data centre gets its own VNet in Southeast Asia: a WAN subnet for the FortiGate (its port1 is the
"ISP 1" link) and a LAN subnet whose route table sends everything to the FortiGate. The commands follow the same
pattern as the branch in [sections 12.3](#123-branch-network) to 12.5.

> **📍 Where:** Azure Cloud Shell (PowerShell) – variables block loaded

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az network nsg create -g $rgSim -n nsg-sim-dc-wan -l $locSim --tags $tags -o none
az network nsg create -g $rgSim -n nsg-sim-dc-lan -l $locSim --tags $tags -o none
az network route-table create -g $rgSim -n rt-sim-dc-lan -l $locSim --disable-bgp-route-propagation true --tags $tags -o none
az network route-table route create -g $rgSim --route-table-name rt-sim-dc-lan -n default-to-dc-fgt --address-prefix 0.0.0.0/0 --next-hop-type VirtualAppliance --next-hop-ip-address 172.16.10.4 -o none
az network vnet create -g $rgSim -n $dcVnet -l $locSim --address-prefixes 172.16.10.0/23 --tags $tags -o none
az network vnet subnet create -g $rgSim --vnet-name $dcVnet -n snet-dc-wan --address-prefixes 172.16.10.0/27 --network-security-group nsg-sim-dc-wan -o none
az network vnet subnet create -g $rgSim --vnet-name $dcVnet -n snet-dc-lan --address-prefixes 172.16.11.0/24 --route-table rt-sim-dc-lan --network-security-group nsg-sim-dc-lan -o none
az network public-ip create -g $rgSim -n pip-dc-wan -l $locSim --sku Standard --allocation-method Static --tags $tags -o none
az network nic create -g $rgSim -n nic-dc-fgt -l $locSim --vnet-name $dcVnet --subnet snet-dc-wan --private-ip-address 172.16.10.4 --public-ip-address pip-dc-wan --ip-forwarding true --accelerated-networking true --tags $tags -o none
az vm create -g $rgSim -n vm-lz-dc-fgt -l $locSim --image $fgtImage --size $fgtSize --nics nic-dc-fgt --admin-username fgtadmin --admin-password $fgtPass --authentication-type password --security-type Standard --tags $tags -o table
az vm boot-diagnostics enable -g $rgSim -n vm-lz-dc-fgt -o none
$dcIsp1 = az network public-ip show -g $rgSim -n pip-dc-wan --query ipAddress -o tsv
"DC_ISP1_PIP = $dcIsp1"
```

> **✅ Check:** The VM is created and DC_ISP1_PIP is printed. Write it into ENVIRONMENT.txt.

Then activate the licence and prepare the FortiGate:

1. Follow [section 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console) on the serial console of **vm-lz-dc-fgt**, with **FortiCloud account 1** (skip step 4 – the DC
   FortiGate has its own public IP).
2. Clear the console history with the commands of [section 12.5](#125-activate-the-branch-licence-and-clean-the-serial-console), but with `$vm = "vm-lz-dc-fgt"`.
3. Paste the prep block from [section 6.1](06-phase-03-fortigate-ha-bastion-jump.md#61-prepare-every-fortigate-delete-unused-default-interfaces) with the hostname changed to **LZ-DC-FGT**.

> **✅ Check:** `get system status` on the DC serial console shows **License Status: Valid** and the hostname
> **LZ-DC-FGT**.

> **💡 Why:** The DC FortiGate starts with one network card. [Section 12.2](#122-add-the-second-isp-link-to-the-dc-fortigate) adds the second one ("ISP 2"); Azure can add
> a network card only while the VM is stopped, which is why the FortiGate is created first.

## 12.2 Add the second "ISP" link to the DC FortiGate

> **📍 Where:** Azure Cloud Shell (PowerShell) – variables block loaded

**▶ Azure Cloud Shell (PowerShell) – the FortiGate is stopped for about 3 minutes**

```powershell
az network nsg create -g $rgSim -n nsg-sim-dc-isp2 -l $locSim --tags $tags -o none
az network nsg rule create -g $rgSim --nsg-name nsg-sim-dc-wan -n Allow-DC-LAN-Transit --priority 300 --direction Inbound --access Allow --protocol "*" --source-address-prefixes 172.16.11.0/24 --destination-port-ranges "*" -o none
az network nsg rule create -g $rgSim --nsg-name nsg-sim-dc-wan -n Allow-Transit-To-DC-LAN --priority 300 --direction Outbound --access Allow --protocol "*" --destination-address-prefixes 172.16.11.0/24 --destination-port-ranges "*" -o none
az network vnet subnet create -g $rgSim --vnet-name $dcVnet -n snet-dc-isp2 --address-prefixes 172.16.10.32/27 --network-security-group nsg-sim-dc-isp2 -o none
az network public-ip create -g $rgSim -n pip-dc-isp2 -l $locSim --sku Standard --allocation-method Static --tags $tags -o none
az network nic create -g $rgSim -n nic-dc-fgt-isp2 -l $locSim --vnet-name $dcVnet --subnet snet-dc-isp2 --private-ip-address 172.16.10.36 --public-ip-address pip-dc-isp2 --ip-forwarding true --accelerated-networking true --tags $tags -o none
az vm deallocate -g $rgSim -n vm-lz-dc-fgt -o none
az vm nic add -g $rgSim --vm-name vm-lz-dc-fgt --nics nic-dc-fgt-isp2 -o none
az vm start -g $rgSim -n vm-lz-dc-fgt -o none
$dcIsp1 = az network public-ip show -g $rgSim -n pip-dc-wan  --query ipAddress -o tsv
$dcIsp2 = az network public-ip show -g $rgSim -n pip-dc-isp2 --query ipAddress -o tsv
"DC_ISP1_PIP = $dcIsp1"; "DC_ISP2_PIP = $dcIsp2"
az vm show -g $rgSim -n vm-lz-dc-fgt --query "networkProfile.networkInterfaces[].id" -o tsv
```

> **✅ Check:** Two public IPs are printed (ISP 1 is &lt;DC_ISP1_PIP&gt;) and the VM lists two network cards, nic-dc-fgt first. Write &lt;DC_ISP2_PIP&gt; into ENVIRONMENT.txt.

> **💡 Why:** The DC server's traffic passes the DC FortiGate's port1 subnet, and a network security group's default rules only allow traffic between VNet addresses. The two transit rules let the DC LAN's traffic to Azure, the branch and the internet in, and traffic for the DC LAN out. The FortiGate decides what is allowed.

## 12.3 Branch network

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az network nsg create -g $rgSim -n nsg-sim-br-wan -l $locSim --tags $tags -o none
az network nsg rule create -g $rgSim --nsg-name nsg-sim-br-wan -n Allow-Branch-LAN-Transit --priority 300 --direction Inbound --access Allow --protocol "*" --source-address-prefixes 172.16.21.0/24 --destination-port-ranges "*" -o none
az network nsg rule create -g $rgSim --nsg-name nsg-sim-br-wan -n Allow-Transit-To-Branch-LAN --priority 300 --direction Outbound --access Allow --protocol "*" --destination-address-prefixes 172.16.21.0/24 --destination-port-ranges "*" -o none
az network nsg create -g $rgSim -n nsg-sim-br-lan -l $locSim --tags $tags -o none
az network route-table create -g $rgSim -n rt-sim-br-lan -l $locSim --disable-bgp-route-propagation true --tags $tags -o none
az network route-table route create -g $rgSim --route-table-name rt-sim-br-lan -n default-to-br-fgt --address-prefix 0.0.0.0/0 --next-hop-type VirtualAppliance --next-hop-ip-address 172.16.20.4 -o none
az network vnet create -g $rgSim -n $brVnet -l $locSim --address-prefixes 172.16.20.0/23 --tags $tags -o none
az network vnet subnet create -g $rgSim --vnet-name $brVnet -n snet-br-wan --address-prefixes 172.16.20.0/27 --network-security-group nsg-sim-br-wan -o none
az network vnet subnet create -g $rgSim --vnet-name $brVnet -n snet-br-lan --address-prefixes 172.16.21.0/24 --route-table rt-sim-br-lan --network-security-group nsg-sim-br-lan -o none
az network public-ip create -g $rgSim -n pip-br-wan -l $locSim --sku Standard --allocation-method Static --tags $tags -o none
az network nic create -g $rgSim -n nic-br-fgt -l $locSim --vnet-name $brVnet --subnet snet-br-wan --private-ip-address 172.16.20.4 --public-ip-address pip-br-wan --ip-forwarding true --accelerated-networking true --tags $tags -o none
$brWan = az network public-ip show -g $rgSim -n pip-br-wan --query ipAddress -o tsv
"BRANCH_PIP = $brWan"
```

> **✅ Check:** BRANCH_PIP is printed. Write it into ENVIRONMENT.txt.

## 12.4 Create the branch FortiGate VM

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az vm create -g $rgSim -n vm-lz-br-fgt -l $locSim --image $fgtImage --size $fgtSize --nics nic-br-fgt --admin-username fgtadmin --admin-password $fgtPass --authentication-type password --security-type Standard --tags $tags -o table
az vm boot-diagnostics enable -g $rgSim -n vm-lz-br-fgt -o none
```

> [!NOTE]
> The branch VM has no availability zone: zone 3 in Southeast Asia was blocked for the test subscription and a single VM doesn't need one. Standard_F1als_v7 was available in Southeast Asia on 19–20 Nov 2026.

## 12.5 Activate the branch licence and clean the serial console

1. Follow [section 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console) on the serial console of **vm-lz-br-fgt**, with **FortiCloud account 4** (skip step 4 – the branch FortiGate has its own public IP).
2. Then clear the console history (the same procedure as [section 5.6](05-phase-02-hub-network.md#56-remove-the-forticloud-login-from-the-serial-console)):

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$vm = "vm-lz-br-fgt"
az vm boot-diagnostics disable -g $rgSim -n $vm -o none
az vm deallocate -g $rgSim -n $vm -o none
az vm boot-diagnostics enable -g $rgSim -n $vm -o none
az vm start -g $rgSim -n $vm -o none
```

> **✅ Check:** The branch serial console starts with fresh boot messages, and get system status shows License Status: Valid.

## 12.6 Base configuration of the DC and branch FortiGates

The DC and branch FortiGates are managed only through their serial consoles. Paste each block separately and wait for the prompt.

> [!NOTE]
> Opening the DC or branch FortiGate's web admin page through a VPN tunnel does not work in this demo: in a test on 20 Nov 2026 the connection reached the FortiGate, but the FortiGate reset it as soon as the browser started the HTTPS session ([Appendix F](appendix-f-free-licence-test-results.md)). Use the serial console.

### Branch FortiGate – prep block

> **📍 Where:** Serial console of vm-lz-br-fgt

Paste the prep block from [section 6.1](06-phase-03-fortigate-ha-bastion-jump.md#61-prepare-every-fortigate-delete-unused-default-interfaces) with the hostname changed to **LZ-BR-FGT**.

### DC FortiGate – interfaces, addresses and LAN route

> **📍 Where:** Serial console of vm-lz-dc-fgt (Azure Portal › Virtual machines › vm-lz-dc-fgt › Help › Serial console)

**▶ FortiGate serial console – DC FortiGate, block 12-A**

```text
config system settings
    set auxiliary-session enable
end
config system interface
    edit "port1"
        set alias "ISP1-and-LAN"
        set allowaccess ping
    next
    edit "port2"
        set alias "ISP2"
        set mode static
        set ip 172.16.10.36 255.255.255.224
        set allowaccess ping
    next
end
```

**▶ FortiGate serial console – DC FortiGate, block 12-B**

```text
config firewall address
    edit "net-dc"
        set subnet 172.16.10.0 255.255.254.0
    next
    edit "net-branch"
        set subnet 172.16.20.0 255.255.254.0
    next
    edit "net-azure"
        set subnet 10.4.0.0 255.252.0.0
    next
end
config router static
    edit 3
        set gateway 172.16.10.33
        set device "port2"
        set distance 5
        set priority 10
        set comment "ISP 2: backup default route (Azure gives secondary NICs no DHCP gateway)"
    next
end
```

**▶ FortiGate serial console – DC FortiGate, block 12-C**

```text
config firewall policy
    edit 3
        set name "dc-lan-to-internet"
        set srcintf "port1"
        set dstintf "port1" "port2"
        set action accept
        set srcaddr "net-dc"
        set dstaddr "all"
        set schedule "always"
        set service "ALL"
        set nat enable
        set logtraffic all
    next
end
get router info routing-table all
```

> **✅ Check:** The routing table shows two default routes – via 172.16.10.1 (port1, learned by DHCP) and via 172.16.10.33 (port2, priority 10). To test ISP 2 alone: execute ping-options interface port2, then execute ping 8.8.8.8 (replies expected), then execute ping-options reset.

> **💡 Why:** Azure gives a VM's second network card an address by DHCP but no default gateway, so port2 gets its fixed address and a route of its own. Both default routes have distance 5; the lower priority keeps port1 (ISP 1) preferred, and port2 stays ready for the ISP 2 tunnel ([chapter 13](13-phase-10-sdwan-ipsec.md)).
>
> The DC LAN 172.16.11.0/24 isn't on its own FortiGate network card: the Azure route table sends the LAN's traffic to port1, and the FortiGate reaches the LAN through port1's default route, because port1 is preferred.
>
> auxiliary-session lets the FortiGate accept replies that come back over a different link than the request used, which makes SD-WAN failover smoother.

### Branch FortiGate – interface, addresses and internet policy

> **📍 Where:** Serial console of vm-lz-br-fgt

**▶ FortiGate serial console – branch FortiGate, block 12-D**

```text
config system interface
    edit "port1"
        set alias "WAN-and-LAN"
        set allowaccess ping
    next
end
config firewall address
    edit "net-branch"
        set subnet 172.16.20.0 255.255.254.0
    next
    edit "net-dc"
        set subnet 172.16.10.0 255.255.254.0
    next
    edit "net-azure"
        set subnet 10.4.0.0 255.252.0.0
    next
end
```

**▶ FortiGate serial console – branch FortiGate, block 12-E**

```text
config firewall policy
    edit 3
        set name "br-lan-to-internet"
        set srcintf "port1"
        set dstintf "port1"
        set action accept
        set srcaddr "net-branch"
        set dstaddr "all"
        set schedule "always"
        set service "ALL"
        set nat enable
        set logtraffic all
    next
end
```

## 12.7 Create the simulated servers

Create the servers **after [section 12.6](#126-base-configuration-of-the-dc-and-branch-fortigates), because they download nginx through their FortiGate at first boot.**

**▶ Azure Cloud Shell (PowerShell)**

```powershell
@'
#cloud-config
package_update: true
packages:
  - nginx
  - traceroute
runcmd:
  - echo "<h1>LZ Demo - simulated DC server (172.16.11.10)</h1>" > /var/www/html/index.html
'@ | Set-Content -Path ./cloud-init-dc.txt
@'
#cloud-config
package_update: true
packages:
  - nginx
  - traceroute
runcmd:
  - echo "<h1>LZ Demo - simulated branch server (172.16.21.10)</h1>" > /var/www/html/index.html
'@ | Set-Content -Path ./cloud-init-br.txt
$dcLanId = az network vnet subnet show -g $rgSim --vnet-name $dcVnet -n snet-dc-lan --query id -o tsv
$brLanId = az network vnet subnet show -g $rgSim --vnet-name $brVnet -n snet-br-lan --query id -o tsv
az vm create -g $rgSim -n vm-lz-dc-srv -l $locSim --image Canonical:ubuntu-24_04-lts:server:latest --size Standard_B2ats_v2 --subnet $dcLanId --private-ip-address 172.16.11.10 --public-ip-address "" --nsg "" --admin-username $vmUser --admin-password $vmPass --authentication-type password --custom-data ./cloud-init-dc.txt --tags $tags -o table
az vm create -g $rgSim -n vm-lz-br-srv -l $locSim --image Canonical:ubuntu-24_04-lts:server:latest --size Standard_B2ats_v2 --subnet $brLanId --private-ip-address 172.16.21.10 --public-ip-address "" --nsg "" --admin-username $vmUser --admin-password $vmPass --authentication-type password --custom-data ./cloud-init-br.txt --tags $tags -o table
```

## 12.8 Test the servers

> **📍 Where:** Serial console of vm-lz-dc-fgt (the servers have no public IP; you reach them from their FortiGate)

**▶ FortiGate serial console – DC FortiGate**

```text
execute ping 172.16.11.10
execute ssh azureuser@172.16.11.10
```

Type `yes` if asked to trust the host key, then enter your `$vmPass`. You are now in the **simulated server shell**. Run:

**▶ Simulated server shell – vm-lz-dc-srv (via execute ssh)**

```bash
curl -s http://localhost
curl -sI https://www.microsoft.com | head -1
exit
```

> **✅ Check:** The first command prints the DC server page; the second prints an **HTTP/2 200** (or HTTP/1.1 200) line, which proves internet access through the DC FortiGate.
>
> Repeat on the branch FortiGate with `execute ssh azureuser@172.16.21.10`.

> [!TIP]
> If the page is missing (cloud-init ran before the FortiGate was ready), run on the server: `sudo apt-get update && sudo apt-get install -y nginx traceroute` and then create the page with `echo "<h1>DC server</h1>" | sudo tee /var/www/html/index.html`.

---

<sub>[← 11. Phase 8 – SIEM with ClickHouse](11-phase-08-siem-clickhouse.md) · [Contents](README.md) · [13. Phase 10 – SD-WAN, IPsec and static routes →](13-phase-10-sdwan-ipsec.md)</sub>
