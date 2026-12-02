<sub>[← 8. Phase 5 – App1: web server, Azure SQL and Key Vault](08-phase-05-app1-sql-keyvault.md) · [Contents](README.md) · [10. Phase 7 – App2: AKS, App Service and API Management →](10-phase-07-app2-aks-appservice-apim.md)</sub>

# 9. Phase 6 – FortiWeb WAF and publishing App1

A **web application firewall (WAF)** understands HTTP and blocks web attacks such as SQL injection or cross-site scripting. FortiWeb works as a **reverse proxy**: the user connects to FortiWeb, and FortiWeb opens its own connection to the real web server after checking the request.

> **💡 Why:** The demo uses one FortiWeb on its built-in 15-day trial, without a load balancer. The active edge FortiGate's VIPs send web traffic straight to it. The production HA design must be confirmed with Fortinet.

## 9.1 Create the FortiWeb VM

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az network nic create -g $rgHub -n nic-lz-fwb -l $loc --vnet-name $hubVnet --subnet snet-fwb --private-ip-address 10.6.1.36 --tags $tags -o none
az vm create -g $rgHub -n vm-lz-fwb -l $loc --image $fwbImage --size Standard_D2s_v5 --zone 1 --nics nic-lz-fwb --admin-username fwbadmin --admin-password $vmPass --authentication-type password --security-type Standard --data-disk-sizes-gb 30 --tags $tags -o table
```

> [!WARNING]
> The 15-day trial starts at the first boot and cannot be extended. Create the FortiWeb no earlier than about two weeks before the demo date, and write the expiry date into ENVIRONMENT.txt.

> [!NOTE]
> The 30 GB data disk is FortiWeb's log disk.

## 9.2 First login to FortiWeb

> **📍 Where:** Jump VM (Bastion) › Microsoft Edge › https://10.6.1.36:8443

1. Wait about 5 minutes after the VM was created.
1. On the jump VM open https://10.6.1.36:8443 in Edge and accept the certificate warning (**Advanced** › **Continue**).
1. Log in with user **fwbadmin** and your `$vmPass`.
1. The built-in 15-day trial licence is active automatically. Don't upload a licence file.
1. Skip or close any welcome/setup wizard.

> **✅ Check:** The FortiWeb **Dashboard** opens and the System Information widget shows the trial licence and the days left.

> [!NOTE]
> The FortiWeb image on Azure serves its management page on port **8443** (HTTPS) – the first build used https://10.6.1.36:8443. Port 443 isn't used for management.

Give the FortiWeb a recognisable name (it appears in the SIEM and the traffic visualizer):

> **📍 Where:** FortiWeb GUI › &gt;_ icon at the top right (CLI Console) – or the serial console of vm-lz-fwb (Azure Portal › Virtual machines › vm-lz-fwb › Help › Serial console, user fwbadmin)

**▶ FortiWeb CLI**

```text
config system global
    set hostname "LZ-HUB-FWB"
end
```

> [!TIP]
> Optional settings for the demo (new in v0.7, not applied in the first build):
>
> **Admin time-out**: FortiWeb logs you out after 5 minutes without activity. To make it 30 minutes, paste `config system global` › `set admintimeout 30` › `end` in the same place.
>
> **Clock**: System › Maintenance › System Time › Time Zone **(GMT+7:00) Bangkok, Hanoi, Jakarta**, daylight saving off, NTP server **time.windows.com** – in the first build FortiWeb's default NTP server (pool.ntp.org) never set its clock ("No suitable server found" every hour, [Appendix H](appendix-h-clocks-and-time-zones.md)).
>
> FortiWeb locks the login for 60 seconds after 3 wrong passwords.

## 9.3 Configure FortiWeb to protect App1

You create three objects: a **server pool** (the real web server), a **virtual server** (the address FortiWeb listens on) and a **server policy** (connects the two and applies the protection profile).

> **📍 Where:** FortiWeb GUI (https://10.6.1.36:8443 on the jump VM)

### Step A – Server pool for App1

1. Left menu: **Server Objects** › **Server** › **Server Pool**. Click **Create New**.
1. Name: **pool-app1**. Type: **Reverse Proxy**. Single Server/Server Balance: **Single Server**. Click **OK**.
1. In the pool page, in the server list, click **Create New**. Status: **Enable**. Server Type: **IP**. IP: **10.4.1.4**. Port: **80**. Click **OK**.

### Step B – Virtual server

1. Left menu: **Server Objects** › **Server** › **Virtual Server**. Click **Create New**. Name: **vs-fwb**. Click **OK**.
1. In the virtual server page, click **Create New** (virtual server item). Interface: **port1**. Turn **Use Interface IP** on. Status: **Enable**. Click **OK**.

> **💡 Why:** "Use Interface IP" makes FortiWeb accept traffic sent to its own address (10.6.1.36). The active edge FortiGate's VIPs send web traffic to exactly this address.

### Step C – Server policy

1. Left menu: **Policy** › **Server Policy**. Click **Create New**.
1. Name: **pol-app1**. Deployment Mode: **Single Server/Server Balance**. Virtual Server: **vs-fwb**. Server Pool: **pool-app1**.
1. HTTP Service: **HTTP**. HTTPS Service: leave empty.
1. Web Protection Profile: **Inline Standard Protection**. Monitor Mode: **off** (so attacks are blocked, not only logged).
1. Click **OK**.

> [!NOTE]
> Menu names can differ slightly between FortiWeb versions (for example "Server Objects › Server › Server Pool" vs "Server Objects › Server Pool"). Look for the same object names.

> [!TIP]
> Faster and tested in the first build: instead of steps A–C, paste this block into the FortiWeb CLI (same place as the hostname block above). It creates the same three objects.
>
> If FortiWeb rejects a line, type `abort` (leaves the section without saving) and use the GUI steps above.

**▶ FortiWeb CLI – the objects of steps A to C**

```text
config server-policy server-pool
    edit "pool-app1"
        set type reverse-proxy
        set protocol HTTP
        set server-balance disable
        config pserver-list
            edit 1
                set ip 10.4.1.4
                set port 80
            next
        end
    next
end
config server-policy vserver
    edit "vs-fwb"
        config vip-list
            edit 1
                set interface port1
                set use-interface-ip enable
            next
        end
    next
end
config server-policy policy
    edit "pol-app1"
        set deployment-mode server-pool
        set protocol HTTP
        set vserver "vs-fwb"
        set service "HTTP"
        set web-protection-profile "Inline Standard Protection"
        set server-pool "pool-app1"
    next
end
show server-policy policy
```

> **✅ Check:** On the jump VM, open http://10.6.1.36 – the App1 page appears (FortiWeb forwards it to 10.4.1.4).

> [!NOTE]
> FortiWeb logs attacks for this policy right away. **Traffic** logs (Log Access › Traffic, scenario S1) need two switches on FortiWeb 7.0 and later: the global traffic log and **tlog** on each server policy. Both are set in [section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector), after the App2 policy exists.

## 9.4 Test App1 from the internet (client VM)

> **📍 Where:** Client VM (Bastion Developer) › Microsoft Edge

1. Open http://&lt;EDGE_PIP&gt;. You see "LZ Demo - App1 web server (10.4.1.4)".
2. Try a SQL-injection test: http://&lt;EDGE_PIP&gt;/?id=1%27%20OR%20%271%27=%271
3. FortiWeb blocks the request and shows a block page (or the connection is reset).
4. On the jump VM: FortiWeb GUI › **Log &amp; Report › Log Access › Attack**: an entry with a SQL-injection signature and action Alert_Deny.
5. Edge FortiGate GUI › **Log &amp; Report › Forward Traffic**: sessions from &lt;CLIENT_PIP&gt; to vip-fwb-http.

> **✅ Check:** Normal page = allowed; SQL-injection URL = blocked and logged. Scenarios S1 and S2 are ready.

> [!NOTE]
> If the page times out, check that the NSG rule Allow-Web-From-Client still exists ([section 15.5](15-phase-12-governance.md#155-check-that-the-governance-automation-left-the-demo-rules-in-place) – a governance automation may remove rules) and that $clientPip was correct when you created it.

---

<sub>[← 8. Phase 5 – App1: web server, Azure SQL and Key Vault](08-phase-05-app1-sql-keyvault.md) · [Contents](README.md) · [10. Phase 7 – App2: AKS, App Service and API Management →](10-phase-07-app2-aks-appservice-apim.md)</sub>
