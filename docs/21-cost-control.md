<sub>[← 20. Troubleshooting](20-troubleshooting.md) · [Contents](README.md) · [22. Clean-up (delete the demo) →](22-clean-up.md)</sub>

# 21. Cost control

## 21.1 Cost estimate (Azure list prices, USD, November 2026)

Prices are Azure retail prices for Indonesia Central and Southeast Asia. Indonesia Central has no published price for Standard_F1als_v7 yet, so the Southeast Asia price is used. Fortinet software costs nothing in this design. Your actual price can differ (discounts, currency, data transfer).

| Item | Qty | US$/hour | 14 days 24x7 | 14 days, 100 running hours |
|---|---|---|---|---|
| FortiGate VMs (Standard_F1als_v7) | 5 | 0.380 | 127.68 | 38.00 |
| FortiWeb VM (Standard_D2s_v5) | 1 | 0.108 | 36.29 | 10.80 |
| Jump VM (Standard_B2s_v2, Windows) | 1 | 0.104 | 34.94 | 10.40 |
| Client VM (Standard_B2as_v2, Windows 11 with your licence) | 1 | 0.094 | 31.72 | 9.44 |
| App1 web VM (Standard_D2s_v5) | 1 | 0.108 | 36.29 | 10.80 |
| AKS nodes (Standard_D4ls_v5) | 2 | 0.352 | 118.27 | 35.20 |
| Collector VM (Standard_D2s_v5) | 1 | 0.108 | 36.29 | 10.80 |
| ClickHouse VM (Standard_D4s_v5) | 1 | 0.216 | 72.58 | 21.60 |
| Simulated servers (Standard_B2ats_v2) | 2 | 0.024 | 7.93 | 2.36 |
| **Subtotal – VMs (can be stopped)** |  | 1.494 | 501.99 | 149.40 |
| Azure Bastion Basic (hub) | 1 | 0.190 | 63.84 | 63.84 |
| Bastion Developer (client VM) | 1 | 0.000 | 0.00 | 0.00 |
| Load balancers (AKS internal, edge internal, edge public) | 3 | 0.075 | 25.20 | 25.20 |
| Public IPs (Standard) | 7 | 0.035 | 11.76 | 11.76 |
| Private endpoints | 4 | 0.040 | 13.44 | 13.44 |
| API Management Developer | 1 | 0.066 | 22.11 | 22.11 |
| App Service B1 Linux | 1 | 0.017 | 5.71 | 5.71 |
| Event Hubs Standard (1 TU) | 1 | 0.120 | 40.32 | 40.32 |
| Azure SQL Basic | 1 | 0.007 | 2.25 | 2.25 |
| **Subtotal – always-on services** |  | 0.550 | 184.63 | 184.63 |
| Managed disks (billed even when VMs are stopped) |  |  | ≈ 50 | ≈ 50 |
| Other (Log Analytics, private DNS, data transfer) |  |  | ≈ 15 | ≈ 15 |
| Defender for Cloud plans already enabled on the subscription (rough) |  |  | ≈ 162 | ≈ 82 |
| Fortinet software (free licences) |  |  | 0 | 0 |
| **Total estimate** |  |  | **≈ US$ 915** | **≈ US$ 480** |

> [!NOTE]
> Without the Defender plans the totals would be about US$ 750 and US$ 400. FortiManager (optional) adds about US$ 0.216 per hour. If the client VM needs its fallback size Standard_D2s_v5 ([section 4.5](04-phase-01-foundation.md#45-create-the-client-vm-replaces-your-laptop)), add about US$ 9 (24x7) or US$ 3 (100 hours).
>
> The first build differs in two places: the three hub FortiGates run on Standard_D1pls_v7 (ARM64, US$ 0.0507 per hour each instead of 0.076 – about US$ 25 less for 14 days 24x7), and App Service runs on P0v3 instead of B1 because B1 had no capacity (more expensive – check the current price).
>
> The LZ Traffic Visualizer ([chapter 18](18-traffic-visualizer.md)) adds no Azure resources and no cost.

## 21.2 Stop everything after the demo day

**▶ Azure Cloud Shell (PowerShell) – stop (deallocate) VMs and AKS**

```powershell
foreach ($rg in $rgHub, $rgMgmt, $rgApp1, $rgSiem, $rgSim, $rgClient) {
  $ids = az vm list -g $rg --query "[].id" -o tsv
  if ($ids) { az vm deallocate --ids $ids --no-wait }
}
az aks stop -g $rgApp2 -n aks-lz-demo --no-wait
"Stop requested. VMs show 'VM deallocated' after a few minutes."
```

> [!NOTE]
> The free FortiGate licences survive stop and start (tested on 20 Nov 2026). The FortiWeb trial keeps counting days while the VM is stopped.
>
> Some enterprise subscriptions stop VMs by themselves at night (in the test subscription an automation once deallocated all demo VMs at night). If yours does, add the exemption tag it expects to $tags ([section 3.7](03-before-you-start.md#37-the-variables-block)). If the VMs are stopped anyway, start them with [section 21.3](#213-start-everything-before-the-next-demo).

## 21.3 Start everything before the next demo

**▶ Azure Cloud Shell (PowerShell) – start the FortiGates first, then the rest**

```powershell
az vm start -g $rgHub -n vm-lz-hub-edge-a --no-wait
az vm start -g $rgHub -n vm-lz-hub-edge-b --no-wait
az vm start -g $rgHub -n vm-lz-hub-vpn --no-wait
az vm start -g $rgSim -n vm-lz-dc-fgt --no-wait
az vm start -g $rgSim -n vm-lz-br-fgt --no-wait
Start-Sleep -Seconds 180
foreach ($rg in $rgHub, $rgMgmt, $rgApp1, $rgSiem, $rgSim, $rgClient) {
  $ids = az vm list -g $rg --query "[].id" -o tsv
  if ($ids) { az vm start --ids $ids --no-wait }
}
az aks start -g $rgApp2 -n aks-lz-demo --no-wait
"Start requested. Wait 10 minutes, then run the validation checklist (chapter 19)."
```

> [!NOTE]
> The DC FortiGate repairs its ISP 2 and branch tunnels by itself after the start (block 13-G2). The traffic visualizer starts with the jump VM; check its 8 agents ([section 18.9](18-traffic-visualizer.md#189-after-the-demo-restarts-and-the-nightly-shutdown)).

> [!TIP]
> Bastion costs about US$ 4.50 per day even when unused. If there are several days between demos, delete it (`az network bastion delete -g $rgHub -n bas-lz-hub`) and create it again with [section 6.3](06-phase-03-fortigate-ha-bastion-jump.md#63-create-azure-bastion) when needed.

---

<sub>[← 20. Troubleshooting](20-troubleshooting.md) · [Contents](README.md) · [22. Clean-up (delete the demo) →](22-clean-up.md)</sub>
