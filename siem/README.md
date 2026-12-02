# SIEM files

The demo's SIEM collects **FortiGate and FortiWeb logs** (syslog) and **Azure platform logs** (through Event Hubs) in
**ClickHouse**, and shows them in **Grafana**. Every file here is also printed, with the full install steps, in
[chapter 11 of the runbook](../docs/11-phase-08-siem-clickhouse.md). Use these copies if you prefer to download or
review them.

```mermaid
flowchart LR
    FG["FortiGates + FortiWeb"] -->|syslog UDP 5514| V["Vector<br/>(collector VM)"]
    V --> CH[("ClickHouse<br/>siem.fortinet_logs")]
    AZ["Azure resource logs"] --> EH["Event Hubs<br/>(private endpoint)"]
    EH -->|managed identity| EC["ehconsumer<br/>(ClickHouse VM)"]
    EC --> CH2[("ClickHouse<br/>siem.azure_logs")]
    CH --> G["Grafana<br/>LZ SIEM demo"]
    CH2 --> G
```

| File | Goes to | Runbook |
|---|---|---|
| [`clickhouse/siem-schema.sql`](clickhouse/siem-schema.sql) | Run once with `clickhouse-client --multiquery` on the ClickHouse VM. It creates the tables (30-day retention) | [11.4](../docs/11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse) |
| [`clickhouse/config.d/listen.xml`](clickhouse/config.d/listen.xml), [`clickhouse/users.d/default-access.xml`](clickhouse/users.d/default-access.xml) | `/etc/clickhouse-server/…` on the ClickHouse VM | [11.4](../docs/11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse) |
| [`ehconsumer/ehconsumer.py`](ehconsumer/ehconsumer.py), [`ehconsumer/ehconsumer.service`](ehconsumer/ehconsumer.service) | `/opt/ehconsumer/` and `/etc/systemd/system/` on the ClickHouse VM. Reads Event Hubs with the VM's **managed identity**: no keys or connection strings | [11.4](../docs/11-phase-08-siem-clickhouse.md#114-install-and-configure-clickhouse) |
| [`vector/vector.yaml`](vector/vector.yaml) | `/etc/vector/vector.yaml` on the collector VM (syslog in, ClickHouse out) | [11.5](../docs/11-phase-08-siem-clickhouse.md#115-install-vector-on-the-collector) |
| [`grafana/lz-siem-demo-dashboard.json`](grafana/lz-siem-demo-dashboard.json) | Grafana › Dashboards › New › Import. It asks you to pick your ClickHouse data source | [11.6](../docs/11-phase-08-siem-clickhouse.md#116-install-grafana-on-the-collector) |
| [`feeds/lz-feeds.sh`](feeds/lz-feeds.sh), [`feeds/lz-feeds.cron`](feeds/lz-feeds.cron), [`feeds/own-urls.txt`](feeds/own-urls.txt), [`feeds/own-ips.txt`](feeds/own-ips.txt) | Collector VM: builds the two threat-feed files every hour (your own entries + Spamhaus DROP + Block List Project) that the edge FortiGates download | [11.9](../docs/11-phase-08-siem-clickhouse.md#119-threat-feeds-for-the-edge-fortigates-s5) |

> [!IMPORTANT]
> Placeholders such as `<CH_VECTOR_PASSWORD>` or `<EVENTHUB_NAMESPACE>` must be replaced with your own values, as the
> runbook explains. Keep the real passwords out of Git.

> [!NOTE]
> Check the terms of any public block list before you use it. Spamhaus DROP and the Block List Project lists are free
> to use; your security team decides which feeds production uses.
