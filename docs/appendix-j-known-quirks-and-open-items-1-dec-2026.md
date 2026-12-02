<sub>[← Appendix I – Reset after the session](appendix-i-reset-after-the-session.md) · [Contents](README.md)</sub>

# Appendix J – Known quirks and open items (1 Dec 2026)

These were found in the rehearsal and the read-only regression test of 1 December 2026. Items marked **open** need a change to the running environment.

| # | Quirk | What you see | Workaround or fix |
|---|---|---|---|
| 1 | FortiWeb traffic logging is off on the server policies (**open**) | Log Access › Traffic: No results; no FortiWeb traffic rows in the SIEM; no FortiWeb pill in visualizer scene 4 | The tlog step of [section 11.7](11-phase-08-siem-clickhouse.md#117-send-fortigate-and-fortiweb-logs-to-the-collector) on pol-app1 and pol-app2. Until then show the Attack log (S2). |
| 2 | Fortinet clocks on US/Pacific (**open**) | Times 15 hours behind WIB; dates of the previous day | [Appendix H](appendix-h-clocks-and-time-zones.md). |
| 3 | FortiWeb NTP doesn't synchronise (**open**) | "NTP did not update the system time. No suitable server found" every hour; the clock is a few seconds slow and drifts about 0.25 s per day | NTP server time.windows.com ([Appendix H](appendix-h-clocks-and-time-zones.md)). |
| 4 | FortiWeb admin time-out of 5 minutes (**open**) | FortiWeb logs you out during the demo | Log in last; or [section 9.2](09-phase-06-fortiweb-waf.md#92-first-login-to-fortiweb) (admintimeout 30). |
| 5 | FortiWeb trial | Ends around 5–6 Dec 2026 | Check the days left; plan the demo before, or rebuild FortiWeb ([chapter 9](09-phase-06-fortiweb-waf.md)). |
| 6 | FortiGate memory logs | Older lines disappear; a stopped unit starts empty | Test right before you show the logs; the SIEM keeps 30 days. |
| 7 | FortiOS setup wizard | Setup screens after the first GUI login | Optimal › OK ([chapter 17](17-demo-script.md), "Prepare 60 minutes before"). It also switched automatic firmware upgrades off – fine for the demo. |
| 8 | Visualizer prediction for private endpoints | "Expected: blocked at App1 web VM – NSG nsg-app1-web blocks TCP 1433" although the loss is 0 % | The visualizer treats all of 10.4.0.0/16 as the App1 VM. Trust the loss and the bars; a fix needs a new visualizer package. |
| 9 | No traceroute on Ubuntu 24.04 | "Command 'traceroute' not found" | tracepath -n &lt;IP&gt; or mtr -n -r -c 3 &lt;IP&gt;. |
| 10 | DNS lookups of VPN users are denied | Red deny lines from 10.250.0.10 to 96.45.45.45/96.45.46.46 (UDP 53) and 10.250.0.255 (UDP 137) | Harmless: dns-mode auto hands out the FortiGate's DNS servers; policy 3 allows App1 only ([section 14.1](14-phase-11-forticlient.md#141-configure-the-edge-fortigate)). |
| 11 | FortiWeb event messages cut short in the SIEM | The msg column has only the first word | Read the column raw. Fixing the Vector parser is not tested yet. |
| 12 | GUI polling noise | Many events with log ID 0100038420 while GUIs are open; bursts of "Security Rating check completed" | Ignore them, or exclude them in queries. |
| 13 | API Management GatewayLogs | None in the SIEM until an API is called | S6 step 4. |
| 14 | Serial console history | Build commands and secrets typed during the build appear when you scroll up | Don't scroll up in front of the customer. |
| 15 | Windows restart pending | Windows may restart during the demo | Restart the jump and client VMs the day before. |
| 16 | Governance patch setting | A governance automation may change the VMs' patch mode (test subscription: AutomaticByPlatform with "bypass platform safety checks" and no maintenance configuration, so Azure didn't patch them) | Check the VMs' patch settings and uptime the day before a demo. |
| 17 | AKS node-image upgrades | Upgrade channel NodeImage without a maintenance window – an upgrade could start at any time | Check before the demo; add a planned maintenance window outside demo hours (for Jakarta use the UTC offset +07:00). |
| 18 | App Service planned maintenance | 7–21 Dec 2026 in Indonesia Central and Southeast Asia | Check Service Health the day before. |

---

<sub>[← Appendix I – Reset after the session](appendix-i-reset-after-the-session.md) · [Contents](README.md)</sub>
