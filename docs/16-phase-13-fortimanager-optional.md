<sub>[← 15. Phase 12 – Governance and security baseline](15-phase-12-governance.md) · [Contents](README.md) · [17. Running the demo (script) →](17-demo-script.md)</sub>

# 16. Phase 13 (optional) – FortiManager

**FortiManager** is Fortinet’s central management tool. In production Contoso will manage all FortiGates (Azure hub, DC, branches) from FortiManager. In the demo it is optional; the free trial manages up to 3 devices.

## 16.1 Create the FortiManager VM

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az vm image terms accept --urn fortinet:fortinet-fortimanager:fortinet-fortimanager:7.6.8 -o table
$mgmtSubnetId = az network vnet subnet show -g $rgHub --vnet-name $hubVnet -n snet-mgmt --query id -o tsv
az vm create -g $rgMgmt -n vm-lz-fmg -l $loc --image fortinet:fortinet-fortimanager:fortinet-fortimanager:7.6.8 --size Standard_D4s_v5 --zone 1 --subnet $mgmtSubnetId --private-ip-address 10.6.1.69 --public-ip-address "" --nsg "" --admin-username fmgadmin --admin-password $vmPass --authentication-type password --security-type Standard --data-disk-sizes-gb 80 --tags $tags -o table
```

## 16.2 Activate the trial and connect the hub FortiGates

1. Jump VM › Edge › https://10.6.1.69 › log in as **fmgadmin**.
1. On the licence screen choose **Free Trial** and sign in with a FortiCloud account (create one at [https://support.fortinet.com](https://support.fortinet.com) if needed). FortiManager restarts.
1. Active edge FortiGate (http://10.6.0.68) › CLI Console › paste the block below, then do the same on the VPN FortiGate. The edge cluster registers itself as one device.
1. FortiManager › **Device Manager** › **Device &amp; Groups** › **Unauthorized Devices** (or the notification banner) › select the edge cluster and the VPN FortiGate › **Authorize** › ADOM **root** › **OK**.
1. Optionally run the **Import Policy Package** wizard to show the hub policies in FortiManager.

**▶ FortiGate CLI Console – active edge FortiGate and VPN FortiGate**

```text
config system central-management
    set type fortimanager
    set fmg "10.6.1.69"
end
```

> **✅ Check:** FortiManager › Device Manager shows the edge cluster (with both members) and the VPN FortiGate with status Connected (green).

> [!NOTE]
> The FortiManager trial manages at most 3 devices. The edge cluster counts as one device, so you can add the DC FortiGate as the third. With the fallback of [section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form) the two edge FortiGates count as two devices – then leave the DC and the branch out. Fortinet documents that the free FortiGate licence does not limit encryption for FortiManager communication.

---

<sub>[← 15. Phase 12 – Governance and security baseline](15-phase-12-governance.md) · [Contents](README.md) · [17. Running the demo (script) →](17-demo-script.md)</sub>
