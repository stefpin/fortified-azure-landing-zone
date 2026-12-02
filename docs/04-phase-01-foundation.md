<sub>[← 3. Before you start](03-before-you-start.md) · [Contents](README.md) · [5. Phase 2 – Hub network, load balancers and the hub FortiGates →](05-phase-02-hub-network.md)</sub>

# 4. Phase 1 – Foundation

In this phase you create the resource groups, check the Fortinet Marketplace terms, create a Log Analytics workspace and build the client VM that replaces your laptop.

## 4.1 Create the resource groups

> **📍 Where:** Azure Cloud Shell (PowerShell). Paste the variables block ([section 3.7](03-before-you-start.md#37-the-variables-block)) first.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az group create -n $rgHub    -l $loc    --tags $tags -o table
az group create -n $rgMgmt   -l $loc    --tags $tags -o table
az group create -n $rgApp1   -l $loc    --tags $tags -o table
az group create -n $rgApp2   -l $loc    --tags $tags -o table
az group create -n $rgSiem   -l $loc    --tags $tags -o table
az group create -n $rgClient -l $locSim --tags $tags -o table
az group create -n $rgSim    -l $locSim --tags $tags -o table
```

> **✅ Check:** Azure Portal › Resource groups › filter rg-lz-demo: 7 resource groups – five in Indonesia Central, rg-lz-demo-onprem and rg-lz-demo-client in Southeast Asia.

> [!NOTE]
> Portal alternative: Resource groups › **+ Create** › **Basics** tab: Subscription = your subscription, Resource group = name, Region = region › **Tags** tab: add Project, Owner, DeleteAfter › **Review + create** › **Create**. Repeat for each new resource group.

## 4.2 Register the Azure resource providers

A **resource provider** is the Azure service that creates a type of resource (for example Microsoft.ContainerService creates AKS). Most subscriptions already have them registered; running the command again is harmless.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
foreach ($p in "Microsoft.Network","Microsoft.Compute","Microsoft.ContainerService","Microsoft.ApiManagement","Microsoft.EventHub","Microsoft.Web","Microsoft.Sql","Microsoft.KeyVault","Microsoft.OperationalInsights","Microsoft.Insights","Microsoft.ManagedIdentity") { az provider register --namespace $p }
az provider list --query "[?namespace=='Microsoft.ContainerService' || namespace=='Microsoft.ApiManagement' || namespace=='Microsoft.EventHub'].{Provider:namespace, State:registrationState}" -o table
```

> **✅ Check:** All providers show **Registered** (it can take a few minutes; run the second line again if you see **Registering**).

## 4.3 Check the Fortinet Marketplace terms (BYOL images)

Before Azure can create a VM from a Marketplace image, the subscription must accept the publisher's legal terms once per image plan. The commands below accept the terms (running them again is harmless) and then show the result. If you switch to the ARM64 FortiGate image later ([section 3.6](03-before-you-start.md#36-check-that-the-1-vcpu-fortigate-size-can-be-created)), run the first command again with the ARM64 variables loaded: it is a different image plan.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az vm image terms accept --urn $fgtImage -o none
az vm image terms accept --urn $fwbImage -o none
az vm image terms show --urn $fgtImage --query accepted -o tsv
az vm image terms show --urn $fwbImage --query accepted -o tsv
```

> **✅ Check:** Both lines print true.

> [!NOTE]
> BYOL ("bring your own licence") images have no Fortinet software charge. Pay-as-you-go images could not be deployed in the test subscription.

## 4.4 Create the Log Analytics workspace

A **Log Analytics workspace** is Azure’s own log database. In this demo it keeps a copy of some Azure platform logs (ClickHouse is the main SIEM).

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az monitor log-analytics workspace create -g $rgMgmt -n law-lz-demo -l $loc --retention-time 30 --tags $tags -o table
```

> **✅ Check:** The command shows **ProvisioningState = Succeeded**.

## 4.5 Create the client VM (replaces your laptop)

The client VM is a Windows 11 PC in Azure Southeast Asia. It is **not** connected to the landing zone: its traffic reaches the hub over the internet, exactly like a real user. It has a fixed public IP (&lt;CLIENT_PIP&gt;) that the hub firewall rules allow, and no inbound ports at all – you open it with Bastion Developer, which is free.

> **📍 Where:** Azure Cloud Shell (PowerShell) – variables block loaded

**▶ Azure Cloud Shell (PowerShell) – network, public IP and the newest Windows 11 Pro image**

```powershell
az network nsg create -g $rgClient -n nsg-lz-client -l $locSim --tags $tags -o none
az network vnet create -g $rgClient -n vnet-lz-client -l $locSim --address-prefixes 10.100.0.0/24 --subnet-name snet-client --subnet-prefixes 10.100.0.0/24 --network-security-group nsg-lz-client --tags $tags -o none
az network public-ip create -g $rgClient -n pip-lz-client -l $locSim --sku Standard --allocation-method Static --tags $tags -o none
az vm image list-skus -l $locSim -p MicrosoftWindowsDesktop -f windows-11 --query "[?contains(name,'-pro')].name" -o tsv
```

The last command lists Windows 11 Pro versions, for example win11-25h2-pro and win11-26h2-pro. Use **win11-26h2-pro**: Azure blocks win11-24h2-pro after 20 Jan 2027 and names 26h2 as its replacement. Then create the VM:

**▶ Azure Cloud Shell (PowerShell) – create the client VM**

```powershell
$winImage = "MicrosoftWindowsDesktop:windows-11:win11-26h2-pro:latest"   # Windows 11 Pro 26H2
$clientSubnetId = az network vnet subnet show -g $rgClient --vnet-name vnet-lz-client -n snet-client --query id -o tsv
az vm create -g $rgClient -n vm-lz-client -l $locSim --image $winImage --size Standard_B2as_v2 --subnet $clientSubnetId --public-ip-address pip-lz-client --nsg "" --admin-username $vmUser --admin-password $vmPass --license-type Windows_Client --os-disk-delete-option Delete --nic-delete-option Delete --tags $tags -o table
$clientPip = az network public-ip show -g $rgClient -n pip-lz-client --query ipAddress -o tsv
"CLIENT_PIP = $clientPip"
```

> **✅ Check:** The VM is created and CLIENT_PIP is printed. Write it into ENVIRONMENT.txt. The network security group nsg-lz-client has no inbound rules.

> [!WARNING]
> If az vm create fails with **AllocationFailed**, Azure has no free hardware for Standard_B2as_v2 right now (this happened in Southeast Asia on 20 Nov 2026). Delete the failed VM with `az vm delete -g $rgClient -n vm-lz-client --yes` and run the create command again with `--size Standard_D2s_v5` (tested; about US$ 0.12 instead of 0.094 per hour).
>
> The two --…-delete-option Delete settings make sure the disk and network card are deleted together with the VM.

> [!WARNING]
> --license-type Windows_Client confirms that you have an eligible Windows licence (Microsoft 365 E3/E5 or Windows E3/E5). Without one, use Windows Server 2022 instead (image MicrosoftWindowsServer:WindowsServer:2022-datacenter-azure-edition:latest, without --license-type).

**▶ Azure Cloud Shell (PowerShell) – Bastion Developer for the client VNet (free)**

```powershell
az network bastion create -g $rgClient -n bas-lz-client -l $locSim --sku Developer --vnet-name vnet-lz-client --query "{name:name,sku:sku.name,state:provisioningState}" -o table
```

> **✅ Check:** The output shows Developer and Succeeded after about a minute. If Cloud Shell asks to install the **bastion** extension, answer Y.

> **📍 Where:** Azure Portal › Virtual machines › vm-lz-client › Connect › Bastion

1. Open **Virtual machines › vm-lz-client**. In the left menu click **Connect › Bastion** (on some portal versions: **Connect via Bastion**). The page shows "Using Bastion: bas-lz-client".
2. Authentication Type: **VM Password**. Username: azureuser. Password: your $vmPass. Keep **Open in new browser tab** ticked and click **Connect**. If the browser asks whether the page may see the clipboard, click **Allow**.
3. Windows finishes its first start. On the privacy pages click **Next** until the last one, then **Accept**. Open **Microsoft Edge**.

> **✅ Check:** In Edge on the client VM, open https://ifconfig.me – it shows &lt;CLIENT_PIP&gt;.

> [!TIP]
> To paste text into the client VM (for example a password or key), click the **clipboard icon** at the top right of the Bastion window, paste the text into the box with Ctrl+V, click **OK**, then press Ctrl+V inside the VM. Pressing Ctrl+V directly in the VM does not use your laptop's clipboard.
>
> Afterwards, open the clipboard box again, delete the text and click OK.

> [!NOTE]
> Bastion Developer allows one connection at a time and only in the browser. That is enough for the demo.

---

<sub>[← 3. Before you start](03-before-you-start.md) · [Contents](README.md) · [5. Phase 2 – Hub network, load balancers and the hub FortiGates →](05-phase-02-hub-network.md)</sub>
