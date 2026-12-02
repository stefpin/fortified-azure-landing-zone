<#
.SYNOPSIS
  Installs (or repairs) the LZ Traffic Visualizer in the Azure Landing Zone demo.

.DESCRIPTION
  Run it in Azure Cloud Shell (PowerShell). It works only inside the rg-lz-demo-* resource groups:
    nsg         NSG rules that let the controller (jump VM 10.6.1.68) reach the agents on TCP 7799
    siem        ClickHouse read-only user "trafficviz" and Vector batch timeout 1 s (firewall evidence)
    linux       traffic agent on vm-lz-dc-srv, vm-lz-br-srv, vm-lz-app1-web, vm-lz-collector, vm-lz-clickhouse
    windows     traffic agent on vm-lz-jump and vm-lz-client (downloads Python 3.13 embeddable, hash checked)
    aks         traffic agent on AKS (deployment tvagent, internal load balancer 10.5.3.251)
    controller  controller + web page on vm-lz-jump (http://localhost:8090) and a desktop shortcut
    check       only shows the status (agents up, firewall evidence)
  The script can be run again at any time; it overwrites the same settings.

.EXAMPLE
  ./Install-LZTrafficViz.ps1                       # install everything
  ./Install-LZTrafficViz.ps1 -Steps check          # status only
  ./Install-LZTrafficViz.ps1 -Steps linux -Only app1
#>
param(
  [string]$AgentKey = "",
  [string]$ClickHousePassword = "",
  [ValidateSet("all", "nsg", "siem", "linux", "windows", "aks", "controller", "check")]
  [string[]]$Steps = @("all"),
  [ValidateSet("dc-srv", "br-srv", "app1", "collector", "clickhouse", "jump", "client", "app2")]
  [string[]]$Only = @()
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$work = Join-Path ([IO.Path]::GetTempPath()) ("lz-tv-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Force $work | Out-Null
$secretFile = Join-Path $here "lz-trafficviz-secrets.json"
$pyVer = "3.13.9"
$pySha = "91D828C2DA3A029B41699E918674A0CB379C02CF20DAB9C501306885F837402A"
$all = $Steps -contains "all"
$checkOnly = ($Steps.Count -eq 1 -and $Steps[0] -eq "check")
function Want([string]$step) { return ($all -or ($Steps -contains $step)) }
function WantAgent([string]$id) { return ((-not $Only) -or ($Only -contains $id)) }

function Say([string]$text, [string]$color = "Cyan") { Write-Host $text -ForegroundColor $color }
function Invoke-Az([string[]]$a, [switch]$Json, [switch]$AllowFail) {
  $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
  try { $raw = & az @a 2>&1 } finally { $ErrorActionPreference = $old }
  $code = $LASTEXITCODE
  $out = (@($raw | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] }) -join "`n").Trim()
  $err = (@($raw | Where-Object { $_ -is [System.Management.Automation.ErrorRecord] } | ForEach-Object { $_.ToString() }) -join "`n").Trim()
  if ($code -ne 0) {
    if ($AllowFail) { return $null }
    throw ("az " + ($a -join " ") + " failed: " + $err)
  }
  if ($Json) { if ($out) { return ($out | ConvertFrom-Json) } else { return $null } }
  return $out
}
function New-Hex([int]$bytes) {
  $b = New-Object byte[] $bytes
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
  return (($b | ForEach-Object { $_.ToString("x2") }) -join "")
}
function New-Password([int]$len) {
  $chars = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789"
  $b = New-Object byte[] $len
  [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($b)
  return (($b | ForEach-Object { $chars[$_ % $chars.Length] }) -join "")
}
function Get-Sha256Hex([string]$text) {
  $h = [Security.Cryptography.SHA256]::Create().ComputeHash([Text.Encoding]::UTF8.GetBytes($text))
  return (($h | ForEach-Object { $_.ToString("x2") }) -join "")
}
function Get-GzB64([string]$path) {
  $bytes = [IO.File]::ReadAllBytes($path)
  $ms = New-Object IO.MemoryStream
  $gz = New-Object IO.Compression.GzipStream($ms, [IO.Compression.CompressionMode]::Compress)
  $gz.Write($bytes, 0, $bytes.Length); $gz.Close()
  return [Convert]::ToBase64String($ms.ToArray())
}
function Write-Utf8([string]$path, [string]$text, [switch]$Lf) {
  if ($Lf) { $text = $text -replace "`r`n", "`n" }
  [IO.File]::WriteAllText($path, $text, (New-Object Text.UTF8Encoding($false)))
}
function Invoke-VmScript([string]$rg, [string]$vm, [string]$file, [string]$kind) {
  $cid = if ($kind -eq "linux") { "RunShellScript" } else { "RunPowerShellScript" }
  $r = Invoke-Az @("vm", "run-command", "invoke", "-g", $rg, "-n", $vm, "--command-id", $cid, "--scripts", "@$file", "-o", "json") -Json
  return (($r.value | ForEach-Object { $_.message }) -join "`n")
}

# ---------------------------------------------------------------------------------------------- 0. checks
Say "LZ Traffic Visualizer installer"
$acct = Invoke-Az @("account", "show", "-o", "json") -Json
Say ("Subscription: " + $acct.name + " (" + $acct.id + ")") "Gray"
foreach ($rg in @("rg-lz-demo-hub", "rg-lz-demo-mgmt", "rg-lz-demo-app1", "rg-lz-demo-app2", "rg-lz-demo-siem",
                  "rg-lz-demo-onprem", "rg-lz-demo-client")) {
  if ((Invoke-Az @("group", "exists", "-n", $rg)) -ne "true") {
    throw "Resource group $rg not found. Select the demo subscription first: az account set --subscription <name or id>"
  }
}
$ip = [ordered]@{}
foreach ($x in @(@("edge", "rg-lz-demo-hub", "pip-lz-hub-edge"), @("vpn", "rg-lz-demo-hub", "pip-lz-hub-vpn"),
                 @("client", "rg-lz-demo-client", "pip-lz-client"), @("dc_isp1", "rg-lz-demo-onprem", "pip-dc-wan"),
                 @("dc_isp2", "rg-lz-demo-onprem", "pip-dc-isp2"), @("branch", "rg-lz-demo-onprem", "pip-br-wan"))) {
  $v = Invoke-Az @("network", "public-ip", "show", "-g", $x[1], "-n", $x[2], "--query", "ipAddress", "-o", "tsv") -AllowFail
  if (-not $v) { throw ("Public IP " + $x[2] + " (" + $x[1] + ") not found or has no address yet.") }
  $ip[$x[0]] = $v
}
Say ("Public IPs: edge " + $ip.edge + ", VPN " + $ip.vpn + ", client " + $ip.client + ", DC " + $ip.dc_isp1 + " / " +
     $ip.dc_isp2 + ", branch " + $ip.branch) "Gray"

$vms = @(
  @{ id = "dc-srv"; rg = "rg-lz-demo-onprem"; vm = "vm-lz-dc-srv"; kind = "linux" },
  @{ id = "br-srv"; rg = "rg-lz-demo-onprem"; vm = "vm-lz-br-srv"; kind = "linux" },
  @{ id = "app1"; rg = "rg-lz-demo-app1"; vm = "vm-lz-app1-web"; kind = "linux" },
  @{ id = "collector"; rg = "rg-lz-demo-siem"; vm = "vm-lz-collector"; kind = "linux" },
  @{ id = "clickhouse"; rg = "rg-lz-demo-siem"; vm = "vm-lz-clickhouse"; kind = "linux" },
  @{ id = "jump"; rg = "rg-lz-demo-mgmt"; vm = "vm-lz-jump"; kind = "windows" },
  @{ id = "client"; rg = "rg-lz-demo-client"; vm = "vm-lz-client"; kind = "windows" }
)
$state = @{}
foreach ($rg in ($vms | ForEach-Object { $_.rg } | Sort-Object -Unique)) {
  foreach ($v in (Invoke-Az @("vm", "list", "-d", "-g", $rg, "-o", "json") -Json)) { $state[$v.name] = $v.powerState }
}
$stopped = @($vms | Where-Object { $state[$_.vm] -ne "VM running" } | ForEach-Object { $_.vm + " (" + $state[$_.vm] + ")" })
$aksState = Invoke-Az @("aks", "show", "-g", "rg-lz-demo-app2", "-n", "aks-lz-demo", "--query", "powerState.code", "-o", "tsv") -AllowFail
if ($aksState -ne "Running") { $stopped += "aks-lz-demo ($aksState)" }
if ($stopped.Count -gt 0) {
  Say ("These are not running: " + ($stopped -join ", ")) "Yellow"
  throw "Start them first (Azure Portal > Virtual machines > select > Start; AKS: Kubernetes services > aks-lz-demo > Start), then run this script again."
}
Say "All 7 VMs and the AKS cluster are running." "Green"

# ---------------------------------------------------------------------------------------------- secrets
$saved = $null
if (Test-Path $secretFile) { $saved = Get-Content $secretFile -Raw | ConvertFrom-Json }
if (-not $AgentKey -and $saved) { $AgentKey = $saved.agent_key }
if (-not $ClickHousePassword -and $saved) { $ClickHousePassword = $saved.clickhouse_password }
if (-not $checkOnly) {
  if ((-not $AgentKey -or -not $ClickHousePassword) -and -not $all) {
    throw ("No saved secrets in $secretFile. Run the script once without -Steps, or pass -AgentKey and " +
           "-ClickHousePassword with the values from your worksheet.")
  }
  if (-not $AgentKey) { $AgentKey = New-Hex 32 }
  if (-not $ClickHousePassword) { $ClickHousePassword = New-Password 20 }
  if ($AgentKey -notmatch "^[0-9a-fA-F]{64}$") { throw "-AgentKey must be 64 hexadecimal characters." }
  if ($ClickHousePassword -notmatch "^[A-Za-z0-9]{12,}$") { throw "-ClickHousePassword: letters and digits only, at least 12." }
  Write-Utf8 $secretFile ((@{ agent_key = $AgentKey; clickhouse_password = $ClickHousePassword } | ConvertTo-Json))
  if ($IsLinux) { chmod 600 $secretFile }
}

function New-AgentConfig([string]$name, [string]$listen, [string]$logFile = "") {
  $c = [ordered]@{
    name = $name; listen = $listen; port = 7799; key = $AgentKey; max_jobs = 8; max_duration = 900; min_interval = 0.2
    allow_cidrs = @("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "1.0.0.1/32") + @($ip.Values | ForEach-Object { "$_/32" })
    allow_hosts = @("www.microsoft.com", "microsoft.com", "learn.microsoft.com", "www.bing.com", "www.facebook.com",
                    "facebook.com", "example.org", "www.example.org", "ifconfig.me")
  }
  if ($logFile) { $c.log_file = $logFile }
  return ($c | ConvertTo-Json -Compress)
}
$agentB64 = Get-GzB64 (Join-Path $here "tvagent.py")

# ---------------------------------------------------------------------------------------------- 1. NSG rules
if (Want "nsg") {
  Say "[1/6] NSG rules (TCP 7799 to the agents)"
  foreach ($r in @(
      @("rg-lz-demo-app1", "nsg-app1-web", "Allow-TrafficViz-Agent", "130", "10.6.1.68/32", "LZ traffic visualizer: controller (jump VM) to agent"),
      @("rg-lz-demo-siem", "nsg-siem", "Allow-TrafficViz-Agent", "140", "10.6.1.68/32", "LZ traffic visualizer: controller (jump VM) to agents"),
      @("rg-lz-demo-client", "nsg-lz-client", "Allow-TrafficViz-From-Edge", "200", ($ip.edge + "/32"),
        "LZ traffic visualizer: controller egress (edge public IP) to the client agent"))) {
    Invoke-Az @("network", "nsg", "rule", "create", "-g", $r[0], "--nsg-name", $r[1], "-n", $r[2], "--priority", $r[3],
                "--direction", "Inbound", "--access", "Allow", "--protocol", "Tcp", "--source-address-prefixes", $r[4],
                "--source-port-ranges", "*", "--destination-address-prefixes", "*", "--destination-port-ranges", "7799",
                "--description", $r[5], "-o", "none") | Out-Null
    Say ("  " + $r[1] + " / " + $r[2] + " (priority " + $r[3] + ", from " + $r[4] + ")") "Gray"
  }
}

# ---------------------------------------------------------------------------------------------- 2. SIEM
if (Want "siem") {
  Say "[2/6] SIEM: ClickHouse user trafficviz (read-only) and Vector batch timeout 1 s"
  $hash = Get-Sha256Hex $ClickHousePassword
  $chScript = @"
set -e
cat > /etc/clickhouse-server/users.d/trafficviz.xml <<'EOF'
<clickhouse>
  <profiles><tv_readonly><readonly>2</readonly><max_execution_time>15</max_execution_time></tv_readonly></profiles>
  <users>
    <trafficviz>
      <password_sha256_hex>$hash</password_sha256_hex>
      <networks><ip>10.6.1.64/27</ip><ip>127.0.0.1</ip></networks>
      <profile>tv_readonly</profile>
      <quota>default</quota>
      <allow_databases><database>siem</database></allow_databases>
    </trafficviz>
  </users>
</clickhouse>
EOF
chown clickhouse:clickhouse /etc/clickhouse-server/users.d/trafficviz.xml
chmod 640 /etc/clickhouse-server/users.d/trafficviz.xml
sleep 8
q() { curl -s -u 'trafficviz:$ClickHousePassword' 'http://127.0.0.1:8123/' --data-binary "`$1"; }
echo "login test: `$(q 'SELECT 1')"
echo "columns ts+fields (2 = SIEM of runbook v0.6 chapter 11): `$(q "SELECT count() FROM system.columns WHERE database='siem' AND table='fortinet_logs' AND name IN ('ts','fields')")"
"@
  $f = Join-Path $work "siem-ch.sh"; Write-Utf8 $f $chScript -Lf
  Say (Invoke-VmScript "rg-lz-demo-siem" "vm-lz-clickhouse" $f "linux") "Gray"
  $vecScript = @'
set -e
f=/etc/vector/vector.yaml
if grep -Eq '^\s*timeout_secs:\s*1\s*$' $f; then echo "vector: batch timeout already 1 s"
elif grep -Eq '^\s*timeout_secs:' $f; then cp $f $f.bak-$(date +%Y%m%d%H%M); sed -i -E 's/^(\s*timeout_secs:\s*)[0-9.]+\s*$/\11/' $f; vector validate --no-environment $f >/dev/null && systemctl restart vector && echo "vector: batch timeout set to 1 s"
else echo "WARNING: no batch timeout_secs in $f - add it as in runbook section 11.5"; fi
echo "vector service: $(systemctl is-active vector)"
'@
  $f = Join-Path $work "siem-vec.sh"; Write-Utf8 $f $vecScript -Lf
  Say (Invoke-VmScript "rg-lz-demo-siem" "vm-lz-collector" $f "linux") "Gray"
}

# ---------------------------------------------------------------------------------------------- 3-5. agents
$jobBlock = {
  param($rg, $vm, $file, $kind)
  $cid = if ($kind -eq "linux") { "RunShellScript" } else { "RunPowerShellScript" }
  $ErrorActionPreference = "Continue"
  $raw = & az vm run-command invoke -g $rg -n $vm --command-id $cid --scripts "@$file" -o json 2>&1
  $txt = (@($raw | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] }) -join "`n")
  if ($LASTEXITCODE -ne 0 -or -not $txt) { return ("FAILED: " + (($raw | ForEach-Object { $_.ToString() }) -join "`n")) }
  (($txt | ConvertFrom-Json).value | ForEach-Object { $_.message }) -join "`n"
}
$jobs = @()

if (Want "linux") {
  Say "[3/6] Linux agents (systemd service tvagent)"
  foreach ($v in ($vms | Where-Object { $_.kind -eq "linux" -and (WantAgent $_.id) })) {
    $conf = New-AgentConfig $v.id "0.0.0.0"
    $s = @"
set -e
mkdir -p /opt/trafficviz /etc/trafficviz
echo '$agentB64' | base64 -d | gunzip > /opt/trafficviz/tvagent.py
umask 077
cat > /etc/trafficviz/agent.json <<'EOF'
$conf
EOF
chmod 600 /etc/trafficviz/agent.json
cat > /etc/systemd/system/tvagent.service <<'EOF'
[Unit]
Description=LZ traffic agent (traffic visualizer)
After=network-online.target
Wants=network-online.target
[Service]
ExecStart=/usr/bin/python3 /opt/trafficviz/tvagent.py --config /etc/trafficviz/agent.json
Restart=always
RestartSec=3
[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable tvagent >/dev/null 2>&1
systemctl restart tvagent
sleep 2
echo "service: `$(systemctl is-active tvagent)  python: `$(python3 --version)"
ss -ltn 'sport = :7799' | tail -n +2
"@
    $f = Join-Path $work ("agent-" + $v.id + ".sh"); Write-Utf8 $f $s -Lf
    $jobs += Start-Job -Name $v.id -ScriptBlock $jobBlock -ArgumentList $v.rg, $v.vm, $f, "linux"
  }
}

if (Want "windows") {
  Say "[4/6] Windows agents (scheduled task 'LZ Traffic Agent', embedded Python $pyVer)"
  foreach ($v in ($vms | Where-Object { $_.kind -eq "windows" -and (WantAgent $_.id) })) {
    if ($v.id -eq "jump") { $listen = "127.0.0.1"; $fwRemote = ""; $icmp = $true }
    else { $listen = "0.0.0.0"; $fwRemote = $ip.edge; $icmp = $false }
    $conf = New-AgentConfig $v.id $listen "C:\ProgramData\TrafficViz\agent.log"
    $fw = ""
    if ($fwRemote) {
      $fw = "Get-NetFirewallRule -DisplayName 'LZ traffic agent TCP 7799' -ErrorAction SilentlyContinue | Remove-NetFirewallRule`n" +
            "New-NetFirewallRule -DisplayName 'LZ traffic agent TCP 7799' -Direction Inbound -Protocol TCP -LocalPort 7799 -RemoteAddress $fwRemote -Action Allow -Profile Any | Out-Null"
    }
    if ($icmp) {
      $fw += "`nGet-NetFirewallRule -DisplayName 'LZ ICMPv4 echo from private networks' -ErrorAction SilentlyContinue | Remove-NetFirewallRule`n" +
             "New-NetFirewallRule -DisplayName 'LZ ICMPv4 echo from private networks' -Direction Inbound -Protocol ICMPv4 -IcmpType 8 -RemoteAddress 10.0.0.0/8,172.16.0.0/12 -Action Allow -Profile Any | Out-Null"
    }
    $s = @"
`$ErrorActionPreference = 'Stop'
`$dir = 'C:\ProgramData\TrafficViz'; `$py = Join-Path `$dir 'python'
New-Item -ItemType Directory -Force `$dir | Out-Null
function Expand-GzB64(`$b64, `$out) {
  `$in = New-Object IO.MemoryStream(,[Convert]::FromBase64String(`$b64))
  `$gz = New-Object IO.Compression.GzipStream(`$in, [IO.Compression.CompressionMode]::Decompress)
  `$fs = [IO.File]::Create(`$out); `$gz.CopyTo(`$fs); `$fs.Close(); `$gz.Close()
}
if (-not (Test-Path "`$py\python.exe")) {
  [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
  `$ProgressPreference = 'SilentlyContinue'
  `$zip = Join-Path `$dir 'python-embed.zip'
  Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/$pyVer/python-$pyVer-embed-amd64.zip' -OutFile `$zip
  `$h = (Get-FileHash `$zip -Algorithm SHA256).Hash
  if (`$h -ne '$pySha') { Remove-Item `$zip; throw "python zip hash mismatch: `$h" }
  Expand-Archive `$zip -DestinationPath `$py -Force
  Remove-Item `$zip
}
Expand-GzB64 '$agentB64' "`$dir\tvagent.py"
Set-Content "`$dir\agent.json" '$conf' -Encoding ASCII
icacls "`$dir\agent.json" /inheritance:r /grant:r "SYSTEM:F" "Administrators:F" | Out-Null
`$task = 'LZ Traffic Agent'
`$arg = '"{0}\tvagent.py" --config "{0}\agent.json"' -f `$dir
`$action = New-ScheduledTaskAction -Execute "`$py\pythonw.exe" -Argument `$arg -WorkingDirectory `$dir
`$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -MultipleInstances IgnoreNew
`$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName `$task -Action `$action -Trigger (New-ScheduledTaskTrigger -AtStartup) -Settings `$settings -Principal `$principal -Force | Out-Null
Stop-ScheduledTask `$task -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { `$_.CommandLine -like '*tvagent.py*' } | ForEach-Object { Stop-Process -Id `$_.ProcessId -Force }
Start-ScheduledTask `$task
$fw
Start-Sleep -Seconds 4
"task: " + (Get-ScheduledTask `$task).State + "  python: " + (& "`$py\python.exe" --version)
Get-NetTCPConnection -LocalPort 7799 -State Listen -ErrorAction SilentlyContinue | ForEach-Object { "listening " + `$_.LocalAddress + ":" + `$_.LocalPort }
"@
    $f = Join-Path $work ("agent-" + $v.id + ".ps1"); Write-Utf8 $f $s
    $jobs += Start-Job -Name $v.id -ScriptBlock $jobBlock -ArgumentList $v.rg, $v.vm, $f, "windows"
  }
}

if ((Want "aks") -and (WantAgent "app2")) {
  Say "[5/6] AKS agent (deployment tvagent, internal load balancer 10.5.3.251)"
  $d = Join-Path $work "aks"; New-Item -ItemType Directory -Force $d | Out-Null
  Copy-Item (Join-Path $here "tvagent.py") (Join-Path $d "tvagent.py")
  Copy-Item (Join-Path $here "tvagent-aks.yaml") (Join-Path $d "tvagent-aks.yaml")
  Write-Utf8 (Join-Path $d "agent.json") (New-AgentConfig "app2" "0.0.0.0")
  $cmd = "kubectl create configmap tvagent-code --from-file=tvagent.py --dry-run=client -o yaml | kubectl apply -f - && " +
         "kubectl create secret generic tvagent-config --from-file=agent.json --dry-run=client -o yaml | kubectl apply -f - && " +
         "kubectl apply -f tvagent-aks.yaml && kubectl rollout restart deploy/tvagent && " +
         "kubectl rollout status deploy/tvagent --timeout=180s && kubectl get pods -l app=tvagent -o wide && kubectl get svc tvagent"
  $jobs += Start-Job -Name "app2" -ArgumentList $d, $cmd -ScriptBlock {
    param($d, $cmd)
    Set-Location $d
    $ErrorActionPreference = "Continue"
    $raw = & az aks command invoke -g rg-lz-demo-app2 -n aks-lz-demo --command $cmd --file tvagent.py --file agent.json --file tvagent-aks.yaml -o json 2>&1
    $txt = (@($raw | Where-Object { $_ -isnot [System.Management.Automation.ErrorRecord] }) -join "`n")
    if ($LASTEXITCODE -ne 0 -or -not $txt) { return ("FAILED: " + (($raw | ForEach-Object { $_.ToString() }) -join "`n")) }
    $j = $txt | ConvertFrom-Json
    "exit code " + $j.exitCode + "`n" + $j.logs
  }
}

if ($jobs.Count -gt 0) {
  Say ("  waiting for " + $jobs.Count + " installations to finish (2-6 minutes) ...") "Gray"
  foreach ($j in $jobs) {
    $out = Receive-Job $j -Wait -ErrorAction Continue
    $txt = ($out | Out-String).Trim()
    $ok = $txt -and ($txt -notmatch "FAILED|\[stderr\]\s*\S|error:|Exception")
    Say ("  ---- " + $j.Name + $(if ($ok) { "  OK" } else { "  CHECK THE MESSAGES BELOW" })) $(if ($ok) { "Green" } else { "Yellow" })
    Write-Host (($txt -split "`n" | ForEach-Object { "     " + $_ }) -join "`n")
  }
  $jobs | Remove-Job -Force
}

# ---------------------------------------------------------------------------------------------- 6. controller / check
if ((Want "controller") -or (Want "check")) {
  $statusOnly = -not (Want "controller")
  if ($statusOnly) { Say "Status check (controller on vm-lz-jump)" } else { Say "[6/6] Controller and web page on vm-lz-jump" }
  $deploy = ""
  if (-not $statusOnly) {
    $conf = [ordered]@{
      listen = "127.0.0.1"; port = 8090; key = $AgentKey; log_file = "C:\ProgramData\TrafficViz\controller.log"
      default_duration = 300; max_flows = 16; public_ips = $ip
      clickhouse = [ordered]@{ url = "http://10.6.8.5:8123"; user = "trafficviz"; password = $ClickHousePassword; database = "siem" }
    } | ConvertTo-Json -Compress
    $ctlB64 = Get-GzB64 (Join-Path $here "tvcontroller.py")
    $uiB64 = Get-GzB64 (Join-Path (Join-Path $here "ui") "index.html")
    $deploy = @"
if (-not (Test-Path "`$py\python.exe")) { throw 'Python is not installed on the jump VM yet - run the script with -Steps windows first' }
New-Item -ItemType Directory -Force "`$cd\ui" | Out-Null
function Expand-GzB64(`$b64, `$out) {
  `$in = New-Object IO.MemoryStream(,[Convert]::FromBase64String(`$b64))
  `$gz = New-Object IO.Compression.GzipStream(`$in, [IO.Compression.CompressionMode]::Decompress)
  `$fs = [IO.File]::Create(`$out); `$gz.CopyTo(`$fs); `$fs.Close(); `$gz.Close()
}
Expand-GzB64 '$ctlB64' "`$cd\tvcontroller.py"
Expand-GzB64 '$uiB64' "`$cd\ui\index.html"
Set-Content "`$cd\controller.json" '$conf' -Encoding ASCII
icacls "`$cd\controller.json" /inheritance:r /grant:r "SYSTEM:F" "Administrators:F" | Out-Null
`$task = 'LZ Traffic Visualizer'
`$arg = '"{0}\tvcontroller.py" --config "{0}\controller.json"' -f `$cd
`$action = New-ScheduledTaskAction -Execute "`$py\pythonw.exe" -Argument `$arg -WorkingDirectory `$cd
`$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) -StartWhenAvailable -MultipleInstances IgnoreNew
`$principal = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest
Register-ScheduledTask -TaskName `$task -Action `$action -Trigger (New-ScheduledTaskTrigger -AtStartup) -Settings `$settings -Principal `$principal -Force | Out-Null
Stop-ScheduledTask `$task -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process -Filter "Name='pythonw.exe'" | Where-Object { `$_.CommandLine -like '*tvcontroller.py*' } | ForEach-Object { Stop-Process -Id `$_.ProcessId -Force }
Start-ScheduledTask `$task
Set-Content 'C:\Users\Public\Desktop\LZ Traffic Visualizer.url' "[InternetShortcut]`r`nURL=http://localhost:8090/" -Encoding ASCII
"desktop shortcut: C:\Users\Public\Desktop\LZ Traffic Visualizer.url"
"@
  }
  $s = @"
`$ErrorActionPreference = 'Stop'
`$dir = 'C:\ProgramData\TrafficViz'; `$py = Join-Path `$dir 'python'; `$cd = Join-Path `$dir 'controller'
$deploy
`$h = `$null
for (`$i = 0; `$i -lt 12; `$i++) {
  Start-Sleep -Seconds 5
  try { `$h = Invoke-RestMethod -UseBasicParsing http://127.0.0.1:8090/api/health -TimeoutSec 5 } catch { continue }
  `$up = @(`$h.agents.PSObject.Properties | Where-Object { `$_.Value -eq `$true }).Count
  `$total = @(`$h.agents.PSObject.Properties).Count
  if (`$up -eq `$total -and `$h.globals.evidence -ne 'off') { break }
}
if (-not `$h) { "controller: NOT RESPONDING on http://127.0.0.1:8090 (scheduled task: " + (Get-ScheduledTask 'LZ Traffic Visualizer' -ErrorAction SilentlyContinue).State + ")"; exit }
"controller: version " + `$h.version + ", task " + (Get-ScheduledTask 'LZ Traffic Visualizer').State
"agents up: " + `$up + " of " + `$total
foreach (`$p in `$h.agents.PSObject.Properties) { "  " + `$p.Name.PadRight(11) + `$(if (`$p.Value) { 'up' } else { 'DOWN' }) }
"firewall evidence: " + `$h.globals.evidence
"@
  $f = Join-Path $work "controller.ps1"; Write-Utf8 $f $s
  $res = Invoke-VmScript "rg-lz-demo-mgmt" "vm-lz-jump" $f "windows"
  $good = ($res -match "agents up: (\d+) of \1") -and ($res -match "firewall evidence: ok")
  Say $res $(if ($good) { "Green" } else { "Yellow" })
}

Remove-Item $work -Recurse -Force -ErrorAction SilentlyContinue
if (-not $checkOnly) {
  Say ""
  Say "Secrets (copy them into your worksheet / ENVIRONMENT.txt; also saved in $secretFile):" "Yellow"
  Say ("  Traffic agent HMAC key        : " + $AgentKey) "Yellow"
  Say ("  ClickHouse trafficviz password: " + $ClickHousePassword) "Yellow"
}
Say "Done. Open the visualizer on the jump VM: desktop icon 'LZ Traffic Visualizer' (http://localhost:8090)." "Green"
