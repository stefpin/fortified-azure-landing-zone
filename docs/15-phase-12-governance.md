<sub>[← 14. Phase 11 – Remote users with FortiClient](14-phase-11-forticlient.md) · [Contents](README.md) · [16. Phase 13 (optional) – FortiManager →](16-phase-13-fortimanager-optional.md)</sub>

# 15. Phase 12 – Governance and security baseline

**Azure Policy** checks every create/update request against rules. A policy with the **Deny** effect blocks non-compliant resources. In the Azure landing zone, policies are assigned at management-group level. In this shared demo subscription you assign them **only to the demo resource groups**.

## 15.1 Assign three built-in policies

| **Built-in policy** | **ID** | **Demo setting** |
|---|---|---|
| Allowed locations | e56962a6-4747-49cd-b67b-bf8b01975c4c | Only **indonesiacentral** |
| Network interfaces should not have public IPs | 83a86a26-fd1f-447c-b59d-e51f44264114 | No parameters |
| Require a tag on resources | 871b6d14-10aa-478d-b590-94f262ecfa99 | Tag name **Project** |

> **📍 Where:** Azure Cloud Shell (PowerShell)

Paste the block below. It first writes two small files (the parameter of the tag rule and a filter called a **resource selector**), then assigns the policies to the five Indonesia Central resource groups.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
# Two small files: the resource selector (skip VM extensions) for the tag rule
'[{"name":"skip-vm-extensions","selectors":[{"kind":"resourceType","notIn":["Microsoft.Compute/virtualMachines/extensions"]}]}]' | Set-Content ./skip-vm-extensions.json
'{ "tagName": { "value": "Project" } }' | Set-Content ./tag-params.json
foreach ($rg in $rgHub, $rgMgmt, $rgApp1, $rgApp2, $rgSiem) {
  $scope = az group show -n $rg --query id -o tsv
  az policy assignment create -n lz-allowed-locations --display-name "LZ - Allowed regions (Indonesia Central)" --policy e56962a6-4747-49cd-b67b-bf8b01975c4c --scope $scope --params '{ "listOfAllowedLocations": { "value": ["indonesiacentral"] } }' -o none
  az policy assignment create -n lz-require-project-tag --display-name "LZ - Require the Project tag" --policy 871b6d14-10aa-478d-b590-94f262ecfa99 --scope $scope --params "@tag-params.json" --resource-selectors "@skip-vm-extensions.json" -o none
  if ($rg -ne $rgHub) {
    az policy assignment create -n lz-no-public-ip-on-nic --display-name "LZ - No public IPs on network cards" --policy 83a86a26-fd1f-447c-b59d-e51f44264114 --scope $scope -o none
  }
}
foreach ($rg in $rgHub, $rgMgmt, $rgApp1, $rgApp2, $rgSiem) { "$rg : " + ((az policy assignment list -g $rg --query "[?starts_with(name,'lz-')].name" -o tsv) -join ", ") }
```

> **✅ Check:** The last command lists **14 assignments**: lz-allowed-locations and lz-require-project-tag in all five resource groups (10), and lz-no-public-ip-on-nic in the four groups other than rg-lz-demo-hub (4).

> **💡 Why:** The tag rule skips **VM extensions**: Azure adds them without your tags – for example when you use Run Command (the traffic visualizer installer of [chapter 18](18-traffic-visualizer.md) does) or when Defender installs its agents – and the rule would block them.
>
> The hub is left out of the "no public IP on network cards" rule because the VPN FortiGate's network card has a public IP by design. The on-premises and client groups simulate places outside Azure Indonesia Central and get no assignments.

> [!NOTE]
> New assignments can take **up to 30 minutes** to be enforced. Assign them at least 30 minutes before the demo.

## 15.2 Test the guardrails (scenario S12)

**▶ Azure Cloud Shell (PowerShell) – each of these should FAIL with RequestDisallowedByPolicy**

```powershell
# 1. Wrong region (Allowed locations)
az network public-ip create -g $rgApp1 -n pip-policy-test -l southeastasia --sku Standard --tags Project=LZ-Demo -o none
# 2. Missing Project tag (Require a tag)
az network nsg create -g $rgApp1 -n nsg-policy-test -l $loc -o none
# 3. Network card with a public IP (No public IP on NICs) - first create an allowed public IP, then try to attach it
az network public-ip create -g $rgApp1 -n pip-policy-test2 -l $loc --sku Standard --tags Project=LZ-Demo -o none
az network nic create -g $rgApp1 -n nic-policy-test --vnet-name $app1Vnet --subnet snet-web --public-ip-address pip-policy-test2 --tags Project=LZ-Demo -o none
# Clean up the allowed test public IP
az network public-ip delete -g $rgApp1 -n pip-policy-test2
```

> **✅ Check:** Tests 1, 2 and the NIC creation in test 3 fail with **RequestDisallowedByPolicy** and name the policy assignment.
>
> Azure Portal › **Policy** › **Compliance**: the Contoso demo assignments are listed with their compliance state.

## 15.3 Microsoft Defender for Cloud

In the test subscription, the owner had enabled paid Defender plans for the whole subscription (Servers Plan 2, Containers, SQL, App Service, Key Vault, Defender CSPM and others). They covered the demo resources automatically and added roughly US$ 160 for two weeks ([chapter 21](21-cost-control.md)).

> **📍 Where:** Azure Portal › search Microsoft Defender for Cloud › Recommendations

1. Open **Microsoft Defender for Cloud › Recommendations**.
2. Add a filter: **Resource group** contains rg-lz-demo.
3. Show the customer 2–3 recommendations (for example management ports, disk encryption or diagnostic logs) and explain how Defender CSPM and workload protection would work for Contoso.

> [!WARNING]
> Don't change the plans in Environment settings just for the demo: they apply to the whole subscription. Defender may report that it can't install agents on the FortiGate and FortiWeb VMs – that is expected for network appliances.

## 15.4 Budget alert

> **📍 Where:** Azure Portal › search **Cost Management** › **Budgets** › **+ Add**

1. Scope: your subscription (click **Scope** at the top if a different scope is shown).
1. Click **Add filter** › **Tag** › **Project** › value **LZ-Demo**.
1. Name: **lz-demo-budget**. Reset period: **Monthly**. Amount: **1000** (USD). Click **Next**.
1. Alert conditions: **Actual** at **50%**, **80%** and **100%**. Alert recipients: your email. Click **Create**.

## 15.5 Check that the governance automation left the demo rules in place

Many enterprise subscriptions run a governance automation that removes network rules it considers risky and attaches an empty network security group to subnets that have none. In the test subscription it deleted a rule that allowed TCP 22/443 from one laptop IP within an hour, but it left a rule that allowed IPsec (UDP 500/4500) from one IP in place for more than an hour. It is not known whether it removes the demo's web rules (TCP 80/8080), so check all rules.

> **📍 Where:** Azure Cloud Shell (PowerShell) – 60 minutes after [chapter 13](13-phase-10-sdwan-ipsec.md), and again the day before the demo

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az network nsg rule list -g $rgHub --nsg-name nsg-hub-fgt-int -o table
az network nsg rule list -g $rgHub --nsg-name nsg-hub-fgt-vpn -o table
az network nsg rule list -g $rgSim --nsg-name nsg-sim-dc-wan -o table
az network nsg rule list -g $rgSim --nsg-name nsg-sim-dc-isp2 -o table
az network nsg rule list -g $rgSim --nsg-name nsg-sim-br-wan -o table
az network nsg rule list -g $rgSiem --nsg-name nsg-siem -o table
az network nsg rule list -g $rgApp1 --nsg-name nsg-app1-web -o table
az network nsg rule list -g $rgClient --nsg-name nsg-lz-client -o table
$q = "resourcechanges | where tostring(properties.targetResourceId) has 'rg-lz-demo' | where tostring(properties.targetResourceType) =~ 'microsoft.network/networksecuritygroups' | extend ts = todatetime(properties.changeAttributes.timestamp), who = tostring(properties.changeAttributes.changedBy) | project ts, who, nsg = tostring(properties.targetResourceId) | order by ts desc"
az graph query -q $q --first 20 -o table
```

| Network security group | Rules that must exist |
|---|---|
| nsg-hub-fgt-int | Allow-Web-From-Client (TCP 80, 8080), Allow-IPsec-From-Client (UDP 500, 4500), Allow-Azure-Transit, Allow-Transit-To-Azure (outbound) |
| nsg-hub-fgt-vpn | Allow-IPsec-From-Sites (UDP 500, 4500 from the DC and branch public IPs), Allow-Azure-To-OnPrem, Allow-OnPrem-To-Azure (outbound) |
| nsg-sim-dc-wan | Allow-IPsec-From-Hub-Branch, Allow-DC-LAN-Transit, Allow-Transit-To-DC-LAN (outbound) |
| nsg-sim-dc-isp2 | Allow-IPsec-From-Hub |
| nsg-sim-br-wan | Allow-IPsec-From-Hub-DC, Allow-Branch-LAN-Transit, Allow-Transit-To-Branch-LAN (outbound) |
| nsg-hub-fwb | Allow-Web-To-FortiWeb |
| nsg-siem | Allow-Syslog, Allow-ClickHouse-Grafana, Allow-SSH-Bastion, Allow-Feeds-From-Edge (TCP 80 from 10.6.0.64/26), Allow-TrafficViz-Agent (TCP 7799 from 10.6.1.68, [chapter 18](18-traffic-visualizer.md)), Deny-All-Other-Inbound |
| nsg-app1-web | Allow-HTTP-Internal, Allow-ICMP-Internal, Allow-SSH-Bastion-Jump, Allow-TrafficViz-Agent ([chapter 18](18-traffic-visualizer.md)), Deny-All-Other-Inbound |
| nsg-lz-client | Allow-TrafficViz-From-Edge (TCP 7799 from &lt;EDGE_PIP&gt;, [chapter 18](18-traffic-visualizer.md)) |

> **✅ Check:** All rules exist. In the change list, changes made by a governance automation show that automation's application, not a person.

> [!NOTE]
> If a rule was removed, create it again with the command from [section 5.2](05-phase-02-hub-network.md#52-hub-network-nsgs-and-route-table), 11.9, 12.2, 12.3 or 13.2 – the visualizer rules by running its installer again ([section 18.3](18-traffic-visualizer.md#183-install-the-agents-and-the-controller-from-azure-cloud-shell)). If the automation keeps removing a rule, ask the subscription owner about an exception. Never re-create a management rule (22, 443, 3389) from the internet.

> [!NOTE]
> Some governance automations also change the VMs' patch mode (in the test subscription to **AutomaticByPlatform** with "bypass platform safety checks on user schedule" and no maintenance configuration, so Azure didn't patch them). Check the VMs' patch settings and uptime the day before a demo ([chapter 19](19-validation-checklist.md)).

---

<sub>[← 14. Phase 11 – Remote users with FortiClient](14-phase-11-forticlient.md) · [Contents](README.md) · [16. Phase 13 (optional) – FortiManager →](16-phase-13-fortimanager-optional.md)</sub>
