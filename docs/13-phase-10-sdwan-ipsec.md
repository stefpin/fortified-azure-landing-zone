<sub>[← 12. Phase 9 – Simulated on-premises data centre and branch](12-phase-09-simulated-dc-and-branch.md) · [Contents](README.md) · [14. Phase 11 – Remote users with FortiClient →](14-phase-11-forticlient.md)</sub>

# 13. Phase 10 – SD-WAN, IPsec and static routes

## 13.1 What you are about to build

| Term | Simple explanation |
|---|---|
| IPsec tunnel | An encrypted "pipe" across the internet between two FortiGates. Each tunnel appears on the FortiGate as an interface (for example to-dc-isp1). |
| DES | The only encryption the free licence allows. It is old and weak (56-bit); it's fine for a demo with test data, never for real data. |
| Pre-shared key (PSK) | A shared password that both ends of a tunnel must know (&lt;S2S_PSK&gt;). |
| Static route on a tunnel | "Send network X into tunnel Y." The tunnels have no IP addresses; the routes point straight at the tunnel interfaces. When a tunnel goes down, its routes disappear automatically. |
| Distance and priority | On the VPN FortiGate both routes to the DC have the same distance (10), so both stay active; the lower priority (1) wins while ISP 1 is up. Equal distances also let the FortiGate accept traffic that arrives over ISP 2. |
| SD-WAN zone (DC) | The DC groups its two hub tunnels into zone-azure. One route sends Azure traffic to the zone, and an SD-WAN rule prefers ISP 1 and switches to ISP 2 when ISP 1 is down. |
| Dead peer detection (DPD) | Each FortiGate checks every 10 seconds that the other end of an idle tunnel still answers, and brings the tunnel down if it doesn't. |
| No transit through the hub | The branch and the DC talk over their own direct tunnel. The VPN FortiGate even has a deny policy for traffic between its tunnels. |

> [!TIP]
> Prepare the placeholders in Notepad first: &lt;VPN_PIP&gt;, &lt;DC_ISP1_PIP&gt;, &lt;DC_ISP2_PIP&gt;, &lt;BRANCH_PIP&gt; and &lt;S2S_PSK&gt; (the same key everywhere, letters and digits only).

## 13.2 Allow IPsec between the sites (network security groups)

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$dcIsp1 = az network public-ip show -g $rgSim -n pip-dc-wan  --query ipAddress -o tsv
$dcIsp2 = az network public-ip show -g $rgSim -n pip-dc-isp2 --query ipAddress -o tsv
$brWan  = az network public-ip show -g $rgSim -n pip-br-wan  --query ipAddress -o tsv
az network nsg rule create -g $rgHub --nsg-name nsg-hub-fgt-vpn -n Allow-IPsec-From-Sites --priority 200 --direction Inbound --access Allow --protocol Udp --source-address-prefixes $dcIsp1 $dcIsp2 $brWan --destination-port-ranges 500 4500 -o none
az network nsg rule create -g $rgSim --nsg-name nsg-sim-dc-wan -n Allow-IPsec-From-Hub-Branch --priority 200 --direction Inbound --access Allow --protocol Udp --source-address-prefixes $vpnPip $brWan --destination-port-ranges 500 4500 -o none
az network nsg rule create -g $rgSim --nsg-name nsg-sim-dc-isp2 -n Allow-IPsec-From-Hub --priority 200 --direction Inbound --access Allow --protocol Udp --source-address-prefixes $vpnPip --destination-port-ranges 500 4500 -o none
az network nsg rule create -g $rgSim --nsg-name nsg-sim-br-wan -n Allow-IPsec-From-Hub-DC --priority 200 --direction Inbound --access Allow --protocol Udp --source-address-prefixes $vpnPip $dcIsp1 --destination-port-ranges 500 4500 -o none
az network nsg rule list -g $rgHub --nsg-name nsg-hub-fgt-vpn -o table
```

> **✅ Check:** Each command finishes without an error; the last one lists Allow-IPsec-From-Sites. If $vpnPip is empty, paste the variables block again first.

## 13.3 VPN FortiGate (hub)

> **📍 Where:** Jump VM › Edge › http://10.6.0.132 › &gt;_ CLI Console

### Block 13-A: IPsec tunnels to the DC and the branch

**▶ FortiGate CLI Console – VPN FortiGate (replace the placeholders)**

```text
config vpn ipsec phase1-interface
    edit "to-dc-isp1"
        set interface "port1"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <DC_ISP1_PIP>
        set psksecret <S2S_PSK>
    next
    edit "to-dc-isp2"
        set interface "port1"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <DC_ISP2_PIP>
        set psksecret <S2S_PSK>
    next
    edit "to-branch"
        set interface "port1"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <BRANCH_PIP>
        set psksecret <S2S_PSK>
    next
end
config vpn ipsec phase2-interface
    edit "to-dc-isp1"
        set phase1name "to-dc-isp1"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
    edit "to-dc-isp2"
        set phase1name "to-dc-isp2"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
    edit "to-branch"
        set phase1name "to-branch"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
end
```

### Block 13-B: static routes to the sites

**▶ FortiGate CLI Console – VPN FortiGate**

```text
config router static
    edit 1
        set dst 172.16.10.0 255.255.254.0
        set device "to-dc-isp1"
        set distance 10
        set priority 1
        set comment "DC via ISP 1 (preferred)"
    next
    edit 2
        set dst 172.16.10.0 255.255.254.0
        set device "to-dc-isp2"
        set distance 10
        set priority 10
        set comment "DC via ISP 2 (backup)"
    next
    edit 3
        set dst 172.16.20.0 255.255.254.0
        set device "to-branch"
        set comment "Branch"
    next
end
```

### Block 13-C: firewall policies

**▶ FortiGate CLI Console – VPN FortiGate**

```text
config firewall policy
    edit 1
        set name "onprem-to-azure"
        set srcintf "to-dc-isp1" "to-dc-isp2" "to-branch"
        set dstintf "port1"
        set action accept
        set srcaddr "net-dc" "net-branch"
        set dstaddr "net-azure"
        set schedule "always"
        set service "ALL"
        set utm-status enable
        set ips-sensor "default"
        set logtraffic all
    next
    edit 2
        set name "azure-to-onprem"
        set srcintf "port1"
        set dstintf "to-dc-isp1" "to-dc-isp2" "to-branch"
        set action accept
        set srcaddr "net-azure"
        set dstaddr "net-dc" "net-branch"
        set schedule "always"
        set service "ALL"
        set logtraffic all
    next
    edit 3
        set name "deny-onprem-transit"
        set srcintf "to-dc-isp1" "to-dc-isp2" "to-branch"
        set dstintf "to-dc-isp1" "to-dc-isp2" "to-branch"
        set action deny
        set srcaddr "all"
        set dstaddr "all"
        set schedule "always"
        set service "ALL"
        set logtraffic all
    next
end
```

> **💡 Why:** The VPN FortiGate has only one network card, so traffic to and from Azure enters and leaves through port1. Azure delivers it to the spokes, and the spoke route tables send replies for 172.16.0.0/12 back to 10.6.0.132.

## 13.4 DC FortiGate

> **📍 Where:** Serial console of vm-lz-dc-fgt. Paste each block separately.

### Block 13-D: IPsec tunnels (two to the hub, one directly to the branch)

**▶ FortiGate serial console – DC FortiGate (replace the placeholders)**

```text
config vpn ipsec phase1-interface
    edit "to-hub-isp1"
        set interface "port1"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <VPN_PIP>
        set psksecret <S2S_PSK>
    next
    edit "to-hub-isp2"
        set interface "port2"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <VPN_PIP>
        set psksecret <S2S_PSK>
    next
    edit "to-branch"
        set interface "port1"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <BRANCH_PIP>
        set psksecret <S2S_PSK>
    next
end
```

**▶ FortiGate serial console – DC FortiGate**

```text
config vpn ipsec phase2-interface
    edit "to-hub-isp1"
        set phase1name "to-hub-isp1"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
    edit "to-hub-isp2"
        set phase1name "to-hub-isp2"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
    edit "to-branch"
        set phase1name "to-branch"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
end
```

### Block 13-E: SD-WAN zone for the two hub tunnels

**▶ FortiGate serial console – DC FortiGate**

```text
config system sdwan
    set status enable
    config zone
        edit "zone-azure"
        next
    end
    config members
        edit 1
            set interface "to-hub-isp1"
            set zone "zone-azure"
        next
        edit 2
            set interface "to-hub-isp2"
            set zone "zone-azure"
        next
    end
    config service
        edit 1
            set name "azure-prefer-isp1"
            set mode manual
            set dst "net-azure"
            set src "net-dc"
            set priority-members 1 2
        next
    end
end
```

### Block 13-F: routes and policies

**▶ FortiGate serial console – DC FortiGate**

```text
config router static
    edit 1
        set dst 10.4.0.0 255.252.0.0
        set sdwan-zone "zone-azure"
        set comment "Azure via SD-WAN (ISP 1 preferred)"
    next
    edit 2
        set dst 172.16.20.0 255.255.254.0
        set device "to-branch"
        set comment "Branch directly over the internet"
    next
end
```

**▶ FortiGate serial console – DC FortiGate**

```text
config firewall policy
    edit 1
        set name "dc-to-azure-and-branch"
        set srcintf "port1"
        set dstintf "zone-azure" "to-branch"
        set action accept
        set srcaddr "net-dc"
        set dstaddr "net-azure" "net-branch"
        set schedule "always"
        set service "ALL"
        set logtraffic all
    next
    edit 2
        set name "azure-and-branch-to-dc"
        set srcintf "zone-azure" "to-branch"
        set dstintf "port1"
        set action accept
        set srcaddr "net-azure" "net-branch"
        set dstaddr "net-dc"
        set schedule "always"
        set service "ALL"
        set logtraffic all
    next
end
```

### Block 13-G: syslog to the SIEM collector

**▶ FortiGate serial console – DC FortiGate**

```text
config log syslogd setting
    set status enable
    set server "10.6.8.4"
    set port 5514
    set format default
    set source-ip "172.16.10.4"
end
```

### Block 13-G2: self-repair after a restart (DC FortiGate)

After a restart the free licence loads only the first interfaces fully ([Appendix F](appendix-f-free-licence-test-results.md)). On the DC this made to-hub-isp2 and to-branch lose their settings and removed SD-WAN member 2, so ISP 2 and the branch tunnel stayed down. This automation repairs it by itself: when an IPsec phase-1 error is logged, it re-applies the two tunnel interfaces and SD-WAN member 2 (at most once every 5 minutes).

**▶ FortiGate serial console – DC FortiGate**

```text
config system automation-trigger
    edit "ike-phase1-error"
        set event-type event-log
        set logid 37124
    next
end
config system automation-action
    edit "fix-tunnels"
        set action-type cli-script
        set minimum-interval 300
        set script "config system interface
edit to-hub-isp2
next
edit to-branch
next
end
config system sdwan
config members
edit 2
set interface to-hub-isp2
set zone zone-azure
next
end
end"
        set accprofile "super_admin"
    next
end
config system automation-stitch
    edit "fix-tunnels-on-boot-error"
        set trigger "ike-phase1-error"
        config actions
            edit 1
                set action "fix-tunnels"
            next
        end
    next
end
```

> **✅ Check:** show system automation-stitch fix-tunnels-on-boot-error shows trigger ike-phase1-error and action fix-tunnels. Tested on 21 Nov 2026 with a cold restart: all three DC tunnels came back within about 50 seconds without manual work.

> [!NOTE]
> The stitch also runs during the ISP 1 failover of scenario S7 (any phase-1 error starts it). That is harmless: it only re-applies settings that are already there.
>
> The script part spans several lines inside double quotes – paste the whole block in one piece and wait for the prompt. If the console reports a parse error, type `abort` and paste the automation-action part again.

## 13.5 Branch FortiGate

> **📍 Where:** Serial console of vm-lz-br-fgt. Paste each block separately.

### Block 13-H: IPsec tunnels to the hub and to the DC

**▶ FortiGate serial console – branch FortiGate (replace the placeholders)**

```text
config vpn ipsec phase1-interface
    edit "to-hub"
        set interface "port1"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <VPN_PIP>
        set psksecret <S2S_PSK>
    next
    edit "to-dc"
        set interface "port1"
        set ike-version 2
        set peertype any
        set net-device disable
        set proposal des-sha256
        set dhgrp 14
        set nattraversal forced
        set transport udp
        set dpd on-idle
        set dpd-retryinterval 10
        set remote-gw <DC_ISP1_PIP>
        set psksecret <S2S_PSK>
    next
end
```

**▶ FortiGate serial console – branch FortiGate**

```text
config vpn ipsec phase2-interface
    edit "to-hub"
        set phase1name "to-hub"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
    edit "to-dc"
        set phase1name "to-dc"
        set proposal des-sha256
        set dhgrp 14
        set auto-negotiate enable
    next
end
```

### Block 13-I: routes, policies and syslog

**▶ FortiGate serial console – branch FortiGate**

```text
config router static
    edit 1
        set dst 10.4.0.0 255.252.0.0
        set device "to-hub"
        set comment "Azure via the hub"
    next
    edit 2
        set dst 172.16.10.0 255.255.254.0
        set device "to-dc"
        set comment "DC directly over the internet"
    next
end
```

**▶ FortiGate serial console – branch FortiGate**

```text
config firewall policy
    edit 1
        set name "br-to-azure-and-dc"
        set srcintf "port1"
        set dstintf "to-hub" "to-dc"
        set action accept
        set srcaddr "net-branch"
        set dstaddr "net-azure" "net-dc"
        set schedule "always"
        set service "ALL"
        set logtraffic all
    next
    edit 2
        set name "azure-and-dc-to-br"
        set srcintf "to-hub" "to-dc"
        set dstintf "port1"
        set action accept
        set srcaddr "net-azure" "net-dc"
        set dstaddr "net-branch"
        set schedule "always"
        set service "ALL"
        set logtraffic all
    next
end
config log syslogd setting
    set status enable
    set server "10.6.8.4"
    set port 5514
    set format default
    set source-ip "172.16.20.4"
end
```

## 13.6 Verify tunnels, routes and SD-WAN

Wait 1–2 minutes after the last block, then run these commands on each FortiGate.

**▶ FortiGate CLI Console – VPN FortiGate**

```text
get vpn ipsec tunnel summary
get router info routing-table all
```

**▶ FortiGate serial console – DC FortiGate**

```text
get vpn ipsec tunnel summary
get router info routing-table all
diagnose sys sdwan member
diagnose sys sdwan service4
```

**▶ FortiGate serial console – branch FortiGate**

```text
get vpn ipsec tunnel summary
get router info routing-table all
```

| FortiGate | What you should see |
|---|---|
| VPN (hub) | 3 tunnels (to-dc-isp1, to-dc-isp2, to-branch), each with selectors(total,up): 1/1. Routes: 172.16.10.0/23 via to-dc-isp1 and via to-dc-isp2 (both distance 10), 172.16.20.0/23 via to-branch. |
| DC | 3 tunnels up. Routes: 10.4.0.0/14 via to-hub-isp1 and to-hub-isp2, 172.16.20.0/23 via to-branch, and the two default routes of [section 12.6](12-phase-09-simulated-dc-and-branch.md#126-base-configuration-of-the-dc-and-branch-fortigates) (port1 preferred). SD-WAN: both members up; rule 1 (azure-prefer-isp1) uses member 1. |
| Branch | 2 tunnels up. Routes: 10.4.0.0/14 via to-hub and 172.16.10.0/23 via to-dc (directly, not via the hub). |

> [!TIP]
> On the VPN FortiGate GUI: **Dashboard › Network › IPsec** shows the tunnels in green or red – good for the live demo.

### End-to-end tests from the simulated servers

**▶ DC FortiGate serial console → execute ssh azureuser@172.16.11.10 → simulated DC server shell**

```text
curl -s http://10.4.1.4
tracepath -n 10.4.1.4
curl -s http://172.16.21.10
tracepath -n 172.16.21.10
exit
```

**▶ Branch FortiGate serial console → execute ssh azureuser@172.16.21.10 → simulated branch server shell**

```text
curl -s http://10.4.1.4
curl -s http://172.16.11.10
tracepath -n 172.16.11.10
exit
```

> **✅ Check:** Both servers get the **App1** page from 10.4.1.4 (DC/branch → Azure through the VPN FortiGate).
>
> DC and branch servers reach each other’s page, and the traceroute between them shows only 172.16.x addresses – no 10.6.x (hub) hop. Branch↔DC traffic does not go through Azure.
>
> VPN FortiGate GUI › Log &amp; Report › Forward Traffic: sessions from 172.16.11.10 and 172.16.21.10 to 10.4.1.4 are visible, but none between 172.16.21.10 and 172.16.11.10.

> [!NOTE]
> If a tunnel stays down, compare the PSK and remote gateway on both ends, check the NSG rules of [section 13.2](#132-allow-ipsec-between-the-sites-network-security-groups) and see [chapter 20](20-troubleshooting.md). Both ends must use des-sha256 and DH group 14.

---

<sub>[← 12. Phase 9 – Simulated on-premises data centre and branch](12-phase-09-simulated-dc-and-branch.md) · [Contents](README.md) · [14. Phase 11 – Remote users with FortiClient →](14-phase-11-forticlient.md)</sub>
