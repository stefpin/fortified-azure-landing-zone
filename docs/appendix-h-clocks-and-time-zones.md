<sub>[← Appendix G – Demo values (first build)](appendix-g-demo-values-first-build.md) · [Contents](README.md) · [Appendix I – Reset after the session →](appendix-i-reset-after-the-session.md)</sub>

# Appendix H – Clocks and time zones

Log times only help when everyone reads them the same way. In the first build the Fortinet devices and the client VM run on US/Pacific time (UTC−8), the jump VM and the Linux servers on UTC, and your laptop on WIB (UTC+7) – so one event can appear at three different times. This appendix shows every clock, what changes when you switch the visible ones to Jakarta time, and how to do it safely.

| Component | Clock on 1 Dec 2026 | Recommendation and how |
|---|---|---|
| 5 FortiGates | US/Pacific (log field tz=-0800) | **Switch** – CLI: `config system global` › `set timezone "Asia/Jakarta"` › `end`. Check the exact name first with `set timezone ?`. Edge pair: only on the active unit (FGCP copies it to B). |
| FortiWeb | (GMT-8:00) Pacific Time; NTP not synchronising ("No suitable server found" every hour), clock a few seconds slow | **Switch** – GUI: System › Maintenance › System Time › Time Zone **(GMT+7:00) Bangkok, Hanoi, Jakarta**, daylight saving off, NTP server **time.windows.com** (the jump VM's NTP requests to it get answers through the same edge path). |
| Client VM (Windows 11) | Pacific Standard Time | **Switch** – PowerShell as administrator: `Set-TimeZone -Id "SE Asia Standard Time"`, then restart Edge. |
| Jump VM (Grafana and the visualizer show its browser time) | UTC | **Switch** – the same command, then restart Edge. |
| Ubuntu VMs: collector, ClickHouse, App1, DC and branch servers | Etc/UTC, synchronised with the Azure host | **Keep UTC.** |
| ClickHouse | UTC – config.xml's &lt;timezone&gt; is commented out, so it follows the VM's time zone at its next restart | **Keep UTC.** Use `toTimeZone(ts, 'Asia/Jakarta')` in queries ([section 11.8](11-phase-08-siem-clickhouse.md#118-check-that-logs-arrive)). Optional: set &lt;timezone&gt;UTC&lt;/timezone&gt; so it can never change by accident. |
| AKS, App Service, Key Vault, SQL, API Management, Event Hubs | UTC (Azure) | Leave as is. |
| Your laptop, Azure Portal | WIB | – |

### What doesn't change

- SIEM: the ts column is the time the row arrived in ClickHouse (UTC), not the device's clock – old and new rows stay in order.
- Visualizer: it matches log lines by their absolute event time and shows times in the browser's time zone.
- Azure platform logs carry UTC times (they end with Z).
- Nothing in the demo runs at a fixed local time: FortiGate automations react to events, every policy uses the schedule "always", the threat feeds refresh every 5 minutes and the feed job runs at minute 17 of every hour; the demo resource groups have no Azure auto-shutdown or maintenance schedule; automatic Ubuntu updates have been off since 24 Nov 2026.

### Risks and how to avoid them

| Risk | How to avoid it |
|---|---|
| ClickHouse silently changes its time zone at a restart if its VM's time zone changes | Keep the Linux VMs on UTC (optional: pin &lt;timezone&gt;UTC&lt;/timezone&gt;). |
| Device log times jump by 15 hours at the moment of the change | Change at least one day before the demo, then run fresh tests. |
| Edge HA pair out of step | Change only the active unit; check that `diagnose sys ha checksum cluster` shows equal numbers. |
| FortiWeb trial | Note the days left before and after. Never set FortiWeb's clock by hand. |
| Running programs keep the old time zone in their own log files | Cosmetic – don't restart services just for this. Restart Edge on both Windows VMs. |
| Windows daily tasks keep their clock time (the client's Edge updater moves from about 04:00 to 13:00 WIB) | Harmless – background updates. |

### Order of the change

1. Jump VM and client VM: `Set-TimeZone -Id "SE Asia Standard Time"`, restart Edge.
2. FortiGates: active edge unit (http://10.6.0.68 › CLI Console), then the VPN FortiGate, then the DC and branch FortiGates (serial consoles): `config system global` › `set timezone "Asia/Jakarta"` › `end`.
3. FortiWeb: System › Maintenance › System Time as in the table.
4. Check: new FortiGate rows in the SIEM carry tz=+0700; Grafana's time axis shows WIB; visualizer S1, S2 and S4 still show their evidence; the HA checksums are equal.

To undo, set the old values again: US/Pacific (FortiGates), (GMT-8:00) Pacific Time (FortiWeb), Pacific Standard Time (client VM), UTC (jump VM).

---

<sub>[← Appendix G – Demo values (first build)](appendix-g-demo-values-first-build.md) · [Contents](README.md) · [Appendix I – Reset after the session →](appendix-i-reset-after-the-session.md)</sub>
