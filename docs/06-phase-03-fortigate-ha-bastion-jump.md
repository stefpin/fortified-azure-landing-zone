<sub>[← 5. Phase 2 – Hub network, load balancers and the hub FortiGates](05-phase-02-hub-network.md) · [Contents](README.md) · [7. Phase 4 – Spoke networks, peering and private DNS →](07-phase-04-spokes-peering-dns.md)</sub>

# 6. Phase 3 – FortiGate base configuration, HA cluster, Bastion and jump VM

## 6.1 Prepare every FortiGate (delete unused default interfaces)

Every new FortiGate VM contains a FortiSwitch link (**fortilink**) with a DHCP server and a Wi-Fi mesh interface (**default-mesh**). The demo doesn't use them, but after a restart they count against the 3-interface limit and would make the FortiGate lose tunnel settings ([Appendix F](appendix-f-free-licence-test-results.md)). Delete them on every FortiGate before anything else.

> **📍 Where:** Serial console of the FortiGate, logged in as fgtadmin (Azure Portal › Virtual machines › &lt;VM&gt; › Help › Serial console)

**▶ FortiGate serial console – prep block (change the hostname for each FortiGate)**

```text
config system global
    set hostname "LZ-HUB-EDGE-A"
    set admintimeout 30
end
config system dhcp server
    delete 1
end
config system ntp
    set server-mode disable
end
config system interface
    delete "fortilink"
end
config wireless-controller vap
    delete "default-mesh"
end
config log setting
    set fwpolicy-implicit-log enable
end
show system interface | grep edit
```

| FortiGate | Hostname | When |
|---|---|---|
| vm-lz-hub-edge-a | LZ-HUB-EDGE-A | Now |
| vm-lz-hub-edge-b | LZ-HUB-EDGE-B | Now |
| vm-lz-hub-vpn | LZ-HUB-VPN | Now |
| vm-lz-dc-fgt | LZ-DC-FGT | [Section 12.1](12-phase-09-simulated-dc-and-branch.md#121-create-the-dc-network-and-the-dc-fortigate) |
| vm-lz-br-fgt | LZ-BR-FGT | [Section 12.6](12-phase-09-simulated-dc-and-branch.md#126-base-configuration-of-the-dc-and-branch-fortigates) |

> **✅ Check:** The last command lists only port1 (and port2 on the edge FortiGates), naf.root, l2t.root and ssl.root – no fortilink and no default-mesh. If delete 1 reports that the entry doesn't exist, ignore it.

> [!TIP]
> To paste into the serial console, right-click in the black area and choose **Paste** (or press Ctrl+V). Paste one config … end section at a time and wait for the prompt before the next one: long pastes over a serial line can lose characters.

> [!TIP]
> Optional (new in v0.7, not applied in the first build): show Jakarta time instead of US/Pacific. Check the name with `set timezone ?` first, then paste `config system global` › `set timezone "Asia/Jakarta"` › `end`. On the edge pair change only the active unit after [section 6.2](#62-edge-fortigate-pair--health-check-and-activepassive-cluster) – the cluster copies it.
>
> [Appendix H](appendix-h-clocks-and-time-zones.md) explains every clock of the demo and the risks of changing them.

## 6.2 Edge FortiGate pair – health check and Active/Passive cluster

The two edge FortiGates now become one FGCP cluster (FortiGate Clustering Protocol). The active unit handles all traffic and copies its configuration and sessions to the passive unit over the heartbeat on port1. Only the active unit answers the load balancers' health check, so Azure sends all traffic to it. You configure each unit on its own serial console: first the blocks 6-1 and 6-2 on **both** units, then the cluster block 6-3 on **A**, then on **B**.

> **📍 Where:** Serial console of vm-lz-hub-edge-a, then of vm-lz-hub-edge-b

### Block 6-1: health-check responder (both units)

**▶ FortiGate serial console – edge A and edge B**

```text
config system probe-response
    set mode http-probe
    set http-probe-value "OK"
end
```

FortiOS asks a (y/n) question after end: type **y**. Wait for the prompt before you paste the next block.

### Block 6-2: port names, health check on port2, per-unit addresses (both units)

**▶ FortiGate serial console – edge A and edge B**

```text
config system interface
    edit "port1"
        set alias "HA-HEARTBEAT"
    next
    edit "port2"
        set alias "ALL-TRAFFIC"
        append allowaccess probe-response
    next
end
config system vdom-exception
    edit 1
        set object system.interface
    next
end
show system interface port2
```

> **✅ Check:** port2 shows the unit's own address (10.6.0.69 on A, 10.6.0.70 on B) and allowaccess ping https ssh probe-response.

### Block 6-3: the cluster (A first, then B)

**▶ FortiGate serial console – edge A (on edge B: priority 100 and unicast-hb-peerip 10.6.0.4)**

```text
config system ha
    set group-id 10
    set group-name "LZ-EDGE"
    set mode a-p
    set password <HA_PASSWORD>
    set hbdev "port1" 50
    set session-pickup enable
    set override disable
    set priority 200
    set unicast-hb enable
    set unicast-hb-peerip 10.6.0.5
end
```

1. On **edge A**, replace &lt;HA_PASSWORD&gt; (your choice, 12+ letters and digits – write it into ENVIRONMENT.txt) and paste the block. The console may pause for a few seconds while FortiOS starts HA.
2. On **edge B**, paste the same block with **set priority 100** and **set unicast-hb-peerip 10.6.0.4**.
3. Wait 2 minutes. On edge A type `get system ha status` and `diagnose sys ha checksum cluster`.
4. In Cloud Shell (variables block loaded) type `Get-LbHealth`.

> **✅ Check:** get system ha status shows Mode: HA A-P, **LZ-HUB-EDGE-A** as Primary and **LZ-HUB-EDGE-B** as Secondary, and the configuration is in sync. The checksum command shows the same numbers for both units.
>
> Get-LbHealth shows **10.6.0.69 Up** and **10.6.0.70 Down** on both load balancers.

> [!TIP]
> If edge B is still **out of sync** after 5 minutes (different checksums), type `execute ha synchronize start` on edge B's serial console and check again after 2 minutes. The first build needed this once.

> **💡 Why:** **hbdev port1** with **unicast-hb**: Azure doesn't carry the normal Layer-2 HA heartbeat, so the units send it directly to each other's port1 address. FortiOS moves the heartbeat port into a hidden HA domain, which is why port1 carries nothing else.
>
> **vdom-exception system.interface**: FGCP copies the whole configuration to the passive unit, but Azure gives A and B different port2 addresses. This exception keeps each unit's own interface settings.
>
> **override disable**: after a failover the new active unit stays active, even when the old one comes back. That avoids a second interruption. **session-pickup** copies the session table to the passive unit.

> [!WARNING]
> The two-unit cluster formed in the first build (edge B needed `execute ha synchronize start` once – [Appendix F](appendix-f-free-licence-test-results.md)). If get system ha status still shows only one member after 5 minutes, or if Get-LbHealth shows **both** addresses Up, don't continue with the cluster: run step 1 of [section 6.8](#68-fallback--standby-switch-if-the-cluster-does-not-form) on both units, continue with [sections 6.3](#63-create-azure-bastion) to 6.7 and paste the edge blocks on **both** units, then finish [section 6.8](#68-fallback--standby-switch-if-the-cluster-does-not-form).
>
> Get-LbHealth with both addresses Down means no unit answers the health check: check blocks 6-1 and 6-2 on the active unit.

> [!NOTE]
> From now on you configure the edge pair only on the **active** unit – in its GUI at http://10.6.0.68 ([section 6.5](#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui)). FGCP copies the configuration to the passive unit. Interface settings are the exception: they stay per unit.
>
> To reach the passive unit, use its serial console, or type `execute ha manage ?` in the active unit's CLI and then `execute ha manage <number> fgtadmin`. Type exit to return.

## 6.3 Create Azure Bastion

**Azure Bastion** lets you open remote desktop (RDP) or SSH sessions to VMs **inside your browser**, without giving the VMs public IP addresses.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az network public-ip create -g $rgHub -n pip-bas-lz-hub -l $loc --sku Standard --allocation-method Static --zone 1 2 3 --tags $tags -o none
az network bastion create -g $rgHub -n bas-lz-hub -l $loc --vnet-name $hubVnet --public-ip-address pip-bas-lz-hub --sku Basic --no-wait
"Bastion creation started - it takes about 10 minutes. Continue with 6.4."
```

> **✅ Check:** After about 10 minutes: `az network bastion show -g $rgHub -n bas-lz-hub --query provisioningState -o tsv` prints **Succeeded**.

## 6.4 Create the jump VM (Windows)

The **jump VM** is a small Windows server inside the hub. You will use its web browser to reach private management pages.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$mgmtSubnetId = az network vnet subnet show -g $rgHub --vnet-name $hubVnet -n snet-mgmt --query id -o tsv
az vm create -g $rgMgmt -n vm-lz-jump -l $loc --image MicrosoftWindowsServer:WindowsServer:2022-datacenter-azure-edition:latest --size Standard_B2s_v2 --zone 1 --subnet $mgmtSubnetId --private-ip-address 10.6.1.68 --public-ip-address "" --nsg "" --admin-username $vmUser --admin-password $vmPass --tags $tags -o table
```

> **✅ Check:** The output shows **privateIpAddress 10.6.1.68** and an empty **publicIpAddress**.

> [!NOTE]
> `--public-ip-address ""` and `--nsg ""` mean "no public IP" and "no NSG on the network card" (the subnet already has an NSG). This syntax works in Cloud Shell PowerShell. In Windows PowerShell 5.1 on a laptop it does not – use Cloud Shell.

## 6.5 Connect to the jump VM and open the edge FortiGate GUI

The free licence offers no usable HTTPS cipher on the hub FortiGates: in the first build (21 Nov 2026) TCP 443 answered, but every TLS handshake failed. So you first allow the web management over plain **HTTP**, only for logins from the jump VM's subnet. This is done once on the serial consoles.

### Step A – Allow HTTP management from the jump subnet (serial consoles)

> **📍 Where:** Serial console of vm-lz-hub-edge-a, then of vm-lz-hub-edge-b, then of vm-lz-hub-vpn (Azure Portal › Virtual machines › &lt;VM&gt; › Help › Serial console), logged in as fgtadmin

**▶ FortiGate serial console – edge A (the active unit; the cluster copies the global and admin settings to B)**

```text
config system global
    set admin-https-redirect disable
end
config system interface
    edit "port2"
        append allowaccess http
    next
end
config system admin
    edit "fgtadmin"
        set trusthost1 10.6.1.64 255.255.255.224
        set trusthost2 169.254.0.0 255.255.0.0
    next
end
show system interface port2
```

**▶ FortiGate serial console – edge B (interface settings are not copied by the cluster)**

```text
config system interface
    edit "port2"
        append allowaccess http
    next
end
```

**▶ FortiGate serial console – VPN FortiGate (its only network card is port1)**

```text
config system global
    set admin-https-redirect disable
end
config system interface
    edit "port1"
        append allowaccess http
    next
end
config system admin
    edit "fgtadmin"
        set trusthost1 10.6.1.64 255.255.255.224
        set trusthost2 169.254.0.0 255.255.0.0
    next
end
show system interface port1
```

> **✅ Check:** show system interface port2 (VPN FortiGate: port1) lists **allowaccess ping https ssh http** (the edge units also show probe-response).

> **💡 Why:** **trusthost1** lets the fgtadmin account log in only from the jump subnet 10.6.1.64/27. **trusthost2** (169.254.0.0/16) is the internal address range the cluster uses for `execute ha manage`. The serial console is not affected.
>
> HTTP is not encrypted, but this traffic never leaves the hub network. With full licences use HTTPS.

### Step B – Open the GUI from the jump VM

> **📍 Where:** Azure Portal › Virtual machines › **vm-lz-jump** › **Connect** › **Connect via Bastion**

1. In the Azure Portal search bar type **Virtual machines** and open it. Click **vm-lz-jump**.
1. In the left menu click **Connect** › **Connect via Bastion** (on some portal versions: **Bastion** under **Connect**).
1. Authentication Type: **VM Password**. Username: **azureuser**. VM Password: your `$vmPass`. Tick **Open in new browser tab**. Click **Connect**.
1. If the browser asks to allow clipboard access, click **Allow** (this lets you copy and paste into the VM).
1. Windows starts. Close **Server Manager** if it opens. Open **Microsoft Edge** from the taskbar.
1. In Edge, open http://10.6.0.68 (http, not https – the internal load balancer, which leads to the active edge FortiGate). The FortiGate login page appears.

> **✅ Check:** The FortiGate login page loads from the jump VM. This proves Bastion, the jump VM and the hub network work. (Internet browsing from the jump VM starts working after [section 6.6](#66-edge-fortigate-configuration).)

> [!TIP]
> To paste text into the Bastion window: copy on the client VM, click inside the Bastion window, press **Ctrl+V**. If that does not work, click the small **&gt;&gt;** arrow at the left edge of the Bastion window, paste into the **clipboard** box, then press **Ctrl+V** inside the VM.

Then log in to the active edge FortiGate:

1. Log in with **fgtadmin** and &lt;FGT_PASSWORD&gt;.
2. If setup screens appear (FortiCare registration, dashboard, firmware), choose **Later / Skip / OK** on each. Don't register: the free licence has no FortiCare support.
3. Check the hostname at the top left (LZ-HUB-EDGE-A) and **System › HA**: both members are listed, A as Primary.
4. Click the **&gt;_** icon at the top right to open the **CLI Console**. Keep this tab open for [section 6.6](#66-edge-fortigate-configuration).

> [!NOTE]
> The address 10.6.0.68 always leads to the active unit. To open one unit directly – for example in the fallback of [section 6.8](#68-fallback--standby-switch-if-the-cluster-does-not-form) – use its port2 address: http://10.6.0.69 (A) or http://10.6.0.70 (B). The passive unit of a cluster doesn't answer there; use `execute ha manage` instead ([section 6.2](#62-edge-fortigate-pair--health-check-and-activepassive-cluster)).

## 6.6 Edge FortiGate configuration

You paste five blocks into the CLI Console of the active edge FortiGate; FGCP copies them to the passive unit. Paste one block, wait until the prompt returns, then paste the next. The three firewall policies are the maximum the free licence allows.

> **📍 Where:** Jump VM › Edge › http://10.6.0.68 › &gt;_ CLI Console

### Block 6-A: address objects and the port 8080 service

**▶ FortiGate CLI Console – edge FortiGate**

```text
config firewall address
    edit "net-azure"
        set subnet 10.4.0.0 255.252.0.0
    next
    edit "net-app1"
        set subnet 10.4.0.0 255.255.0.0
    next
    edit "net-app2"
        set subnet 10.5.0.0 255.255.0.0
    next
    edit "net-vpn-users"
        set subnet 10.250.0.0 255.255.255.0
    next
    edit "net-rfc1918-10"
        set subnet 10.0.0.0 255.0.0.0
    next
    edit "net-rfc1918-172"
        set subnet 172.16.0.0 255.240.0.0
    next
    edit "net-rfc1918-192"
        set subnet 192.168.0.0 255.255.0.0
    next
end
config firewall addrgrp
    edit "net-private"
        set member "net-rfc1918-10" "net-rfc1918-172" "net-rfc1918-192"
    next
end
config firewall service custom
    edit "HTTP-8080"
        set tcp-portrange 8080
    next
end
```

### Block 6-B: VIPs that publish FortiWeb

A VIP (virtual IP) translates the destination of incoming traffic. The public load balancer uses floating IP, so web traffic reaches the active FortiGate's port2 with its original destination **&lt;EDGE_PIP&gt;**. The VIPs therefore listen on &lt;EDGE_PIP&gt; and forward ports 80 and 8080 to FortiWeb (10.6.1.36), which you create in [chapter 9](09-phase-06-fortiweb-waf.md). Replace &lt;EDGE_PIP&gt; with the address from ENVIRONMENT.txt.

**▶ FortiGate CLI Console – edge FortiGate (replace &lt;EDGE_PIP&gt;)**

```text
config firewall vip
    edit "vip-fwb-http"
        set extip <EDGE_PIP>
        set mappedip "10.6.1.36"
        set extintf "port2"
        set portforward enable
        set extport 80
        set mappedport 80
    next
    edit "vip-fwb-8080"
        set extip <EDGE_PIP>
        set mappedip "10.6.1.36"
        set extintf "port2"
        set portforward enable
        set extport 8080
        set mappedport 8080
    next
end
```

### Block 6-C: static URL filter (replaces FortiGuard web categories)

The free licence receives no FortiGuard updates, so web categories don't work. A static URL filter blocks named sites instead – here social media, a typical rule for business servers. [Section 11.9](11-phase-08-siem-clickhouse.md#119-threat-feeds-for-the-edge-fortigates-s5) later adds two threat feeds (automatically updated block lists) to the same web filter profile and policy.

**▶ FortiGate CLI Console – edge FortiGate**

```text
config webfilter urlfilter
    edit 1
        set name "uf-demo-block"
        config entries
            edit 1
                set url "*facebook.com"
                set type wildcard
                set action block
            next
        end
    next
end
config webfilter profile
    edit "wf-demo"
        config web
            set urlfilter-table 1
        end
        config ftgd-wf
            set options error-allow
        end
    next
end
```

### Block 6-D: IPS sensor for inbound web traffic and the real client IP

This block prepares two things for policy 1 (web publishing): an IPS sensor that leaves SQL-injection attacks to FortiWeb, and a setting that keeps the client's real IP address on the way to FortiWeb.

**▶ FortiGate CLI Console – edge FortiGate**

```text
config ips sensor
    edit "lz-web-in"
        set comment "Edge inbound web: log SQLi (15621) and let FortiWeb block it"
        config entries
            edit 1
                set rule 15621
                set status enable
                set log enable
                set log-attack-context enable
                set action pass
            next
            edit 2
                set severity medium high critical
            next
        end
    next
end
config system settings
    set snat-hairpin-traffic disable
end
get system settings | grep -i snat-hairpin
show ips sensor lz-web-in
```

> **✅ Check:** get system settings | grep -i snat-hairpin shows **snat-hairpin-traffic: disable**, and the sensor lz-web-in has two entries.

> **💡 Why:** The default IPS sensor drops SQL injection (signature 15621, HTTP.URI.SQL.Injection) already on the FortiGate. The client then sees only a timeout and FortiWeb has nothing to show. **lz-web-in** logs this signature but lets it pass, so FortiWeb blocks the attack with a clear block page and both devices log it (scenario S2). All other medium, high and critical signatures keep their normal action.
>
> In a one-arm FortiGate, VIP traffic enters and leaves through the same port. FortiOS then translates the source to its own port2 address by default (**snat-hairpin-traffic**). Switched off, FortiWeb and its logs see the real client IP; the route table of snet-fwb sends the replies back through 10.6.0.68.

### Block 6-E: the three firewall policies

**▶ FortiGate CLI Console – edge FortiGate**

```text
config firewall policy
    edit 1
        set name "internet-to-fortiweb"
        set srcintf "port2"
        set dstintf "port2"
        set action accept
        set srcaddr "all"
        set dstaddr "vip-fwb-http" "vip-fwb-8080"
        set schedule "always"
        set service "HTTP" "HTTP-8080"
        set utm-status enable
        set ips-sensor "lz-web-in"
        set logtraffic all
    next
    edit 2
        set name "azure-to-internet"
        set srcintf "port2"
        set dstintf "port2"
        set action accept
        set srcaddr "net-azure"
        set dstaddr "net-private"
        set dstaddr-negate enable
        set schedule "always"
        set service "ALL"
        set utm-status enable
        set ssl-ssh-profile "certificate-inspection"
        set webfilter-profile "wf-demo"
        set application-list "default"
        set ips-sensor "default"
        set logtraffic all
        set nat enable
    next
    edit 3
        set name "east-west-and-vpn"
        set srcintf "port2"
        set dstintf "port2"
        set action accept
        set srcaddr "net-app2"
        set dstaddr "net-app1"
        set schedule "always"
        set service "HTTP" "PING"
        set utm-status enable
        set ips-sensor "default"
        set logtraffic all
    next
end
```

> **✅ Check:** GUI › Policy &amp; Objects › Firewall Policy: three policies (internet-to-fortiweb, azure-to-internet, east-west-and-vpn), all from port2 to port2.
>
> On the jump VM, https://www.microsoft.com now loads (internet through the active edge FortiGate and the public load balancer), and https://www.facebook.com is blocked.
>
> GUI › Log &amp; Report › Forward Traffic: sessions from the jump VM (10.6.1.68).
>
> In the CLI, diagnose sys ha checksum cluster shows the same numbers for both units again (the passive unit received the new configuration).

> **💡 Why:** Every packet enters and leaves an edge FortiGate through port2 (one-arm), so all three policies go from port2 to port2. Policy 2 matches only destinations **outside** the private ranges (dstaddr-negate), so traffic between spokes never matches it.
>
> Policy 3 merges two rules into one: App2 may call App1 (HTTP and ping), and in [chapter 14](14-phase-11-forticlient.md) the FortiClient users are added to the same policy. Everything else between spokes – for example App1 → App2 – hits the implicit deny, which the prep block set to be logged (scenario S4).
>
> Policy 1 has no source NAT, and block 6-D switched off hairpin NAT, so FortiWeb and the logs see the real client IP. Policy 2 translates to the active unit's port2 address, and the public load balancer then translates that to &lt;EDGE_PIP&gt;.

> [!WARNING]
> A 4th policy is refused with "reached the maximum number of entries". Use the merged policies exactly as written.

## 6.7 VPN FortiGate base configuration

The VPN FortiGate has one network card. Its management page is reachable from the jump VM on its private address; the network security group blocks it from the internet.

> **📍 Where:** Jump VM › Edge › http://10.6.0.132 › log in as fgtadmin › skip the setup screens › &gt;_ CLI Console

**▶ FortiGate CLI Console – VPN FortiGate**

```text
config system interface
    edit "port1"
        set alias "VPN-WAN"
        set allowaccess ping https ssh http
    next
end
config firewall address
    edit "net-azure"
        set subnet 10.4.0.0 255.252.0.0
    next
    edit "net-dc"
        set subnet 172.16.10.0 255.255.254.0
    next
    edit "net-branch"
        set subnet 172.16.20.0 255.255.254.0
    next
end
get router info routing-table all
```

> **✅ Check:** The routing table shows 0.0.0.0/0 via 10.6.0.129 on port1. Tunnels, routes and policies follow in [chapter 13](13-phase-10-sdwan-ipsec.md).

## 6.8 Fallback – standby switch if the cluster does not form

Use this section **only** if the cluster of [section 6.2](#62-edge-fortigate-pair--health-check-and-activepassive-cluster) doesn't form, or if both edge FortiGates answer the health check. The two edge FortiGates then run on their own with the same configuration. Edge A always answers the health check. Edge B watches A with a link monitor and answers the health check only while A can't be reached. This was tested on 20 Nov 2026 on the DC FortiGate with a temporary load balancer: Azure moved the traffic about 17 seconds after the failure and back about 20 seconds after the recovery.

### Step 1: turn HA off (both units)

> **📍 Where:** Serial console of vm-lz-hub-edge-a, then of vm-lz-hub-edge-b

**▶ FortiGate serial console – edge A and edge B**

```text
config system ha
    set mode standalone
end
config system interface
    edit "port1"
        set allowaccess ping
    next
end
show system interface port2
get router info routing-table all
```

> **✅ Check:** port2 still has the unit's own address with allowaccess ping https ssh http probe-response, and the routing table has 0.0.0.0/0 via 10.6.0.65 on port2. If something is missing, paste the block of [section 5.5](05-phase-02-hub-network.md#55-activate-the-free-licences-on-the-serial-console) step 4, block 6-2 and the edge B block of [section 6.5](#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui) again.

> [!NOTE]
> In the test on 20 Nov 2026, turning HA off removed the management settings of the heartbeat port. The block sets them again.

### Step 2: give both units the same configuration

Without a cluster nothing is copied. Paste every edge block on **both** units: [sections 6.6](#66-edge-fortigate-configuration), 11.7 (syslog), 11.9 step 3 (threat feeds), 14.1 (FortiClient), 16.2 (FortiManager) and 18.4 (traffic visualizer). Use the unit's own address from the jump VM: **http://10.6.0.69** for A and **http://10.6.0.70** for B. FortiManager ([chapter 16](16-phase-13-fortimanager-optional.md)) can push the same policy package to both. Also run the edge A block of [section 6.5](#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui) on B (system settings are not copied without a cluster).

### Step 3: edge B answers the health check only when A is down

> **📍 Where:** Edge B – http://10.6.0.70 › &gt;_ CLI Console (or its serial console)

**▶ FortiGate CLI Console – edge B only**

```text
config system interface
    edit "port2"
        unselect allowaccess probe-response
    next
end
config system link-monitor
    edit "peer-edge-a"
        set srcintf "port2"
        set server "10.6.0.69"
        set protocol ping
        set interval 1000
        set failtime 3
        set recoverytime 3
        set update-cascade-interface disable
        set update-static-route disable
    next
end
config system automation-trigger
    edit "edge-a-down"
        set event-type event-log
        set logid 22922
        config fields
            edit 1
                set name "msg"
                set value "*from 0 to 1*"
            next
        end
    next
    edit "edge-a-up"
        set event-type event-log
        set logid 22922
        config fields
            edit 1
                set name "msg"
                set value "*from 1 to 0*"
            next
        end
    next
end
config system automation-action
    edit "probe-on"
        set action-type cli-script
        set script "config system interface
edit port2
append allowaccess probe-response
next
end"
        set accprofile "super_admin"
    next
    edit "probe-off"
        set action-type cli-script
        set script "config system interface
edit port2
unselect allowaccess probe-response
next
end"
        set accprofile "super_admin"
    next
end
config system automation-stitch
    edit "take-over"
        set trigger "edge-a-down"
        config actions
            edit 1
                set action "probe-on"
                set required enable
            next
        end
    next
    edit "hand-back"
        set trigger "edge-a-up"
        config actions
            edit 1
                set action "probe-off"
                set required enable
            next
        end
    next
end
```

> [!TIP]
> If the CLI Console doesn't accept the multi-line scripts of probe-on and probe-off, create these two actions in the GUI instead: Security Fabric › Automation › Action › Create New › CLI Script, paste the five script lines, administrator profile super_admin. Then paste only the automation-stitch part.

> **✅ Check:** diagnose sys link-monitor status on B shows peer-edge-a as alive.
>
> In Cloud Shell, Get-LbHealth shows 10.6.0.69 Up and 10.6.0.70 Down on both load balancers.

1. Test it: in Cloud Shell type `az vm stop -g $rgHub -n vm-lz-hub-edge-a`.
2. Run Get-LbHealth every 10 seconds: after about 20 seconds 10.6.0.70 is Up. On B, Log &amp; Report › Events › System Events shows the link-monitor event and the stitch take-over.
3. Start A again with `az vm start -g $rgHub -n vm-lz-hub-edge-a`. When A has started, B removes its health check (stitch hand-back) and Get-LbHealth shows 10.6.0.69 Up and 10.6.0.70 Down again.

> **💡 Why:** The link monitor pings A's port2 every second; after 3 missed answers it logs event 22922 with "from 0 to 1" (dead), after 3 answers "from 1 to 0" (alive). Each event starts a stitch whose CLI script adds or removes probe-response on B's port2.
>
> update-cascade-interface and update-static-route are disabled, so the link monitor never takes B's interfaces or routes down.

> [!WARNING]
> Sessions are not copied in this fallback: open connections and FortiClient tunnels must reconnect after a switch. During the hand-back both units answer for a few seconds, so a few connections can fail.
>
> Every configuration change must be made on both units (or with FortiManager). If B can't reach A while A still works – for example because of a changed NSG rule – both units answer and traffic breaks: keep the NSG rules of [section 5.2](05-phase-02-hub-network.md#52-hub-network-nsgs-and-route-table) as written.

---

<sub>[← 5. Phase 2 – Hub network, load balancers and the hub FortiGates](05-phase-02-hub-network.md) · [Contents](README.md) · [7. Phase 4 – Spoke networks, peering and private DNS →](07-phase-04-spokes-peering-dns.md)</sub>
