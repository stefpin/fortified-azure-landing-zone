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
