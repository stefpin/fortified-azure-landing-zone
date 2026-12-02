<sub>[← 9. Phase 6 – FortiWeb WAF and publishing App1](09-phase-06-fortiweb-waf.md) · [Contents](README.md) · [11. Phase 8 – SIEM with ClickHouse →](11-phase-08-siem-clickhouse.md)</sub>

# 10. Phase 7 – App2: AKS, App Service and API Management

App2 shows modern application services: **AKS** (Azure Kubernetes Service, which runs containers), **App Service** (a managed web-app platform) and **API Management** (an API gateway). All of them are private and their outbound traffic goes through the FortiGate.

## 10.1 Create the private AKS cluster

| **AKS setting used** | **Simple explanation** |
|---|---|
| Private cluster | The Kubernetes API (the management endpoint) has only a private IP. You manage the cluster with `az aks command invoke`, which runs kubectl commands for you inside Azure. |
| Azure CNI Overlay + Cilium | Nodes get IPs from snet-aks; pods get IPs from a separate private range (192.168.0.0/16) that does not use VNet addresses. Cilium is the high-performance networking/security engine. |
| Outbound type userDefinedRouting | AKS does not create its own internet exit. It uses the route table of snet-aks (0.0.0.0/0 → FortiGate). So the FortiGate controls AKS internet access. |
| 2 nodes, Standard_D4ls_v5, zones 1 and 2 | The minimum for a system node pool. Nodes are spread over two availability zones. |
| User-assigned identity with Network Contributor | AKS needs permission to use the subnet and route table and to create the internal load balancer. |

> **📍 Where:** Azure Cloud Shell (PowerShell)

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$aksSubnetId = az network vnet subnet show -g $rgApp2 --vnet-name $app2Vnet -n snet-aks --query id -o tsv
az identity create -g $rgApp2 -n id-aks-lz-demo -l $loc --tags $tags -o none
$aksIdentityId = az identity show -g $rgApp2 -n id-aks-lz-demo --query id -o tsv
$aksPrincipal  = az identity show -g $rgApp2 -n id-aks-lz-demo --query principalId -o tsv
$rgApp2Id      = az group show -n $rgApp2 --query id -o tsv
az role assignment create --assignee-object-id $aksPrincipal --assignee-principal-type ServicePrincipal --role "Network Contributor" --scope $rgApp2Id -o none
Start-Sleep -Seconds 90
az aks create -g $rgApp2 -n aks-lz-demo -l $loc --tier free --node-count 2 --node-vm-size Standard_D4ls_v5 --zones 1 2 --network-plugin azure --network-plugin-mode overlay --network-dataplane cilium --pod-cidr 192.168.0.0/16 --vnet-subnet-id $aksSubnetId --outbound-type userDefinedRouting --enable-private-cluster --assign-identity $aksIdentityId --generate-ssh-keys --tags $tags --no-wait
"AKS creation started. It takes about 10-15 minutes."
```

> [!NOTE]
> `Start-Sleep -Seconds 90` waits 90 seconds so that the new role assignment is active before AKS is created.

> **✅ Check:** Run `az aks show -g $rgApp2 -n aks-lz-demo --query "{state:provisioningState, private:apiServerAccessProfile.enablePrivateCluster}" -o table` every few minutes until **state = Succeeded** and **private = True**.
>
> FortiGate GUI › **Log &amp; Report** › **Forward Traffic**: you see sessions from the AKS nodes (10.5.0.x) to Microsoft addresses (container images and AKS management). This proves AKS internet traffic goes through the FortiGate.

> [!WARNING]
> If AKS creation fails with an error that mentions outbound connectivity (for example **OutboundConnFailVMExtensionError**), the nodes could not reach the internet. Check FortiGate policy **azure-to-internet** ([section 6.6](06-phase-03-fortigate-ha-bastion-jump.md#66-edge-fortigate-configuration)), the route table rt-app2, and the FortiGate forward-traffic log for denied sessions from 10.5.0.x. Then delete the failed cluster (`az aks delete -g $rgApp2 -n aks-lz-demo --yes`) and create it again.

## 10.2 Deploy the App2 sample application

The sample is Microsoft’s "AKS hello world" container. The Kubernetes **Service** of type LoadBalancer with the **internal** annotation creates an Azure **internal** load balancer with the fixed IP **10.5.3.250**.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
@'
apiVersion: apps/v1
kind: Deployment
metadata:
  name: hello-app2
spec:
  replicas: 2
  selector:
    matchLabels:
      app: hello-app2
  template:
    metadata:
      labels:
        app: hello-app2
    spec:
      containers:
      - name: hello
        image: mcr.microsoft.com/azuredocs/aks-helloworld:v1
        ports:
        - containerPort: 80
        env:
        - name: TITLE
          value: "LZ Demo - App2 on AKS"
---
apiVersion: v1
kind: Service
metadata:
  name: hello-app2
  annotations:
    service.beta.kubernetes.io/azure-load-balancer-internal: "true"
    service.beta.kubernetes.io/azure-load-balancer-ipv4: "10.5.3.250"
spec:
  type: LoadBalancer
  selector:
    app: hello-app2
  ports:
  - port: 80
    targetPort: 80
'@ | Set-Content -Path ./app2.yaml
az aks command invoke -g $rgApp2 -n aks-lz-demo --command "kubectl apply -f app2.yaml" --file ./app2.yaml
Start-Sleep -Seconds 60
az aks command invoke -g $rgApp2 -n aks-lz-demo --command "kubectl get pods,svc -o wide"
```

> **✅ Check:** The two **hello-app2** pods are **Running**.
>
> Service **hello-app2** shows **EXTERNAL-IP 10.5.3.250** (for an internal load balancer this column shows the private IP). If it still shows &lt;pending&gt;, wait one minute and run the last command again.
>
> On the jump VM, Edge → http://10.5.3.250 shows **LZ Demo - App2 on AKS**.

> [!NOTE]
> In YAML files the **spaces at the start of each line are important**. If kubectl reports a YAML error, the indentation was changed during copy/paste.

## 10.3 Publish App2 through FortiWeb (port 8080)

The FortiGate VIP for port 8080 already exists ([section 6.6](06-phase-03-fortigate-ha-bastion-jump.md#66-edge-fortigate-configuration)). Now add the App2 objects to the FortiWeb.

> **📍 Where:** Jump VM › Edge › FortiWeb (https://10.6.1.36:8443)

First move FortiWeb's own HTTP management port away from 8080 – on Azure the FortiWeb image uses 8080 for its HTTP admin page, which would clash with the App2 policy on port 8080. Paste this in the FortiWeb CLI (FortiWeb GUI › &gt;_ icon, or the serial console of vm-lz-fwb):

**▶ FortiWeb CLI**

```text
config system global
    set admin-port 8081
end
```

> [!NOTE]
> Your browser session stays open: the management page you use is HTTPS on port 8443, which doesn't change.

1. Create a service for port 8080: **Server Objects** › **Service** › **Custom Service** › **Create New**. Name: **HTTP-8080**. Protocol: **TCP**. Port: **8080**. Click **OK**.
1. Create the server pool: **Server Objects** › **Server** › **Server Pool** › **Create New**. Name: **pool-app2**, Type: **Reverse Proxy**, **Single Server** › **OK**. Add a server: IP **10.5.3.250**, Port **80**, Status **Enable** › **OK**.
1. Create the server policy: **Policy** › **Server Policy** › **Create New**. Name: **pol-app2**. Deployment Mode: **Single Server/Server Balance**. Virtual Server: **vs-fwb**. Server Pool: **pool-app2**. HTTP Service: **HTTP-8080**. Web Protection Profile: **Inline Standard Protection**. Click **OK**.

> [!TIP]
> CLI alternative to steps 1–3 (tested in the first build) – paste it in the FortiWeb CLI instead:

**▶ FortiWeb CLI – service, server pool and server policy for App2**

```text
config server-policy service custom
    edit "HTTP-8080"
        set port 8080
    next
end
config server-policy server-pool
    edit "pool-app2"
        set type reverse-proxy
        set protocol HTTP
        set server-balance disable
        config pserver-list
            edit 1
                set ip 10.5.3.250
                set port 80
            next
        end
    next
end
config server-policy policy
    edit "pol-app2"
        set deployment-mode server-pool
        set protocol HTTP
        set vserver "vs-fwb"
        set service "HTTP-8080"
        set web-protection-profile "Inline Standard Protection"
        set server-pool "pool-app2"
    next
end
show server-policy policy
```

> [!NOTE]
> If FortiWeb does not allow a second policy on the same virtual server, create a second virtual server **vs-fwb-8080** (port1, Use Interface IP) and select it in pol-app2.

> **✅ Check:** From the client VM browser: http://&lt;EDGE_PIP&gt;:8080 shows **LZ Demo - App2 on AKS**. Scenario S3 is ready.

## 10.4 App Service with private endpoint and VNet integration

| **Feature** | **Direction** | **What it does** |
|---|---|---|
| Private endpoint | Inbound (users → app) | The web app gets a private IP in snet-pe (10.5.5.x). Public access is switched off. |
| VNet integration + "route all" | Outbound (app → others) | The web app sends all its outbound traffic into snet-appsvc-int, which routes 0.0.0.0/0 to the FortiGate. |

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$appName = "app-lz-demo-$suffix"
az appservice plan create -g $rgApp2 -n asp-lz-demo -l $loc --is-linux --sku B1 --tags $tags -o none
az webapp create -g $rgApp2 -p asp-lz-demo -n $appName --runtime "NODE:22-lts" --tags $tags -o none
az webapp vnet-integration add -g $rgApp2 -n $appName --vnet $app2Vnet --subnet snet-appsvc-int -o none
az webapp config set -g $rgApp2 -n $appName --vnet-route-all-enabled true -o none
$appId = az webapp show -g $rgApp2 -n $appName --query id -o tsv
az network private-endpoint create -g $rgApp2 -n pe-app-lz -l $loc --vnet-name $app2Vnet --subnet snet-pe --private-connection-resource-id $appId --group-id sites --connection-name pec-app-lz -o none
$zoneApp = az network private-dns zone show -g $rgMgmt -n privatelink.azurewebsites.net --query id -o tsv
az network private-endpoint dns-zone-group create -g $rgApp2 --endpoint-name pe-app-lz -n default --private-dns-zone $zoneApp --zone-name sites -o none
az resource update --ids $appId --set properties.publicNetworkAccess=Disabled -o none
"Web app: https://$appName.azurewebsites.net"
```

> [!NOTE]
> If `NODE:22-lts` is rejected, list the available runtimes with `az webapp list-runtimes --os linux -o table` and use any current Node or Python value. If the plan fails because B1 has no capacity (as in the first build), run the az appservice plan create line again with --sku P0V3.

> **✅ Check:** Jump VM → Edge → `https://app-lz-demo-<suffix>.azurewebsites.net` shows the default App Service page.
>
> Client VM → same address → **403 Forbidden** (public access is disabled).

## 10.5 API Management (internal mode)

API Management in **internal** mode has only a private IP. It takes **30–60 minutes** to create, so start it and continue with [chapter 12](12-phase-09-simulated-dc-and-branch.md) while you wait.

> **📍 Where:** Azure Portal › search **API Management services** › **+ Create**

| **Tab** | **Field** | **Value** |
|---|---|---|
| Basics | Subscription / Resource group | Your subscription / **rg-lz-demo-app2** |
|  | Region | **Indonesia Central** |
|  | Resource name | **apim-lz-demo-&lt;suffix&gt;** (must be globally unique) |
|  | Organization name | **LZ Demo** |
|  | Administrator email | Your email address |
|  | Pricing tier | **Developer (no SLA)** |
| Monitor + secure | All options | Leave **unticked** (do not enable Defender for APIs on the shared subscription) |
| Virtual network (on some portal versions: Networking) | Connectivity type | **Virtual network** |
|  | Type | **Internal** |
|  | Virtual network / Subnet | **vnet-lz-app2** / **snet-apim** |
|  | Public IP address | Leave empty if allowed (not required for internal mode). If the portal requires one: **Create new**, Standard SKU, static, with a DNS label. |
| Managed identity / Protocol settings | – | Leave defaults |
| Tags | Name / Value | Project = LZ-Demo, Owner = &lt;alias&gt;, DeleteAfter = 2026-12-31 |
| Review + install | – | Click **Create** |

When the deployment is finished, create DNS records so that the APIM names resolve to its private IP:

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$apimName = "apim-lz-demo-$suffix"
$apimIp = az apim show -g $rgApp2 -n $apimName --query "privateIpAddresses[0]" -o tsv
"APIM_PRIVATE_IP = $apimIp"
foreach ($n in $apimName, "$apimName.portal", "$apimName.developer", "$apimName.management", "$apimName.scm") { az network private-dns record-set a add-record -g $rgMgmt -z azure-api.net -n $n -a $apimIp -o none }
az network private-dns record-set a list -g $rgMgmt -z azure-api.net -o table
```

> **📍 Where:** Jump VM › Windows PowerShell

**▶ Jump VM – Windows PowerShell (replace &lt;suffix&gt;)**

```powershell
Resolve-DnsName apim-lz-demo-<suffix>.azure-api.net
(Invoke-WebRequest -UseBasicParsing https://apim-lz-demo-<suffix>.azure-api.net/status-0123456789abcdef).StatusCode
```

> **✅ Check:** The name resolves to the APIM private IP (10.5.4.x) and the status endpoint returns **200**. From the client VM the name does not resolve or cannot be reached.

> [!NOTE]
> AKS downloads its system images through the active 1-vCPU edge FortiGate, so creating the cluster can take 5–10 minutes longer than usual.

---

<sub>[← 9. Phase 6 – FortiWeb WAF and publishing App1](09-phase-06-fortiweb-waf.md) · [Contents](README.md) · [11. Phase 8 – SIEM with ClickHouse →](11-phase-08-siem-clickhouse.md)</sub>
