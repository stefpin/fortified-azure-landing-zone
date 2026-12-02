# Sample applications

| File | What it is | Runbook |
|---|---|---|
| [`app2-aks.yaml`](app2-aks.yaml) | **App2**: two replicas of Microsoft's "AKS hello world" container, behind an Azure **internal** load balancer with the fixed IP 10.5.3.250. FortiWeb publishes it to the internet on port 8080 | [10.2](../docs/10-phase-07-app2-aks-appservice-apim.md#102-deploy-the-app2-sample-application) |

App1 is a plain nginx web server on an Ubuntu VM. Its set-up is in
[chapter 8](../docs/08-phase-05-app1-sql-keyvault.md).

The AKS cluster is private, so you apply the manifest with `az aks command invoke` from Azure Cloud Shell, exactly as
the runbook shows. You don't need `kubectl` on your computer.
