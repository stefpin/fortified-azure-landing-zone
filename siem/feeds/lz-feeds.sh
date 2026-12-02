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
