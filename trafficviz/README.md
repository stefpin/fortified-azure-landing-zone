# Traffic Visualizer

A small web application for the landing zone demo. With one click it starts **ping, TCP and HTTP tests** between the
demo machines (DC server, branch server, App1, App2 on AKS, the SIEM VMs, the jump VM and the client VM). It draws,
**live**, the path each test takes through the FortiGates, FortiWeb and the Azure networks, and shows the
**FortiGate or FortiWeb log line** that allowed or blocked it. The proof comes from the SIEM (ClickHouse).

<p align="center"><img src="../docs/images/fig4-tour.png" alt="Traffic Visualizer" width="100%"></p>

The full guide, with a tour of the screen and one demo scene per scenario, is
[chapter 18 of the runbook](../docs/18-traffic-visualizer.md).

## Files

| File | What it does | Where it runs |
|---|---|---|
| `Install-LZTrafficViz.ps1` | Installer and repair tool. It creates the NSG rules, the read-only SIEM user, the 8 agents and the controller | Azure Cloud Shell (PowerShell) |
| `tvagent.py` | Traffic agent: runs the tests on request (TCP 7799, HMAC-signed requests only) | Every demo machine |
| `tvcontroller.py` | Controller and web server for the page (http://localhost:8090) | The jump VM |
| `ui/index.html` | The web page | The jump VM (served by the controller) |
| `tvagent-aks.yaml` | Kubernetes deployment of the agent in AKS, behind an internal load balancer (10.5.3.251) | AKS |

## Before you install

- The landing zone is built and working up to chapter 15 (run the [validation checklist](../docs/19-validation-checklist.md)).
- All 7 VMs with an agent and the AKS cluster are running.
- You are signed in to Azure Cloud Shell (PowerShell) with the demo subscription selected.

## Install – option A: straight from GitHub (easiest)

In Azure Cloud Shell (PowerShell):

```powershell
git clone https://github.com/stefpin/fortified-azure-landing-zone.git
./fortified-azure-landing-zone/trafficviz/Install-LZTrafficViz.ps1
```

## Install – option B: with a zip file (as described in chapter 18)

On your computer, in Windows PowerShell, inside the downloaded repository folder:

```powershell
Compress-Archive -Path .\trafficviz\* -DestinationPath .\LZ-TrafficVisualizer.zip
```

Then follow [section 18.3](../docs/18-traffic-visualizer.md): upload the zip to Cloud Shell, unpack it and run
`./lz-trafficviz/Install-LZTrafficViz.ps1`.

## After the first run

The installer prints two **secrets** in yellow: the agent key and the password of the ClickHouse user `trafficviz`.
It also saves them in `lz-trafficviz-secrets.json` next to the script, readable only by you.

- Copy both values into your private `ENVIRONMENT.txt`.
- **Never commit `lz-trafficviz-secrets.json`.** The repository's `.gitignore` excludes it, but check `git status`
  before any commit.

Useful runs:

```powershell
./Install-LZTrafficViz.ps1 -Steps check              # status only, changes nothing
./Install-LZTrafficViz.ps1 -Steps linux -Only app1   # repair one part
```

## Safety

- The installer changes only resources in the `rg-lz-demo-*` resource groups.
- The agents accept only requests signed with the shared key. They test only private addresses, the demo's own public
  IPs and a short list of harmless test web sites, and every test stops by itself after at most 15 minutes.
- The web page listens only on the jump VM itself (`localhost`). **Never** open TCP 7799 or 8090 to the internet.
