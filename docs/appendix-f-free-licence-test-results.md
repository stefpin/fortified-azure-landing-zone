<sub>[← Appendix E – References](appendix-e-references.md) · [Contents](README.md) · [Appendix G – Demo values (first build) →](appendix-g-demo-values-first-build.md)</sub>

# Appendix F – Free-licence test results

These results come from tests on the demo subscription and decide the design of this runbook.

| Test | Result |
|---|---|
| Activation on the serial console (DC FortiGate, account 1, 20 Nov 2026) | License Status Valid; VM Resources 1 CPU/1 allowed, 2048 MB allowed; Model EVAL; serial FGVMEVXXXXXXXXXX |
| Licence after VM deallocate/start and execute reboot (5 times, 20 Nov 2026) | Still Valid |
| IPsec phase 1 proposals offered | des-md5, des-sha1, des-sha256, des-sha384, des-sha512 – AES is refused |
| IPsec phase 2 proposals offered | null-md5 … null-sha512, des-null, des-md5 … des-sha512 |
| Diffie-Hellman groups offered | 1, 2, 5, 14–21 |
| HTTPS management (GUI) | 20 Nov 2026, DC FortiGate (x64): TLS 1.2 offered. 21 Nov 2026, hub FortiGates (ARM64): TCP 443 answers, but no TLS 1.2 or 1.3 handshake succeeds – the hub GUIs are used over HTTP from the jump VM ([section 6.5](06-phase-03-fortigate-ha-bastion-jump.md#65-connect-to-the-jump-vm-and-open-the-edge-fortigate-gui)) |
| Firewall policies / static routes / policy routes | 3 each; the 4th is refused ("maximum number of entries") |
| Interfaces | 3 tunnels or loopbacks at runtime; network cards don't count; a 4th is refused |
| Settings after a restart | config-error-log shows error -4: with fortilink and default-mesh present only the first tunnel kept its IP address; after deleting both, two of three kept it. Policies that list three tunnels, SD-WAN members and a BGP neighbour survived. |
| FortiGuard databases | IPS and application databases 6.00741 from 2015; no updates |
| Serial console history | Kept the FortiCloud login until boot diagnostics off → deallocate → boot diagnostics on → start ([section 5.6](05-phase-02-hub-network.md#56-remove-the-forticloud-login-from-the-serial-console)) |
| NSG rule TCP 22/443 from one laptop IP | Deleted within an hour by the subscription's governance automation |
| NSG rule UDP 500/4500 from one client IP (20 Nov 2026) | Still in place after 63 minutes – the governance automation did not remove it |
| FortiClient VPN 7.4.3.6002 on Windows 11 → DC FortiGate (20 Nov 2026) | Offers DES and 3DES besides AES. Connected with IKE version 1, Main mode, DES-SHA256, DH group 14, pre-shared key and XAuth user (FortiGate log: DES_CBC, ESP_DES, "XAUTH succeeded"). Got 10.250.0.10 by Mode Config; only the pushed networks used the tunnel; ping and HTTPS to a host behind the FortiGate worked through a policy with NAT. |
| FortiClient VPN defaults | IKE version 1 with Aggressive mode; Phase 1 AES128/SHA1 and AES256/SHA256 with DH group 20; Phase 2 the same with PFS DH group 20 – all changed in [section 14.2](14-phase-11-forticlient.md#142-install-forticlient-on-the-client-vm-and-connect) |
| FortiGate web admin over a VPN tunnel (20 Nov 2026) | TCP connected, but the FortiGate reset the session after the browser's first TLS message, even with HTTPS allowed on the tunnel and a policy. Cause not found – manage the DC and branch through the serial console. |
| Pay-as-you-go FortiGate image (19 Nov 2026) | Blocked in the test subscription |
| FortiWeb 8.0.8 BYOL on Azure (19 Nov 2026) | 15-day trial licence active at the first boot |
| Standard_F1als_v7 (19 Nov 2026) | AllocationFailed in Indonesia Central zones 1 and 2; worked in Southeast Asia |
| Standard_B2as_v2 in Southeast Asia (20 Nov 2026) | AllocationFailed (no capacity); Standard_D2s_v5 worked |
| Windows 11 image win11-24h2-pro (20 Nov 2026) | Works, but Azure blocks it after 20 Jan 2027 and names win11-26h2-pro as the replacement |
| HA on the free licence (DC FortiGate, 20 Nov 2026, reverted) | config system ha offers standalone, a-a and a-p. A one-unit a-p cluster formed with unicast heartbeat (it needs set password); the licence stayed Valid and the MAC address didn't change. vdom-exception system.interface was accepted. |
| Heartbeat port with unicast heartbeat | FortiOS moved the heartbeat port (port1) into the hidden vsys_ha domain: no routes, and port1 could no longer be used in a static route. So the heartbeat needs its own network card, and the edge FortiGates are one-arm (port2 for all traffic). |
| Load-balancer health check (temporary internal load balancer, TCP 8008, every 5 s, threshold 2) | probe-response (mode http-probe) plus allowaccess probe-response → Up; allowaccess removed → Down |
| Standby switch (link monitor + automation stitches with CLI scripts) | The load balancer marked the standby Up about 17 s after a simulated peer failure and Down about 20 s after the recovery |
| Turning HA off | Removed port1's management settings and its DHCP default route; restored with execute interface dhcpclient-renew port1 and set allowaccess ([section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form), step 1) |
| Threat feeds on the free licence (DC FortiGate, 20 Nov 2026, read-only) | print tablesize: system.external-resource 256 per VDOM and 512 in total – not limited like policies (3). Web filter profiles: 10; static URL filter entries: 20,000. |
| Public threat lists (20 Nov 2026) | Spamhaus DROP: 1,747 ranges, updated the same day. Block List Project ransomware: 1,904 domains, last update July 2026. abuse.ch URLhaus and ThreatFox bulk downloads: 410 Gone (account needed). Feodo Tracker IP list: last update 4 Mar 2026. The script of [section 11.9](11-phase-08-siem-clickhouse.md#119-threat-feeds-for-the-edge-fortigates-s5) produced 1,905 site entries and 1,747 IP ranges without invalid lines. |
| First full build (20–21 Nov 2026) | Two free-licence edge FortiGates formed an FGCP cluster (edge B needed execute ha synchronize start once); S10: edge A stopped → edge B active in about 56 s, the client lost 2 of 160 requests. The one-arm edge path, the static URL filter and both threat feeds worked (example.org 403, 1.0.0.1 blocked). S7 (SD-WAN without a health check): 8 of 170 pings lost. The governance automation left the web, IPsec and visualizer NSG rules in place. |
| Hub FortiGate size (20 Nov 2026) | Standard_F1als_v7 and F1alds_v7: no capacity in Indonesia Central. The ARM64 image fortinet_fg-vm_byol_76_arm64 7.6.7 on Standard_D1pls_v7 worked for all three hub FortiGates: licence Valid, HA, IPsec, threat feeds |
| Event Hubs local authentication | Forced off by a management-group policy: the ClickHouse Kafka engine got "Topic authorization failed". A Python consumer with the ClickHouse VM's managed identity works ([section 11.4](11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse)) |
| Two network cards after a restart (DC FortiGate) | config-error-log error -4: to-hub-isp2, to-branch and SD-WAN member 2 lost their settings. The self-repair stitch (block 13-G2) restored all three tunnels about 50 s after a cold restart |
| IKE transport | FortiOS 7.6 "transport auto" switched to TCP 443 after 15 s and the peers fell out of step; set transport udp on every site-to-site tunnel fixed it |
| SQL injection through the edge (S2) | The default IPS sensor dropped signature 15621 before FortiWeb (client timeout). Sensor lz-web-in (log + pass for 15621) lets FortiWeb block it with Alert_Deny |
| One-arm VIP and hairpin NAT | snat-hairpin-traffic (default enable) showed 10.6.0.69 as client IP on FortiWeb; disabled, FortiWeb sees the real client IP |
| FortiWeb 8.0.8 on Azure | Management on HTTPS port 8443; the HTTP admin port 8080 had to move to 8081 for the App2 policy on 8080. Rule Vulnerability-Scanning blocks a client for 600 s after 10 attacks in 60 s |
| LZ Traffic Visualizer (21–22 Nov 2026) | 8 agents (5 Linux, 2 Windows, 1 AKS pod) and the controller on the jump VM. All 22 scenario buttons tested. S7 live: the drawing switched to the ISP 2 tunnel within about 5 s (21 Nov: 7 pings lost; 22 Nov: none). Installer tested on 22 Nov 2026 with Windows PowerShell 5.1 and PowerShell 7.7: 8 of 8 agents and firewall evidence ok in about 5.5 minutes |
| Read-only regression test and rehearsal (1 Dec 2026) | S1–S8, S11 and S12 passed; S9 (FortiClient) and S10 (edge A stopped at 19:41 WIB, B primary within seconds, A rejoined at 19:47 and was in sync at 19:49) run by the presenter. Found: FortiWeb traffic logging off per policy, Fortinet clocks on US/Pacific, FortiWeb NTP not synchronising, traceroute missing on Ubuntu 24.04, the visualizer's wrong prediction for private endpoints ([Appendix J](appendix-j-known-quirks-and-open-items-1-dec-2026.md)) |
| Not tested yet | FortiManager ([chapter 16](16-phase-13-fortimanager-optional.md)); the ARM64 image for the DC and branch FortiGates; a second Event Hubs consumer next to ehconsumer; the v0.7 changes of [sections 9.2](09-phase-06-fortiweb-waf.md#92-first-login-to-fortiweb) and 11.7 and [Appendix H](appendix-h-clocks-and-time-zones.md) on the first build |

---

<sub>[← Appendix E – References](appendix-e-references.md) · [Contents](README.md) · [Appendix G – Demo values (first build) →](appendix-g-demo-values-first-build.md)</sub>
