-- SIEM tables of the demo (runbook section 11.4). Paste into clickhouse-client --multiquery.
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
