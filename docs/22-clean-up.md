<sub>[← 21. Cost control](21-cost-control.md) · [Contents](README.md) · [Appendix A – Variables block →](appendix-a-variables-block.md)</sub>

# 22. Clean-up (delete the demo)

> [!WARNING]
> Deleting a FortiGate VM may permanently use up that FortiCloud account's free copy. If you or the account owner may want to reuse the accounts or the environment, stop (deallocate) the VMs instead of deleting them, and ask the owner before you delete.
>
> This permanently deletes everything in the seven demo resource groups, including all five FortiGates. Export what you want to keep first.

**▶ Azure Cloud Shell (PowerShell)**

```powershell
foreach ($rg in $rgApp2, $rgApp1, $rgSiem, $rgClient, $rgSim, $rgMgmt, $rgHub) { az group delete -n $rg --yes --no-wait }
"Deletion started. It can take 20-40 minutes."
```

After about 40 minutes, finish the clean-up:

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az group list --query "[?starts_with(name,'rg-lz-demo') || starts_with(name,'MC_rg-lz-demo')].name" -o table
az keyvault purge -n "kv-lz-demo-$suffix" -l $loc
az apim deletedservice purge --service-name "apim-lz-demo-$suffix" --location $loc
```

- The first command should return nothing (the AKS node resource group MC\_... is deleted automatically).
- Key Vault and API Management keep deleted instances for a while ("soft delete"); the purge commands remove them completely so the names can be reused.
- Delete the budget: Cost Management › Budgets › **lz-demo-budget** › **Delete**.
- Optional: `az vm image terms cancel --urn $fgtImage` and `az vm image terms cancel --urn $fwbImage`.
- Remove the demo passwords from ENVIRONMENT.txt (or archive the file securely), and ask the FortiCloud account owner to change the account passwords if they haven't done so.
- Do not delete **NetworkWatcherRG** – it is shared by the whole subscription.

**▶ Azure Cloud Shell (PowerShell) – remove the traffic visualizer files and the policy helper files**

```powershell
Remove-Item ~/lz-trafficviz, ~/LZ-TrafficVisualizer.zip, ~/skip-vm-extensions.json, ~/tag-params.json -Recurse -Force -ErrorAction SilentlyContinue
```

> [!NOTE]
> ~/lz-trafficviz contains the file lz-trafficviz-secrets.json (the agent key and a ClickHouse password). Delete it even if you keep the rest of the demo for a while.

---

<sub>[← 21. Cost control](21-cost-control.md) · [Contents](README.md) · [Appendix A – Variables block →](appendix-a-variables-block.md)</sub>
