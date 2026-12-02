<sub>[← 13. Phase 10 – SD-WAN, IPsec and static routes](13-phase-10-sdwan-ipsec.md) · [Contents](README.md) · [15. Phase 12 – Governance and security baseline →](15-phase-12-governance.md)</sub>

# 14. Phase 11 – Remote users with FortiClient

Remote users connect with the free FortiClient VPN app to the edge FortiGate pair using IPsec: the public load balancer passes UDP 500/4500 to the active unit. They receive an address from 10.250.0.10–100 and can reach only App1. In this demo the client VM plays the remote user.

> [!NOTE]
> Tested on 20 Nov 2026: FortiClient VPN 7.4.3 on a Windows 11 VM connected to a free-licence FortiGate (FortiOS 7.6.7) with exactly the settings in this chapter – IKE version 1, Main mode, DES, DH group 14, pre-shared key plus user name and password. It received 10.250.0.10 and reached a host behind the FortiGate through a firewall policy ([Appendix F](appendix-f-free-licence-test-results.md)).
>
> The tunnel uses DES because of the free licence. Never send real data through it.

## 14.1 Configure the edge FortiGate

> **📍 Where:** Jump VM › Edge › http://10.6.0.68 (active edge FortiGate) › &gt;_ CLI Console. Replace &lt;VPN_USER_PASSWORD&gt; and &lt;RA_PSK&gt; first.

**▶ FortiGate CLI Console – edge FortiGate**

```text
config user local
    edit "demo.user1"
        set type password
        set passwd <VPN_USER_PASSWORD>
    next
end
config user group
    edit "vpn-users"
        set member "demo.user1"
    next
end
config vpn ipsec phase1-interface
    edit "ra-forticlient"
        set type dynamic
        set interface "port2"
        set peertype any
        set net-device disable
        set mode-cfg enable
        set proposal des-sha256 des-sha1
        set dhgrp 14 5
        set xauthtype auto
        set authusrgrp "vpn-users"
        set ipv4-start-ip 10.250.0.10
        set ipv4-end-ip 10.250.0.100
        set ipv4-netmask 255.255.255.0
        set dns-mode auto
        set ipv4-split-include "net-azure"
        set save-password enable
        set client-auto-negotiate enable
        set client-keep-alive enable
        set nattraversal forced
        set psksecret <RA_PSK>
    next
end
config vpn ipsec phase2-interface
    edit "ra-forticlient"
        set phase1name "ra-forticlient"
        set proposal des-sha256 des-sha1
        set dhgrp 14 5
    next
end
config firewall policy
    edit 3
        append srcintf "ra-forticlient"
        append srcaddr "net-vpn-users"
    next
end
show firewall policy 3
```

> **✅ Check:** Policy 3 now shows srcintf "port2" "ra-forticlient" and srcaddr "net-app2" "net-vpn-users". The dial-up tunnel is the edge FortiGate's only tunnel, so it stays inside the 3-interface limit. FGCP copies the user, the tunnel and the policy to the passive unit.

> [!NOTE]
> **dns-mode auto** gives FortiClient users the FortiGate's own DNS servers (FortiGuard 96.45.45.45 and 96.45.46.46). Their lookups through the tunnel are denied by the implicit deny, because policy 3 allows App1 only – harmless red lines in Forward Traffic (seen on 1 Dec 2026, [Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md)). In production, hand out Contoso's internal DNS servers instead.

## 14.2 Install FortiClient on the client VM and connect

> **📍 Where:** Client VM (Bastion Developer) › Microsoft Edge, then the FortiClient VPN app

1. On the client VM, open https://www.fortinet.com/support/product-downloads in Edge and download **FortiClient VPN** for Windows (the free VPN-only app, file FortiClientVPNInstaller.exe). Run it: it downloads and installs the app. Version 7.4.3 was tested.
2. If the Bastion window shows **Connection Error** while FortiClient installs its network driver, click **Reconnect**. If it then says **Log in failed**, close the tab and connect again from the Azure Portal ([section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop)).
3. Open **FortiClient VPN** from the desktop, tick **I acknowledge that this free software…** and click **I accept**. Click **Configure VPN**.
4. VPN: **IPsec VPN**. Connection Name: LZ-Demo. Remote Gateway: &lt;EDGE_PIP&gt;.
5. Authentication Method: **Pre-shared key**; paste &lt;RA_PSK&gt; into the box below it (use the Bastion clipboard, [section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop)). Authentication (XAuth): **Prompt on login**.
6. Click **+ Advanced Settings**, then **+ VPN Settings**: IKE **Version 1**, Mode **Main** (FortiClient's default is Aggressive), Address Assignment **Mode Config**.
7. Click **+ Phase 1**. IKE Proposal row 1: Encryption **DES**, Authentication **SHA256**. Row 2: **DES** and **SHA1**. DH Group: untick **20** and tick **14**. Leave Dead Peer Detection and NAT Traversal ticked.
8. Click **+ Phase 2**. Row 1: **DES** / **SHA256**. Row 2: **DES** / **SHA1**. Keep **Enable Perfect Forward Secrecy (PFS)** ticked and set its DH Group to **14** (the default is 20). Click **Save**.
9. If the start page still shows **Configure VPN**, click the house icon at the top to refresh it.
10. VPN Name: LZ-Demo. Username: demo.user1. Password: &lt;VPN_USER_PASSWORD&gt; (in ENVIRONMENT.txt under "VPN user demo.user1 password"; paste it with the Bastion clipboard). Click **Connect**.
11. If FortiClient shows the password box again with **Cancel** and **Connect**, the FortiGate is asking for the user login (XAuth): paste the password again and click **Connect**. The window then closes to the system tray.

<p align="center"><img src="images/fig14-forticlient-settings.png" alt="Figure 3 – FortiClient VPN 7.4.3: Phase 1 and Phase 2 set to DES with DH group 14 (tested 20 Nov 2026)" width="676"></p>

<p align="center"><em>Figure 3 – FortiClient VPN 7.4.3: Phase 1 and Phase 2 set to DES with DH group 14 (tested 20 Nov 2026)</em></p>

> **✅ Check:** The FortiClient icon in the system tray shows the VPN as connected. In a command prompt, ipconfig shows 10.250.0.x on the **Fortinet Virtual Ethernet Adapter**.
>
> On the client VM, http://10.4.1.4 loads the App1 page over the VPN (scenario S9).
>
> Edge FortiGate GUI › Dashboard › Network › IPsec lists the dial-up user demo.user1.

> [!NOTE]
> Only 10.4.0.0/14 goes through the VPN (split tunnel), so the Bastion Developer session stays connected and other internet traffic still leaves from &lt;CLIENT_PIP&gt;. The NSG rule Allow-IPsec-From-Client ([section 5.2](05-phase-02-hub-network.md#52-hub-network-nsgs-and-route-table)) lets the client VM reach UDP 500/4500.
>
> After an edge failover the tunnel ends, because it is tied to the old active unit's address. FortiClient connects again to the same &lt;EDGE_PIP&gt;, which now leads to the other unit.
>
> After the first connection FortiClient also offers **Save Password**, **Auto Connect** and **Always Up**, because the FortiGate allows them. Leave them unticked for the demo.

> [!TIP]
> If the connection fails, watch the negotiation on the active edge FortiGate (GUI › &gt;_ CLI Console): diagnose vpn ike log filter rem-addr4 &lt;CLIENT_PIP&gt;, diagnose debug application ike -1, diagnose debug enable, then connect. A good result shows "negotiation result … DES_CBC", "XAUTH succeeded" and "mode-cfg assigned". Stop with diagnose debug disable.

---

<sub>[← 13. Phase 10 – SD-WAN, IPsec and static routes](13-phase-10-sdwan-ipsec.md) · [Contents](README.md) · [15. Phase 12 – Governance and security baseline →](15-phase-12-governance.md)</sub>
