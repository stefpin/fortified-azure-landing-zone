<sub>[← Appendix B – Traffic and port matrix](appendix-b-traffic-and-port-matrix.md) · [Contents](README.md) · [Appendix D – Glossary →](appendix-d-glossary.md)</sub>

# Appendix C – FortiGate command cheat sheet

| Command (FortiGate CLI Console or serial console) | What it shows / does |
|---|---|
| get system status | Version, serial number, licence status, VM resources, hostname |
| diagnose debug vm-print-license | Licence details (Model: EVAL for the free licence) |
| diagnose debug config-error-log read | Settings that failed to load at the last start (error -4 = licence limit) |
| print tablesize | Table limits and usage (firewall.policy, router.static, …) |
| get router info routing-table all | All routes in the routing table |
| get system ha status | HA mode, which unit is primary and secondary, configuration sync status |
| diagnose sys ha checksum cluster | Configuration checksums of both units – equal numbers = in sync |
| execute ha synchronize start | Copy the configuration to a unit that stays out of sync ([section 6.2](06-phase-03-fortigate-ha-bastion-jump.md#62-edge-fortigate-pair--health-check-and-activepassive-cluster)) |
| execute ha manage ? / execute ha manage &lt;number&gt; fgtadmin | Open the CLI of the other cluster unit from the active one (exit returns) |
| diagnose sys ha reset-uptime | Reset this unit's HA uptime so that the other unit becomes active (switch back after a failover). Run it on the unit that should give up the active role – after S10 on B ([section 17.10](17-demo-script.md#1710-s10--fortigate-ha-failover-across-availability-zones) step 8) |
| diagnose sys link-monitor status | State of the link monitor (fallback of [section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form)) |
| diagnose sys external-resource stats | Threat feeds: lines loaded, error lines, and whether a profile or policy uses the feed |
| get vpn ipsec tunnel summary | All IPsec tunnels and whether they are up |
| diagnose vpn ike gateway list | IKE details of each tunnel |
| diagnose sys sdwan member / diagnose sys sdwan service4 | SD-WAN members and which member a rule uses (DC) |
| execute ping &lt;IP&gt; / execute ping-options source &lt;IP&gt; | Ping from the FortiGate (optionally from a chosen source IP). From the edge FortiGates, pings to the internet get no reply: Azure's outbound translation carries no ping. |
| execute ssh &lt;user&gt;@&lt;IP&gt; | Open SSH from the FortiGate to a server behind it |
| diagnose sniffer packet any 'host &lt;IP&gt;' 4 20 | Show the first 20 packets to/from an IP on all interfaces |
| diagnose debug flow filter addr &lt;IP&gt; / diagnose debug flow trace start 20 / diagnose debug enable | Follow how the FortiGate handles one flow (stop with diagnose debug disable) |
| diagnose log test | Generate test log messages (checks the syslog pipeline) |
| show firewall policy \| grep -f logtraffic-start | Policies that log each session at its start ([chapter 18](18-traffic-visualizer.md)) |
| show system automation-stitch | Automation stitches, for example the DC self-repair (block 13-G2) |
| execute reboot | Restart FortiOS (use it instead of the Azure Restart button) |
| abort | Leave the current config section without saving |
| config system global / set timezone ? / end | List the time zone names ([Appendix H](appendix-h-clocks-and-time-zones.md)) – type end without a change to leave |
| diagnose vpn tunnel list | Details of every IPsec tunnel, including dial-up (FortiClient) users |

Other commands used in the demo:

| Command (where) | What it shows / does |
|---|---|
| tracepath -n &lt;IP&gt; / mtr -n -r -c 3 &lt;IP&gt; (Linux server) | The hops to a host – they replace traceroute, which Ubuntu 24.04 doesn't include (S8) |
| exit (Linux server opened with execute ssh) | Back to the FortiGate prompt; in a serial console: log out |
| show full-configuration server-policy policy \| grep -i tlog (FortiWeb CLI) | Whether traffic logging is on for each server policy ([section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector)) |
| show full-configuration log traffic-log (FortiWeb CLI) | The global traffic-log switch |
| get system status (FortiWeb CLI) | Version, serial number, hostname, uptime |
| Resolve-DnsName &lt;name&gt; (Windows PowerShell) | Which address a name resolves to – private endpoint check (S6) |
| Get-TimeZone / Set-TimeZone -Id "SE Asia Standard Time" (Windows PowerShell as administrator) | Show or set the time zone of a Windows VM ([Appendix H](appendix-h-clocks-and-time-zones.md)) |
| Get-LbHealth (Cloud Shell, variables block loaded) | Which edge unit the load balancers send traffic to |

---

<sub>[← Appendix B – Traffic and port matrix](appendix-b-traffic-and-port-matrix.md) · [Contents](README.md) · [Appendix D – Glossary →](appendix-d-glossary.md)</sub>
