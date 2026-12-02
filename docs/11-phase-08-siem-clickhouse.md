<sub>[← 10. Phase 7 – App2: AKS, App Service and API Management](10-phase-07-app2-aks-appservice-apim.md) · [Contents](README.md) · [12. Phase 9 – Simulated on-premises data centre and branch →](12-phase-09-simulated-dc-and-branch.md)</sub>

# 11. Phase 8 – SIEM with ClickHouse

Contoso chose **ClickHouse** as the SIEM database. In the demo, logs arrive in two ways:

- **Fortinet logs** (edge FortiGate pair, VPN FortiGate, FortiWeb, DC and branch FortiGates) are sent as syslog (UDP port 5514) to the collector VM. **Vector** (an open-source log shipper) splits each message into fields and writes it into the ClickHouse table siem.fortinet_logs.
- **Azure platform logs** (Key Vault, App Service, API Management) are sent by Azure diagnostic settings to **Event Hubs**. A small service on the ClickHouse VM (**ehconsumer**) reads them with the VM's **managed identity** and stores them in siem.azure_logs.
- **Grafana** (open-source dashboards) on the collector VM shows the data. The LZ Traffic Visualizer ([chapter 18](18-traffic-visualizer.md)) reads the same tables.

| Component | Where | Port |
|---|---|---|
| Vector (syslog receiver) | vm-lz-collector 10.6.8.4 | UDP 5514 |
| Grafana | vm-lz-collector 10.6.8.4 | TCP 3000 |
| ClickHouse HTTP / native | vm-lz-clickhouse 10.6.8.5 | TCP 8123 / 9000 |
| ehconsumer → Event Hubs | vm-lz-clickhouse → evhns-lz-demo-&lt;suffix&gt; through the private endpoint 10.6.9.x | TCP 5671 (AMQP) |

> **💡 Why:** Version 0.1 let ClickHouse read Event Hubs directly (Kafka protocol) with a connection string – a key. The test subscription forced **local (key) authentication off** on every Event Hubs namespace (a management-group policy), so connection strings are refused. A managed identity is also the better practice: there is no key to store or leak.

## 11.1 Create the collector and ClickHouse VMs

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$siemSubnetId = az network vnet subnet show -g $rgSiem --vnet-name $siemVnet -n snet-siem --query id -o tsv
az vm create -g $rgSiem -n vm-lz-collector -l $loc --image Canonical:ubuntu-24_04-lts:server:latest --size Standard_D2s_v5 --zone 1 --subnet $siemSubnetId --private-ip-address 10.6.8.4 --public-ip-address "" --nsg "" --admin-username $vmUser --admin-password $vmPass --authentication-type password --tags $tags -o table
az vm create -g $rgSiem -n vm-lz-clickhouse -l $loc --image Canonical:ubuntu-24_04-lts:server:latest --size Standard_D4s_v5 --zone 1 --subnet $siemSubnetId --private-ip-address 10.6.8.5 --os-disk-size-gb 128 --public-ip-address "" --nsg "" --admin-username $vmUser --admin-password $vmPass --authentication-type password --tags $tags -o table
```

> [!NOTE]
> The ClickHouse VM gets its managed identity in [section 11.4](#114-install-and-configure-clickhouse), step D.

## 11.2 Event Hubs namespace with a private endpoint

> **📍 Where:** Azure Cloud Shell (PowerShell) – variables block loaded

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$ehNs = "evhns-lz-demo-$suffix"
az eventhubs namespace create -g $rgSiem -n $ehNs -l $loc --sku Standard --capacity 1 --tags $tags -o none
az eventhubs eventhub create -g $rgSiem --namespace-name $ehNs -n azure-logs --partition-count 2 -o none
az eventhubs eventhub consumer-group create -g $rgSiem --namespace-name $ehNs --eventhub-name azure-logs -n clickhouse -o none
$ehId = az eventhubs namespace show -g $rgSiem -n $ehNs --query id -o tsv
az network private-endpoint create -g $rgSiem -n pe-evh-lz -l $loc --vnet-name $siemVnet --subnet snet-pe --private-connection-resource-id $ehId --group-id namespace --connection-name pec-evh-lz -o none
$zoneEh = az network private-dns zone show -g $rgMgmt -n privatelink.servicebus.windows.net --query id -o tsv
az network private-endpoint dns-zone-group create -g $rgSiem --endpoint-name pe-evh-lz -n default --private-dns-zone $zoneEh --zone-name servicebus -o none
az eventhubs namespace network-rule-set update -g $rgSiem --namespace-name $ehNs --default-action Deny --enable-trusted-service-access true --public-network-access Enabled -o none
az eventhubs namespace show -g $rgSiem -n $ehNs --query "{name:name, localAuthDisabled:disableLocalAuth}" -o table
"EVENTHUB_NAMESPACE = $ehNs"
```

> **✅ Check:** The table shows the namespace with **localAuthDisabled True** (set by the subscription's policy – that is expected). Write &lt;EVENTHUB_NAMESPACE&gt; (for example evhns-lz-demo-lz01) into ENVIRONMENT.txt.

> **💡 Why:** "Default action Deny" blocks the internet. "Trusted service access" still lets **Azure Monitor** deliver diagnostic logs. ClickHouse connects through the private endpoint.

> [!NOTE]
> The consumer group **clickhouse** is the reading position of the ClickHouse VM. Other readers (for example a future production SIEM) get their own consumer group and don't disturb it.

## 11.3 Send Azure platform logs to Event Hubs

> **📍 Where:** Azure Cloud Shell (PowerShell)

**▶ Azure Cloud Shell (PowerShell)**

```powershell
$ehNs = "evhns-lz-demo-$suffix"
$ehRuleId = az eventhubs namespace authorization-rule show -g $rgSiem --namespace-name $ehNs -n RootManageSharedAccessKey --query id -o tsv
$kvId   = az keyvault show -n "kv-lz-demo-$suffix" --query id -o tsv
$appId  = az webapp show -g $rgApp2 -n "app-lz-demo-$suffix" --query id -o tsv
$apimId = az apim show -g $rgApp2 -n "apim-lz-demo-$suffix" --query id -o tsv
az monitor diagnostic-settings create -n to-siem --resource $kvId --event-hub azure-logs --event-hub-rule $ehRuleId --logs '[{"categoryGroup":"allLogs","enabled":true}]' -o none
az monitor diagnostic-settings create -n to-siem --resource $appId --event-hub azure-logs --event-hub-rule $ehRuleId --logs '[{"category":"AppServiceHTTPLogs","enabled":true}]' -o none
az monitor diagnostic-settings create -n to-siem --resource $apimId --event-hub azure-logs --event-hub-rule $ehRuleId --logs '[{"category":"GatewayLogs","enabled":true}]' -o none
az monitor diagnostic-settings list --resource $kvId -o table
```

> **✅ Check:** Key Vault lists two diagnostic settings: to-law ([section 8.3](08-phase-05-app1-sql-keyvault.md#83-key-vault-with-a-private-endpoint)) and to-siem. App Service and API Management have to-siem.

> **💡 Why:** A diagnostic setting still names an authorization rule, but Azure Monitor delivers the logs as a trusted Microsoft service. That works although local authentication is off – tested in the first build.

## 11.4 Install and configure ClickHouse

> **📍 Where:** Linux shell (Bastion SSH) on **vm-lz-clickhouse**: Azure Portal › Virtual machines › vm-lz-clickhouse › **Connect** › **Connect via Bastion** › Authentication Type **VM Password**, Username **azureuser**, your password › **Connect**

### Step A – Install ClickHouse

**▶ Linux shell – vm-lz-clickhouse**

```bash
sudo apt-get update
sudo apt-get install -y apt-transport-https ca-certificates curl gnupg
curl -fsSL 'https://packages.clickhouse.com/rpm/lts/repodata/repomd.xml.key' | sudo gpg --dearmor -o /usr/share/keyrings/clickhouse-keyring.gpg
ARCH=$(dpkg --print-architecture)
echo "deb [signed-by=/usr/share/keyrings/clickhouse-keyring.gpg arch=$ARCH] https://packages.clickhouse.com/deb stable main" | sudo tee /etc/apt/sources.list.d/clickhouse.list
sudo apt-get update
sudo apt-get install -y clickhouse-server clickhouse-client
```

> [!NOTE]
> During the installation you are asked **"Enter password for the default user:"**. Type &lt;CH_DEFAULT_PASSWORD&gt; (letters and digits only) and press Enter. Nothing is shown while you type – that is normal.

### Step B – Listen on the network and allow user management

ClickHouse first listens only on its own computer. This step opens it to the network (the network security group still decides who may connect) and lets the default user create other users with SQL commands.

**▶ Linux shell – vm-lz-clickhouse**

```bash
sudo tee /etc/clickhouse-server/config.d/listen.xml > /dev/null <<'EOF'
<clickhouse><listen_host>0.0.0.0</listen_host></clickhouse>
EOF
sudo tee /etc/clickhouse-server/users.d/default-access.xml > /dev/null <<'EOF'
<clickhouse><users><default><access_management>1</access_management><named_collection_control>1</named_collection_control></default></users></clickhouse>
EOF
sudo systemctl enable clickhouse-server
sudo systemctl restart clickhouse-server
sleep 5
sudo systemctl status clickhouse-server --no-pager | head -5
```

> **✅ Check:** The status shows **active (running)**.

### Step C – Create the SIEM tables and the users

This creates the database **siem** with the tables fortinet_logs and azure_logs, an inbox that splits Azure messages into single events, and three users with only the rights they need. Before pasting, replace in Notepad: REPLACE_WITH_VECTOR_PASSWORD, REPLACE_WITH_GRAFANA_PASSWORD, REPLACE_WITH_EHCONSUMER_PASSWORD (your &lt;CH_VECTOR_PASSWORD&gt;, &lt;CH_GRAFANA_PASSWORD&gt; and &lt;CH_EHCONSUMER_PASSWORD&gt; – letters and digits only) and REPLACE_WITH_DEFAULT_PASSWORD (the password of step A).

**▶ Linux shell – vm-lz-clickhouse**

```bash
cat > ~/siem.sql <<'EOF'
CREATE DATABASE IF NOT EXISTS siem;

CREATE TABLE IF NOT EXISTS siem.fortinet_logs
(
    ts        DateTime64(3) DEFAULT now64(3),
    host      String,
    devname   LowCardinality(String),
    logtype   LowCardinality(String),
    subtype   LowCardinality(String),
    level     LowCardinality(String),
    action    LowCardinality(String),
    srcip     String,
    dstip     String,
    dstport   UInt32 DEFAULT 0,
    policyid  UInt32 DEFAULT 0,
    service   String,
    msg       String,
    attack    String,
    fields    Map(String, String),
    raw       String
)
ENGINE = MergeTree
PARTITION BY toDate(ts)
ORDER BY (devname, ts)
TTL toDateTime(ts) + INTERVAL 30 DAY;

CREATE TABLE IF NOT EXISTS siem.azure_logs
(
    ts             DateTime64(3),
    resource_id    String,
    category       LowCardinality(String),
    operation_name String,
    result         String,
    caller_ip      String,
    identity       String,
    raw            String
)
ENGINE = MergeTree
PARTITION BY toDate(ts)
ORDER BY (category, ts)
TTL toDateTime(ts) + INTERVAL 30 DAY;

CREATE TABLE IF NOT EXISTS siem.azure_logs_inbox (message String) ENGINE = Null;

CREATE MATERIALIZED VIEW IF NOT EXISTS siem.azure_logs_inbox_mv TO siem.azure_logs AS
SELECT
    parseDateTime64BestEffortOrZero(JSONExtractString(r, 'time'), 3) AS ts,
    lower(JSONExtractString(r, 'resourceId'))  AS resource_id,
    JSONExtractString(r, 'category')           AS category,
    JSONExtractString(r, 'operationName')      AS operation_name,
    JSONExtractString(r, 'resultType')         AS result,
    JSONExtractString(r, 'callerIpAddress')    AS caller_ip,
    JSONExtractRaw(r, 'identity')              AS identity,
    r AS raw
FROM siem.azure_logs_inbox
ARRAY JOIN JSONExtractArrayRaw(message, 'records') AS r;

CREATE USER IF NOT EXISTS vector IDENTIFIED WITH sha256_password BY 'REPLACE_WITH_VECTOR_PASSWORD' HOST IP '10.6.8.0/24', IP '127.0.0.1';
CREATE USER IF NOT EXISTS grafana IDENTIFIED WITH sha256_password BY 'REPLACE_WITH_GRAFANA_PASSWORD' HOST IP '10.6.8.0/24', IP '10.6.1.64/27', IP '127.0.0.1';
CREATE USER IF NOT EXISTS ehconsumer IDENTIFIED WITH sha256_password BY 'REPLACE_WITH_EHCONSUMER_PASSWORD' HOST IP '127.0.0.1';
GRANT SELECT, INSERT ON siem.fortinet_logs TO vector;
GRANT SELECT ON siem.* TO grafana;
GRANT SELECT, INSERT ON siem.azure_logs_inbox TO ehconsumer;
GRANT INSERT ON siem.azure_logs TO ehconsumer;
EOF
clickhouse-client --password 'REPLACE_WITH_DEFAULT_PASSWORD' --multiquery < ~/siem.sql
clickhouse-client --password 'REPLACE_WITH_DEFAULT_PASSWORD' --query "SHOW TABLES FROM siem"
rm ~/siem.sql
```

> **✅ Check:** The last command lists **azure_logs, azure_logs_inbox, azure_logs_inbox_mv, fortinet_logs**.

> **💡 Why:** Azure sends messages that look like {"records":[ {...}, {...} ]}. ehconsumer writes each message into azure_logs_inbox, a table that keeps nothing (engine Null). The materialized view azure_logs_inbox_mv splits the records array and stores every Azure event as one row in azure_logs.
>
> fortinet_logs keeps the most used fields as columns and **all** fields of the original message in the map **fields** (for example fields['srcintf'] or fields['http_url']). The traffic visualizer needs both.
>
> **vector** may only write Fortinet logs, **grafana** may only read, and **ehconsumer** may only write Azure logs (the materialized view needs SELECT on the inbox and INSERT on azure_logs). HOST limits where each user may log in from: the collector subnet, the jump subnet (ClickHouse play page) or the ClickHouse VM itself.
>
> Both tables delete rows older than 30 days (TTL), so the disk can't fill up.

### Step D – Read Azure logs from Event Hubs with the VM's managed identity

First give the ClickHouse VM an identity in Microsoft Entra ID and allow it to read the event hub:

> **📍 Where:** Azure Cloud Shell (PowerShell)

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az vm identity assign -g $rgSiem -n vm-lz-clickhouse -o none
$chPrincipal = az vm show -g $rgSiem -n vm-lz-clickhouse --query identity.principalId -o tsv
$ehId = az eventhubs namespace show -g $rgSiem -n "evhns-lz-demo-$suffix" --query id -o tsv
az role assignment create --assignee-object-id $chPrincipal --assignee-principal-type ServicePrincipal --role "Azure Event Hubs Data Receiver" --scope $ehId -o none
az role assignment list --scope $ehId --query "[].{role:roleDefinitionName, type:principalType}" -o table
```

> **✅ Check:** The list shows **Azure Event Hubs Data Receiver** for a **ServicePrincipal**.

Then install the small reader service. Replace in Notepad first: REPLACE_WITH_EVENTHUB_NAMESPACE (your &lt;EVENTHUB_NAMESPACE&gt;, for example evhns-lz-demo-lz01 – keep .servicebus.windows.net after it) and REPLACE_WITH_EHCONSUMER_PASSWORD.

> **📍 Where:** Linux shell (Bastion SSH) on vm-lz-clickhouse

**▶ Linux shell – vm-lz-clickhouse**

```bash
sudo apt-get install -y python3-venv
sudo useradd --system --no-create-home --shell /usr/sbin/nologin ehconsumer
sudo mkdir -p /opt/ehconsumer /etc/ehconsumer /var/lib/ehconsumer
sudo python3 -m venv /opt/ehconsumer/venv
sudo /opt/ehconsumer/venv/bin/pip install --quiet azure-eventhub==5.15.1 azure-identity==1.27.0
printf '%s' 'REPLACE_WITH_EHCONSUMER_PASSWORD' | sudo tee /etc/ehconsumer/ch_password > /dev/null
sudo chown -R ehconsumer:ehconsumer /etc/ehconsumer /var/lib/ehconsumer
sudo chmod 700 /etc/ehconsumer
sudo chmod 600 /etc/ehconsumer/ch_password
sudo tee /opt/ehconsumer/ehconsumer.py > /dev/null <<'EOF'
#!/opt/ehconsumer/venv/bin/python
"""Event Hubs (azure-logs) -> ClickHouse siem.azure_logs_inbox, signed in with the VM's managed identity.

Replaces the ClickHouse Kafka engine of runbook section 11: a governance policy of the test subscription
keeps local (SAS) authentication disabled on every Event Hubs namespace.
Positions (last sequence number per partition) are kept in /var/lib/ehconsumer/positions.json.
"""
import base64
import json
import logging
import os
import threading
import time
import urllib.parse
import urllib.request

from azure.eventhub import EventHubConsumerClient
from azure.identity import ManagedIdentityCredential

NAMESPACE = "REPLACE_WITH_EVENTHUB_NAMESPACE.servicebus.windows.net"
HUB = "azure-logs"
GROUP = "clickhouse"
STATE = "/var/lib/ehconsumer/positions.json"
CH_URL = "http://127.0.0.1:8123/?query=" + urllib.parse.quote("INSERT INTO siem.azure_logs_inbox FORMAT JSONAsString")
CH_AUTH = "Basic " + base64.b64encode(
    ("ehconsumer:" + open("/etc/ehconsumer/ch_password").read().strip()).encode()).decode()

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("azure").setLevel(logging.WARNING)
log = logging.getLogger("ehconsumer")
lock = threading.Lock()
try:
    with open(STATE) as f:
        positions = json.load(f)
except (OSError, ValueError):
    positions = {}

def save_positions():
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(positions, f)
    os.replace(tmp, STATE)

def insert(bodies):
    req = urllib.request.Request(CH_URL, data="\n".join(bodies).encode(), method="POST")
    req.add_header("Authorization", CH_AUTH)
    urllib.request.urlopen(req, timeout=30).read()

def on_batch(ctx, events):
    if not events:
        return
    bodies = []
    for e in events:
        try:
            body = e.body_as_str(encoding="UTF-8").strip()
        except Exception:
            continue
        if body.startswith("{"):
            bodies.append(body.replace("\r", " ").replace("\n", " "))
    if bodies:
        for attempt in range(6):
            try:
                insert(bodies)
                break
            except Exception as ex:
                log.warning("ClickHouse insert failed (%s), retry %d", ex, attempt + 1)
                time.sleep(5 * (attempt + 1))
        else:
            raise RuntimeError("ClickHouse insert failed repeatedly")
    with lock:
        positions[ctx.partition_id] = events[-1].sequence_number
        save_positions()
    log.info("partition %s: %d events stored", ctx.partition_id, len(bodies))

def on_error(ctx, err):
    log.warning("partition %s: %s", getattr(ctx, "partition_id", "-"), err)

def main():
    client = EventHubConsumerClient(NAMESPACE, HUB, GROUP, ManagedIdentityCredential())
    with client:
        pids = client.get_partition_ids()
        start = {p: positions.get(p, "-1") for p in pids}
        inclusive = {p: p not in positions for p in pids}
        log.info("starting: %s", start)
        client.receive_batch(on_event_batch=on_batch, on_error=on_error, max_batch_size=200, max_wait_time=15,
                             starting_position=start, starting_position_inclusive=inclusive)

if __name__ == "__main__":
    main()
EOF
sudo tee /etc/systemd/system/ehconsumer.service > /dev/null <<'EOF'
[Unit]
Description=Event Hubs azure-logs to ClickHouse (managed identity)
After=network-online.target clickhouse-server.service
Wants=network-online.target
[Service]
User=ehconsumer
ExecStart=/opt/ehconsumer/venv/bin/python /opt/ehconsumer/ehconsumer.py
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now ehconsumer
sleep 20
sudo journalctl -u ehconsumer -n 5 --no-pager
```

> **✅ Check:** The journal shows **starting: {'0': '-1', '1': '-1'}** (both partitions, from the beginning) and no error. After the first Azure logs arrive (5–10 minutes) it shows lines such as **partition 0: 12 events stored**.
>
> `systemctl is-active ehconsumer` prints **active**.

> **💡 Why:** ManagedIdentityCredential gets a token from Azure for the VM's identity – no password or key is stored for Event Hubs. The ClickHouse password of the ehconsumer user is in /etc/ehconsumer/ch_password, readable only by the service account.
>
> The service remembers the last event it stored per partition in /var/lib/ehconsumer/positions.json, so a restart doesn't load events twice.

> [!WARNING]
> If the journal shows **Unauthorized** or **AuthenticationError**, the role assignment isn't active yet: wait 5 minutes and run `sudo systemctl restart ehconsumer`.

## 11.5 Install Vector on the collector

> **📍 Where:** Linux shell (Bastion SSH) on **vm-lz-collector** (10.6.8.4)

Replace **REPLACE_WITH_VECTOR_PASSWORD** with &lt;CH_VECTOR_PASSWORD&gt; in Notepad first.

**▶ Linux shell – vm-lz-collector**

```bash
bash -c "$(curl -L https://setup.vector.dev)"
sudo apt-get install -y vector
sudo tee /etc/vector/vector.yaml > /dev/null <<'EOF'
sources:
  syslog_udp:
    type: socket
    mode: udp
    address: 0.0.0.0:5514
    max_length: 65535
transforms:
  parse:
    type: remap
    inputs: ["syslog_udp"]
    source: |
      raw = to_string(.message) ?? ""
      peer = to_string(.host) ?? ""
      body = replace(raw, r'^<\d+>', "")
      kv = parse_key_value(body, key_value_delimiter: "=", field_delimiter: " ") ?? {}
      flat = map_values(kv) -> |v| { if is_string(v) { v } else { encode_json(v) } }
      . = {}
      .host = peer
      .devname = string(kv.devname) ?? string(kv.device_id) ?? peer
      if peer == "10.6.1.36" { .devname = "LZ-HUB-FWB" }
      .logtype = string(kv.type) ?? ""
      .subtype = string(kv.subtype) ?? ""
      .level = string(kv.level) ?? string(kv.pri) ?? ""
      .action = string(kv.action) ?? ""
      .srcip = string(kv.srcip) ?? string(kv.src) ?? ""
      .dstip = string(kv.dstip) ?? string(kv.dst) ?? ""
      .dstport = to_int(kv.dstport) ?? to_int(kv.dst_port) ?? 0
      .policyid = to_int(kv.policyid) ?? 0
      .service = string(kv.service) ?? ""
      .msg = string(kv.msg) ?? ""
      .attack = string(kv.attack) ?? string(kv.main_type) ?? ""
      .fields = flat
      .raw = body
sinks:
  clickhouse:
    type: clickhouse
    inputs: ["parse"]
    endpoint: "http://10.6.8.5:8123"
    database: "siem"
    table: "fortinet_logs"
    skip_unknown_fields: true
    auth:
      strategy: basic
      user: vector
      password: "REPLACE_WITH_VECTOR_PASSWORD"
    batch:
      timeout_secs: 1
EOF
sudo chown root:vector /etc/vector/vector.yaml
sudo chmod 640 /etc/vector/vector.yaml
sudo vector validate /etc/vector/vector.yaml
sudo systemctl enable vector
sudo systemctl restart vector
sudo systemctl status vector --no-pager | head -5
```

> **✅ Check:** vector validate ends with **Validated**, and the service status is **active (running)**.

> [!NOTE]
> The password is written into vector.yaml, which only root and the vector service can read (640). Vector 0.61 did not replace ${VARIABLES} in this field (tested).
>
> FortiWeb sends no device name, so Vector names messages from 10.6.1.36 **LZ-HUB-FWB**. FortiGate logs use field names like srcip/dstip, FortiWeb uses src/dst – the script fills the same columns for both, keeps every field in the map fields and the whole message in raw.
>
> **timeout_secs: 1** sends a batch every second, so new logs are searchable after about one second.

## 11.6 Install Grafana on the collector

**▶ Linux shell – vm-lz-collector**

```bash
sudo apt-get install -y apt-transport-https wget gnupg
sudo mkdir -p /etc/apt/keyrings
sudo wget -q -O /etc/apt/keyrings/grafana.asc https://apt.grafana.com/gpg-full.key
echo "deb [signed-by=/etc/apt/keyrings/grafana.asc] https://apt.grafana.com stable main" | sudo tee /etc/apt/sources.list.d/grafana.list
sudo apt-get update
sudo apt-get install -y grafana
sudo grafana-cli plugins install grafana-clickhouse-datasource
sudo systemctl enable grafana-server
sudo systemctl restart grafana-server
```

> **📍 Where:** Jump VM › Edge › http://10.6.8.4:3000

1. Log in with **admin** / **admin**. Grafana asks you to choose a new password – do it and write it in the worksheet.
1. Left menu: **Connections** › **Data sources** › **Add new data source**. Search **ClickHouse** and select it.
1. Server address: **10.6.8.5**. Server port: **9000**. Protocol: **Native**. Secure connection: **off**.
1. Username: **grafana**. Password: &lt;CH_GRAFANA_PASSWORD&gt;.
1. Click **Save &amp; test**. You should see a green **Data source is working** message.

> [!NOTE]
> The data source name you choose is only a label. The first build used **ClickHouse-SIEM**.

> [!TIP]
> **Ready-made dashboard.** Import [siem/grafana/lz-siem-demo-dashboard.json](../siem/grafana/lz-siem-demo-dashboard.json): Grafana › **Dashboards** › **New** › **Import** › **Upload dashboard JSON file** › select your ClickHouse data source › **Import**. It creates the dashboard **LZ SIEM demo** (6 panels, uid lz-siem-demo) that scenario S11 uses.

## 11.7 Send FortiGate and FortiWeb logs to the collector

> **📍 Where:** Jump VM › Edge › http://10.6.0.68 (active edge FortiGate – FGCP copies it to the passive unit) › &gt;_ CLI Console, then the same on http://10.6.0.132 (VPN FortiGate)

**▶ FortiGate CLI Console – active edge FortiGate, then VPN FortiGate**

```text
config log syslogd setting
    set status enable
    set server "10.6.8.4"
    set port 5514
    set format default
end
config log syslogd filter
    set severity information
    set forward-traffic enable
    set local-traffic disable
end
show log syslogd setting
diagnose log test
```

> [!WARNING]
> If FortiOS asks a **(y/n)** question after `set port 5514`, type **y**. In the first build an answer of n left the VPN FortiGate on port 514, and its logs never arrived.

> [!NOTE]
> diagnose log test creates a set of test log messages, so you can check the pipeline immediately. The DC and branch FortiGates get their syslog settings in [chapter 13](13-phase-10-sdwan-ipsec.md) (blocks 13-G and 13-I).

> **📍 Where:** FortiWeb GUI (https://10.6.1.36:8443) › &gt;_ icon (CLI Console), or the serial console of vm-lz-fwb

**▶ FortiWeb CLI**

```text
config log syslog-policy
    edit "siem-collector"
        config syslog-server-list
            edit 1
                set server 10.6.8.4
                set port 5514
                set proto udp
                set format default
            next
        end
    next
end
config log syslogd
    set status enable
    set severity information
    set policy "siem-collector"
    set logtype elog tlog alog
end
config log traffic-log
    set status enable
end
get log syslogd
```

> **✅ Check:** get log syslogd shows status enable and policy siem-collector.

> [!NOTE]
> In the FortiWeb GUI the syslog server is under **Log &amp; Report › Log Policy › Syslog Policy** (server 10.6.8.4, port 5514) and syslog itself under **Log &amp; Report › Log Config › Global Log Settings** (Syslog on, Information). The global traffic-log switch (config log traffic-log) exists only in the CLI on FortiWeb 7.0.1 and later.

### Traffic logs for each server policy (new in v0.7)

On FortiWeb 7.0 and later the global switch alone isn't enough: each server policy needs **tlog** as well, otherwise Log Access › Traffic stays empty and the SIEM gets no FortiWeb traffic rows (found on 1 Dec 2026). Paste this in the same FortiWeb CLI:

**▶ FortiWeb CLI – traffic logs for pol-app1 and pol-app2**

```text
config server-policy policy
    edit "pol-app1"
        set tlog enable
    next
    edit "pol-app2"
        set tlog enable
    next
end
show full-configuration server-policy policy | grep -i tlog
```

> **✅ Check:** The last command prints **set tlog enable** twice. On the client VM open http://&lt;EDGE_PIP&gt;: FortiWeb › **Log &amp; Report › Log Access › Traffic** shows the request with source &lt;CLIENT_PIP&gt;, policy pol-app1 and return code 200.

GUI alternative: **Policy › Server Policy** › select **pol-app1** › **Edit** › scroll down to **Log Config** › switch on **Enable Traffic Log** › **OK**; then the same for pol-app2. The Log Config section appears only when the global traffic-log switch above is on.

<p align="center"><img src="images/fwb-server-policy.png" alt="FortiWeb › Policy › Server Policy in the first build: select pol-app1, then click Edit" width="826"></p>

<p align="center"><em>FortiWeb › Policy › Server Policy in the first build: select pol-app1, then click Edit</em></p>

> [!NOTE]
> Traffic logs of a busy site wear the log disk, which is why FortiWeb leaves them off by default. The demo's traffic is small.

## 11.8 Check that logs arrive

1. From the client VM, open http://&lt;EDGE_PIP&gt; a few times and the SQL-injection URL once ([section 9.4](09-phase-06-fortiweb-waf.md#94-test-app1-from-the-internet-client-vm)).
1. On the jump VM, open `https://app-lz-demo-<suffix>.azurewebsites.net` a few times (this creates App Service HTTP logs).
1. In Cloud Shell, try to read the Key Vault from the internet. It is refused because public access is disabled; Key Vault audit logs record such requests: `az keyvault secret list --vault-name kv-lz-demo-$suffix`
1. Wait 5–10 minutes (Azure diagnostic logs are delivered in batches).
1. Open ClickHouse’s built-in query page on the jump VM: Edge → http://10.6.8.5:8123/play. At the top enter user **grafana** and its password.
1. Paste each query below (one at a time) and click **Run**.

**▶ ClickHouse play page (http://10.6.8.5:8123/play) or clickhouse-client**

```sql
SELECT count() AS rows, max(ts) AS latest FROM siem.fortinet_logs;
SELECT devname, count() AS events, max(ts) AS latest FROM siem.fortinet_logs GROUP BY devname ORDER BY devname;
SELECT ts, devname, logtype, action, srcip, dstip, dstport, policyid FROM siem.fortinet_logs ORDER BY ts DESC LIMIT 20;
SELECT ts, devname, srcip, attack, action, fields['http_url'] AS url FROM siem.fortinet_logs WHERE logtype = 'attack' ORDER BY ts DESC LIMIT 20;
SELECT ts, category, operation_name, result, caller_ip FROM siem.azure_logs ORDER BY ts DESC LIMIT 20;
SELECT toTimeZone(ts, 'Asia/Jakarta') AS wib, devname, logtype, action, srcip, dstip, dstport FROM siem.fortinet_logs ORDER BY ts DESC LIMIT 20;
```

> **✅ Check:** fortinet_logs has recent rows from **LZ-HUB-EDGE-A** (or -B), **LZ-HUB-VPN** and **LZ-HUB-FWB**; LZ-DC-FGT and LZ-BR-FGT follow after [chapter 13](13-phase-10-sdwan-ipsec.md). FortiWeb sends attack and event rows, and traffic rows once tlog is on ([section 11.7](#117-send-fortigate-and-fortiweb-logs-to-the-collector)).
>
> The attack query shows the SQL-injection attempt from &lt;CLIENT_PIP&gt; (FortiWeb, action Alert_Deny).
>
> azure_logs shows rows with category **AppServiceHTTPLogs** and **AuditEvent** (Key Vault); **GatewayLogs** (API Management) appear after calls to the API gateway.
>
> The last query shows the same rows with Jakarta time in the column wib – the ts column is UTC.

### Optional: a simple Grafana dashboard

1. Grafana › **Dashboards › New › New dashboard › Add visualization** › select the ClickHouse data source.
2. Query type **SQL Editor**. Paste the first query below. Visualization: **Time series**. Title: "Events per minute by device". Click **Back to dashboard**.
3. Add a second visualization with the second query, visualization **Table**, title "Latest web attacks".
4. Add a third with the third query, visualization **Table**, title "Denied and blocked traffic".
5. Click **Save dashboard**. Name: **LZ SIEM demo**.

**▶ Grafana – SQL Editor (one query per visualization)**

```sql
SELECT $__timeInterval(ts) AS time, devname, count() AS events FROM siem.fortinet_logs WHERE $__timeFilter(ts) GROUP BY time, devname ORDER BY time
SELECT ts, devname, srcip, attack, action, fields['http_url'] AS url FROM siem.fortinet_logs WHERE $__timeFilter(ts) AND logtype = 'attack' ORDER BY ts DESC LIMIT 50
SELECT ts, devname, srcip, dstip, dstport, policyid, action FROM siem.fortinet_logs WHERE $__timeFilter(ts) AND action IN ('deny','blocked','block','dropped') ORDER BY ts DESC LIMIT 50
```

## 11.9 Threat feeds for the edge FortiGates (S5)

The free licence gets no FortiGuard web categories, so the edge FortiGates can't recognise malicious sites on their own. **Threat feeds** narrow that gap: a FortiGate downloads a block list from a web server and refreshes it automatically. Here the collector VM is the feed server. Every hour it combines your own entries with two free public lists (downloaded at most once a day) and publishes two files; the edge FortiGates fetch them every 5 minutes.

| Threat feed (FortiGate) | File on the collector | Content | Used in |
|---|---|---|---|
| lz-block-urls – type FortiGuard Category (remote category 192) | http://10.6.8.4/feeds/lz-block-urls.txt | your own sites + Block List Project ransomware domains (MIT licence, about 1,900 domains) | Web filter profile wf-demo → policy 2 azure-to-internet |
| lz-block-ips – type IP Address | http://10.6.8.4/feeds/lz-block-ips.txt | your own addresses + Spamhaus DROP (networks run by criminals, about 1,750 ranges, free for any use) | Destination of policy 2, excluded like the private ranges (dstaddr-negate) |

> [!NOTE]
> Tested on 20 Nov 2026 (read-only, DC FortiGate): the free licence allows 256 threat feeds (print tablesize: system.external-resource) – they are not limited like policies. Both feeds plug into the existing policy 2, so the edge FortiGates still use only three policies.
>
> Not tested yet: whether the web filter blocks a feed category without a FortiGuard web filter subscription, and whether FortiOS accepts a feed inside a negated destination. Step 4 shows both; the WARNING at the end of this section gives the fallback.

### Step 1: let the edge FortiGates reach the feed server

> **📍 Where:** Azure Cloud Shell (PowerShell) – variables block loaded

**▶ Azure Cloud Shell (PowerShell)**

```powershell
az network nsg rule create -g $rgSiem --nsg-name nsg-siem -n Allow-Feeds-From-Edge --priority 130 --direction Inbound --access Allow --protocol Tcp --source-address-prefixes 10.6.0.64/26 --destination-address-prefixes 10.6.8.4 --destination-port-ranges 80 -o none
az network nsg rule list -g $rgSiem --nsg-name nsg-siem -o table --query "[].{Name:name, Priority:priority, Ports:destinationPortRange}"
```

> **✅ Check:** nsg-siem lists Allow-Feeds-From-Edge with priority 130 and port 80, above Deny-All-Other-Inbound (4000).

### Step 2: the feed server on the collector VM

> **📍 Where:** Linux shell (Bastion SSH) on vm-lz-collector (10.6.8.4)

**▶ Linux shell – vm-lz-collector**

```bash
sudo apt-get install -y nginx
sudo mkdir -p /etc/lz-feeds /var/www/html/feeds
sudo tee /etc/lz-feeds/own-urls.txt > /dev/null <<'EOF'
# Own URL block list - one site or URL per line (wildcard example: *.example.net)
# Demo test entry - a harmless reserved site used in scenario S5
example.org
EOF
sudo tee /etc/lz-feeds/own-ips.txt > /dev/null <<'EOF'
# Own IP block list - one IP address, range or subnet per line
# Demo test entry - Cloudflare's second public DNS address, harmless to block in this demo
1.0.0.1
EOF
sudo tee /usr/local/bin/lz-feeds.sh > /dev/null <<'EOF'
#!/bin/bash
# Builds the two threat-feed files for the edge FortiGates (cron: every hour at minute 17).
# Public lists are downloaded at most once a day; your own entries are published on every run.
OUT=/var/www/html/feeds; C=/var/cache/lz-feeds; mkdir -p $C
get() {  # get <cache file> <URL>: download only if the cached copy is missing or older than one day
  if [ -z "$(find $C/$1 -mmin -1440 2>/dev/null)" ]; then
    curl -fsS -m 60 -o $C/$1.new "$2" && mv $C/$1.new $C/$1 || echo "$(date) download of $1 failed - cached copy kept"
  fi
}
get ransomware.txt https://blocklistproject.github.io/Lists/alt-version/ransomware-nl.txt
get drop.txt https://www.spamhaus.org/drop/drop.txt
T=$(mktemp)
# 1. Sites: your own entries + Block List Project ransomware domains (MIT licence)
cat /etc/lz-feeds/own-urls.txt $C/ransomware.txt 2>/dev/null | tr -d '\r' | grep -Ev '^\s*(#|$)' | sort -u > $T && install -m 644 $T $OUT/lz-block-urls.txt
# 2. IP ranges: your own entries + Spamhaus DROP (free for any use)
{ cat /etc/lz-feeds/own-ips.txt; grep -v '^;' $C/drop.txt 2>/dev/null | cut -d' ' -f1; } | tr -d '\r' | grep -Ev '^\s*(#|$)' | sort -u > $T && install -m 644 $T $OUT/lz-block-ips.txt
rm -f $T
echo "$(date) feeds: $(wc -l < $OUT/lz-block-urls.txt) URLs, $(wc -l < $OUT/lz-block-ips.txt) IP ranges"
EOF
sudo chmod 755 /usr/local/bin/lz-feeds.sh
echo "17 * * * * root /usr/local/bin/lz-feeds.sh >> /var/log/lz-feeds.log 2>&1" | sudo tee /etc/cron.d/lz-feeds
sudo /usr/local/bin/lz-feeds.sh
wc -l /var/www/html/feeds/*.txt
curl -s http://10.6.8.4/feeds/lz-block-ips.txt | head -3
```

> **✅ Check:** The script prints a line such as "feeds: 1905 URLs, 1749 IP ranges" and wc -l shows both files.
>
> The last command shows the first lines of the IP feed, for example 1.0.0.1 and 1.10.16.0/20.

> **💡 Why:** One place for your own entries: the security team edits /etc/lz-feeds/own-urls.txt or own-ips.txt and runs sudo /usr/local/bin/lz-feeds.sh. The demo entries (example.org, 1.0.0.1) are harmless addresses used in scenario S5 to show a block.
>
> The script cleans the public lists before the FortiGates see them – Spamhaus marks comments with ; which FortiOS doesn't accept – and keeps a cached copy when a download fails. The FortiGates need no access to the list publishers; the collector reaches them through the edge FortiGates like any other server.
>
> Spamhaus asks users not to download DROP more than once a day, so the script downloads the public lists at most once a day. Cron runs it at minute 17 of every hour, so changes to your own entries reach the FortiGates within about an hour – or at once when you run the script yourself.

### Step 3: the threat feeds on the edge FortiGates

> **📍 Where:** Jump VM › Edge › http://10.6.0.68 (active edge FortiGate) › &gt;_ CLI Console – FGCP copies the configuration to the passive unit

**▶ FortiGate CLI Console – edge FortiGate**

```text
config system external-resource
    edit "lz-block-urls"
        set type category
        set category 192
        set resource "http://10.6.8.4/feeds/lz-block-urls.txt"
        set refresh-rate 5
    next
    edit "lz-block-ips"
        set type address
        set resource "http://10.6.8.4/feeds/lz-block-ips.txt"
        set refresh-rate 5
    next
end
config webfilter profile
    edit "wf-demo"
        config ftgd-wf
            config filters
                edit 1
                    set category 192
                    set action block
                next
            end
        end
    next
end
config firewall policy
    edit 2
        append dstaddr "lz-block-ips"
    next
end
show firewall policy 2
```

> **✅ Check:** show firewall policy 2 shows set dstaddr "net-private" "lz-block-ips" with set dstaddr-negate enable.

### Step 4: check the feeds

1. Edge CLI: `diagnose sys external-resource stats`. Expected: one line per feed with **valid lines** above 1,000, **error lines: 0** and **used: yes**.
2. Edge GUI › **Security Fabric › External Connectors**: both threat feeds show a green connection status. Open one and click **View Entries**.
3. Bastion SSH to vm-lz-app1-web: `curl -sI -m 5 http://example.org | head -1` – expected: **HTTP/1.1 403 Forbidden** (the FortiGate's block page).
4. Same shell: `curl -sI -m 5 https://1.0.0.1 | head -1` – expected: no answer after 5 seconds (blocked by the IP feed). `curl -sI -m 5 https://www.microsoft.com | head -1` still answers.
5. Edge GUI › **Log &amp; Report › Security Events › Web Filter**: example.org with category lz-block-urls (192) and action blocked. **Forward Traffic**: 1.0.0.1 denied by the implicit deny (policy 0).

> [!WARNING]
> If example.org is **not** blocked, the free licence doesn't apply feed categories without a FortiGuard web filter subscription. Keep the IP feed, and add the sites you need to the static URL filter of block 6-C instead.
>
> If FortiOS refuses `append dstaddr "lz-block-ips"` with an error, the IP feed can't be used on the edge FortiGates: a separate deny policy would exceed the 3-policy limit. Keep the URL feed and the static URL filter.
>
> In the fallback of [section 6.8](06-phase-03-fortigate-ha-bastion-jump.md#68-fallback--standby-switch-if-the-cluster-does-not-form), paste the step 3 block on both edge FortiGates.

> [!NOTE]
> Sources checked on 20 Nov 2026: Spamhaus DROP (updated daily, free for any use – spamhaus.org/drop/terms) and the Block List Project ransomware list (MIT licence, updated irregularly – last update July 2026). Not used: abuse.ch URLhaus and ThreatFox (bulk downloads now need an account), the Feodo Tracker IP list (not updated since March 2026) and OpenPhish (its terms forbid showing the data to third parties).
>
> DNS filtering with domain feeds isn't used: the servers ask Azure DNS (168.63.129.16), which the FortiGate never sees. Production uses FortiGuard (categories, current signatures and IP reputation); Contoso's security team chooses any extra feeds and checks their terms.

---

<sub>[← 10. Phase 7 – App2: AKS, App Service and API Management](10-phase-07-app2-aks-appservice-apim.md) · [Contents](README.md) · [12. Phase 9 – Simulated on-premises data centre and branch →](12-phase-09-simulated-dc-and-branch.md)</sub>
