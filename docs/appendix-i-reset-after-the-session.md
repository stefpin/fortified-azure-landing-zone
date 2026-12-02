<sub>[← Appendix H – Clocks and time zones](appendix-h-clocks-and-time-zones.md) · [Contents](README.md) · [Appendix J – Known quirks and open items (1 Dec 2026) →](appendix-j-known-quirks-and-open-items-1-dec-2026.md)</sub>

# Appendix I – Reset after the session

Do these steps after every customer session and every rehearsal:

1. Visualizer: **Stop all**, then **Clear finished**.
2. Client VM: FortiClient tray icon › **Disconnect**.
3. If S7 was interrupted: DC serial console › block **ISP 1 up** ([section 18.8](18-traffic-visualizer.md#188-demo-scenes-for-the-customer-session), scene 2). Check with `diagnose sys sdwan member` – both members up.
4. Edge A active: if http://10.6.0.68 shows LZ-HUB-EDGE-B, follow [section 17.10](17-demo-script.md#1710-s10--fortigate-ha-failover-across-availability-zones) step 8.
   - Check: `Get-LbHealth` shows 10.6.0.69 Up and 10.6.0.70 Down.
5. FortiGate and FortiWeb GUIs: remove filters (right-click a column header › Remove All Filters) and log out (user menu at the top right).
6. Serial consoles: type `exit` in each, then close the tabs.
7. Cloud Shell: close it (the variables disappear anyway).
8. If you won't demo for some days: stop the VMs ([chapter 21](21-cost-control.md)). The FortiWeb trial keeps counting while the VM is stopped.

---

<sub>[← Appendix H – Clocks and time zones](appendix-h-clocks-and-time-zones.md) · [Contents](README.md) · [Appendix J – Known quirks and open items (1 Dec 2026) →](appendix-j-known-quirks-and-open-items-1-dec-2026.md)</sub>
