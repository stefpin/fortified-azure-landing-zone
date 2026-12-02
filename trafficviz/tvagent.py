#!/usr/bin/env python3
"""LZ demo traffic agent (part of the LZ traffic visualizer).

Runs ping, TCP-connect and HTTP(S) probes when the controller asks for them and keeps the
results until the controller collects them. Python 3.9+, standard library only.

Every request must be signed: header X-TV-Auth: <unix-ts>.<nonce>.<hex-sig> where
sig = HMAC-SHA256(key, "<ts>.<nonce>.<METHOD>.<path+query>.<sha256-hex(body)>").

  GET    /v1/health                    agent name, version, addresses, running jobs
  POST   /v1/jobs                      start a job {id,type,target|url,port,interval,duration,timeout,size}
  GET    /v1/jobs/<id>?after=N&wait=S  results with seq > N (long-poll up to S seconds)
  DELETE /v1/jobs/<id>                 stop a job

Safety limits: targets must be in allow_cidrs / allow_hosts, interval >= min_interval,
duration <= max_duration, at most max_jobs jobs at a time.
"""
import argparse
import collections
import errno
import hashlib
import hmac
import http.client
import http.server
import ipaddress
import json
import os
import platform
import random
import re
import socket
import ssl
import struct
import sys
import threading
import time
import urllib.parse

VERSION = "1.0.0"
IS_WINDOWS = os.name == "nt"

DEFAULTS = {
    "name": socket.gethostname(),
    "listen": "0.0.0.0",
    "port": 7799,
    "key": "",
    "allow_cidrs": ["10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"],
    "allow_hosts": [],
    "max_jobs": 8,
    "max_duration": 900,
    "min_interval": 0.2,
    "log_file": "",
}

_log_lock = threading.Lock()
LOG_FILE = None


def log(msg):
    line = time.strftime("%Y-%m-%d %H:%M:%S ") + msg
    with _log_lock:
        if LOG_FILE:
            try:
                if os.path.exists(LOG_FILE) and os.path.getsize(LOG_FILE) > 2_000_000:
                    os.replace(LOG_FILE, LOG_FILE + ".1")
                with open(LOG_FILE, "a", encoding="utf-8") as f:
                    f.write(line + "\n")
            except OSError:
                pass
        elif sys.stderr is not None:
            print(line, file=sys.stderr, flush=True)


# ----------------------------------------------------------------------------- probes
def _route_src(dst):
    """Local address the OS would use to reach dst (no packet is sent)."""
    try:
        u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            u.connect((dst, 9))
            return u.getsockname()[0]
        finally:
            u.close()
    except OSError:
        return None


def _csum(data):
    if len(data) % 2:
        data += b"\x00"
    s = sum(struct.unpack("!%dH" % (len(data) // 2), data))
    s = (s >> 16) + (s & 0xFFFF)
    s += s >> 16
    return ~s & 0xFFFF


_ICMP_MODE = None  # Linux: "dgram" (unprivileged ICMP socket) or "raw"


def _ping_posix(dst, timeout, size, seq):
    """One echo request. A new socket per probe gives every probe its own ICMP id, so each
    probe is a new session on the FortiGates and shows up in their logs."""
    global _ICMP_MODE
    sock = None
    if _ICMP_MODE in (None, "dgram"):
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_ICMP)
            _ICMP_MODE = "dgram"
        except OSError:
            _ICMP_MODE = "raw"
    if sock is None:
        sock = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP)
    raw = _ICMP_MODE == "raw"
    ident = random.randint(1, 0xFFFF)
    seq16 = seq & 0xFFFF
    payload = (b"LZ-TV" + struct.pack("!d", time.time())).ljust(max(size, 14), b"\x00")
    header = struct.pack("!BBHHH", 8, 0, 0, ident, seq16)
    packet = struct.pack("!BBHHH", 8, 0, _csum(header + payload), ident, seq16) + payload
    src = None
    try:
        if not raw:
            sock.setsockopt(socket.IPPROTO_IP, 12, 1)  # IP_RECVTTL
        sock.connect((dst, 0))
        src = sock.getsockname()[0]
        t0 = time.perf_counter()
        sock.send(packet)
        deadline = t0 + timeout
        while True:
            left = deadline - time.perf_counter()
            if left <= 0:
                return {"ok": False, "err": "timeout", "src": src}
            sock.settimeout(left)
            try:
                if raw:
                    data = sock.recv(4096)
                    ihl = (data[0] & 0x0F) * 4
                    ttl = data[8]
                    icmp = data[ihl:]
                else:
                    icmp, anc, _flags, _addr = sock.recvmsg(4096, socket.CMSG_SPACE(4))
                    ttl = None
                    for level, ctype, cdata in anc:
                        if level == socket.IPPROTO_IP and ctype == 2 and len(cdata) >= 4:  # IP_TTL
                            ttl = struct.unpack("i", cdata[:4])[0]
            except socket.timeout:
                return {"ok": False, "err": "timeout", "src": src}
            if len(icmp) < 8:
                continue
            itype, _code, _ck, iid, iseq = struct.unpack("!BBHHH", icmp[:8])
            if itype == 0 and iseq == seq16 and (not raw or iid == ident):
                rtt = (time.perf_counter() - t0) * 1000.0
                return {"ok": True, "rtt": round(rtt, 2), "ttl": ttl, "src": src}
            if raw and itype in (3, 11) and len(icmp) >= 36:
                inner = icmp[8:]
                ihl2 = (inner[0] & 0x0F) * 4
                if len(inner) >= ihl2 + 8:
                    _t, _c, _k, i2, s2 = struct.unpack("!BBHHH", inner[ihl2:ihl2 + 8])
                    if i2 == ident and s2 == seq16:
                        return {"ok": False, "err": "unreachable" if itype == 3 else "ttl-exceeded", "src": src}
    except OSError as e:
        return {"ok": False, "err": _oserr(e), "src": src or _route_src(dst)}
    finally:
        sock.close()


if IS_WINDOWS:
    import ctypes

    class _IPOPT(ctypes.Structure):
        _fields_ = [("Ttl", ctypes.c_ubyte), ("Tos", ctypes.c_ubyte), ("Flags", ctypes.c_ubyte),
                    ("OptionsSize", ctypes.c_ubyte), ("OptionsData", ctypes.c_void_p)]

    class _ECHOREPLY(ctypes.Structure):
        _fields_ = [("Address", ctypes.c_ulong), ("Status", ctypes.c_ulong), ("RoundTripTime", ctypes.c_ulong),
                    ("DataSize", ctypes.c_ushort), ("Reserved", ctypes.c_ushort), ("Data", ctypes.c_void_p),
                    ("Options", _IPOPT)]

    _iphlp = ctypes.WinDLL("iphlpapi.dll", use_last_error=True)
    _iphlp.IcmpCreateFile.restype = ctypes.c_void_p
    _iphlp.IcmpCloseHandle.argtypes = [ctypes.c_void_p]
    _iphlp.IcmpSendEcho.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_ushort,
                                    ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
    _iphlp.IcmpSendEcho.restype = ctypes.c_ulong

_WIN_STATUS = {11002: "net-unreachable", 11003: "unreachable", 11004: "unreachable", 11005: "unreachable",
               11010: "timeout", 11013: "ttl-exceeded", 11050: "failure"}


def _ping_windows(dst, timeout, size, seq):
    src = _route_src(dst)
    handle = _iphlp.IcmpCreateFile()
    if not handle or handle == ctypes.c_void_p(-1).value:
        return {"ok": False, "err": "icmp-handle", "src": src}
    try:
        payload = (b"LZ-TV" + struct.pack("!I", seq & 0xFFFFFFFF)).ljust(max(size, 10), b"\x00")
        bufsize = ctypes.sizeof(_ECHOREPLY) + len(payload) + 64
        buf = ctypes.create_string_buffer(bufsize)
        addr = struct.unpack("<L", socket.inet_aton(dst))[0]
        t0 = time.perf_counter()
        n = _iphlp.IcmpSendEcho(handle, addr, payload, len(payload), None, buf, bufsize, int(timeout * 1000))
        rtt = (time.perf_counter() - t0) * 1000.0
        if n == 0:
            return {"ok": False, "err": _WIN_STATUS.get(ctypes.get_last_error(), "timeout"), "src": src}
        rep = _ECHOREPLY.from_buffer(buf)
        if rep.Status != 0:
            return {"ok": False, "err": _WIN_STATUS.get(rep.Status, "status-%d" % rep.Status), "src": src}
        return {"ok": True, "rtt": round(rtt, 2), "ttl": rep.Options.Ttl, "src": src}
    finally:
        _iphlp.IcmpCloseHandle(handle)


def probe_ping(dst, timeout, size, seq):
    return _ping_windows(dst, timeout, size, seq) if IS_WINDOWS else _ping_posix(dst, timeout, size, seq)


_UNREACH = {getattr(errno, n) for n in ("EHOSTUNREACH", "ENETUNREACH") if hasattr(errno, n)} | {10051, 10065}


def _oserr(e):
    if isinstance(e, ConnectionRefusedError):
        return "refused"
    if isinstance(e, ConnectionResetError):
        return "reset"
    if isinstance(e, socket.timeout):
        return "timeout"
    if isinstance(e, ssl.SSLError):
        return "tls-error"
    if getattr(e, "errno", None) in _UNREACH or getattr(e, "winerror", None) in (10051, 10065):
        return "unreachable"
    return "error: %s" % (getattr(e, "strerror", None) or e)


def probe_tcp(dst, port, timeout):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    t0 = time.perf_counter()
    try:
        s.connect((dst, port))
        rtt = (time.perf_counter() - t0) * 1000.0
        return {"ok": True, "rtt": round(rtt, 2), "src": s.getsockname()[0]}
    except OSError as e:
        out = {"ok": False, "err": _oserr(e), "src": _route_src(dst)}
        if out["err"] == "refused":
            out["rtt"] = round((time.perf_counter() - t0) * 1000.0, 2)
        return out
    finally:
        s.close()


_TITLE = re.compile(rb"<title[^>]*>(.*?)</title>", re.I | re.S)
_H1 = re.compile(rb"<h1[^>]*>(.*?)</h1>", re.I | re.S)
_TAGS = re.compile(r"<[^>]+>")


def probe_http(url, dst, timeout, method="GET", verify=True):
    u = urllib.parse.urlsplit(url)
    https = u.scheme == "https"
    host = u.hostname
    port = u.port or (443 if https else 80)
    path = (u.path or "/") + ("?" + u.query if u.query else "")
    t0 = time.perf_counter()
    sock = None
    src = None
    stage = "connect"
    try:
        sock = socket.create_connection((dst, port), timeout=timeout)
        src = sock.getsockname()[0]
        t_conn = (time.perf_counter() - t0) * 1000.0
        if https:
            stage = "tls"
            ctx = ssl.create_default_context()
            if not verify:
                ctx.check_hostname = False
                ctx.verify_mode = ssl.CERT_NONE
            sock = ctx.wrap_socket(sock, server_hostname=host)
        stage = "response"
        conn = http.client.HTTPConnection(host, port, timeout=timeout)
        conn.sock = sock
        conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        conn.putheader("Host", host if port == (443 if https else 80) else "%s:%d" % (host, port))
        conn.putheader("User-Agent", "Mozilla/5.0 (compatible; LZ-TrafficAgent/%s)" % VERSION)
        conn.putheader("Accept", "*/*")
        conn.putheader("Accept-Encoding", "identity")
        conn.putheader("Connection", "close")
        conn.endheaders()
        resp = conn.getresponse()
        body = resp.read(65536)
        rtt = (time.perf_counter() - t0) * 1000.0
        m = _TITLE.search(body) or _H1.search(body)
        detail = m.group(1).decode("utf-8", "replace") if m else (resp.reason or "")
        detail = re.sub(r"\s+", " ", _TAGS.sub("", detail)).strip()[:100]
        return {"ok": resp.status < 400, "rtt": round(rtt, 2), "connect": round(t_conn, 2), "code": resp.status,
                "detail": detail, "server": (resp.getheader("Server") or "")[:40], "bytes": len(body), "src": src}
    except OSError as e:
        return {"ok": False, "err": _oserr(e), "stage": stage, "src": src or _route_src(dst)}
    except http.client.HTTPException as e:
        return {"ok": False, "err": "http-error: %s" % type(e).__name__, "stage": stage, "src": src}
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass


# ----------------------------------------------------------------------------- jobs
class Job:
    def __init__(self, agent, spec):
        self.agent = agent
        self.id = re.sub(r"[^A-Za-z0-9_.-]", "", str(spec.get("id") or "%012x" % random.getrandbits(48)))[:40]
        self.type = spec.get("type", "ping")
        if self.type not in ("ping", "tcp", "http"):
            raise ValueError("type must be ping, tcp or http")
        self.url = str(spec.get("url") or "")
        if self.type == "http":
            u = urllib.parse.urlsplit(self.url)
            if u.scheme not in ("http", "https") or not u.hostname:
                raise ValueError("http jobs need an http:// or https:// url")
            self.host = u.hostname
            self.port = u.port or (443 if u.scheme == "https" else 80)
        else:
            self.host = str(spec.get("target") or "").strip()
            self.port = int(spec.get("port") or 0)
            if self.type == "tcp" and not 0 < self.port < 65536:
                raise ValueError("tcp jobs need a port")
        if not self.host:
            raise ValueError("target missing")
        conf = agent.conf
        self.interval = max(float(spec.get("interval", 1.0)), float(conf["min_interval"]))
        self.duration = max(1.0, min(float(spec.get("duration", 120)), float(conf["max_duration"])))
        self.timeout = min(max(float(spec.get("timeout", 1.5 if self.type == "ping" else 4.0)), 0.2), 10.0)
        self.size = min(max(int(spec.get("size", 56)), 8), 1400)
        self.verify = bool(spec.get("verify", True))
        self.method = "HEAD" if spec.get("method") == "HEAD" else "GET"
        self.dst = agent.resolve_checked(self.host, self.port)
        self.resolved_at = time.monotonic()
        self.results = collections.deque(maxlen=4000)
        self.seq = 0
        self.state = "running"
        self.created = time.time()
        self.ended = None
        self.stop_evt = threading.Event()
        self.cond = threading.Condition()

    def info(self):
        return {"id": self.id, "type": self.type, "target": self.host, "url": self.url, "port": self.port,
                "dst": self.dst, "interval": self.interval, "duration": self.duration, "state": self.state,
                "seq": self.seq, "created": self.created, "ended": self.ended}

    def _probe(self):
        if time.monotonic() - self.resolved_at > 60:
            try:
                self.dst = self.agent.resolve_checked(self.host, self.port)
            except (OSError, PermissionError):
                pass
            self.resolved_at = time.monotonic()
        if self.type == "ping":
            return probe_ping(self.dst, self.timeout, self.size, self.seq)
        if self.type == "tcp":
            return probe_tcp(self.dst, self.port, self.timeout)
        return probe_http(self.url, self.dst, self.timeout, self.method, self.verify)

    def run(self):
        start = time.monotonic()
        next_t = start
        while not self.stop_evt.is_set() and time.monotonic() - start < self.duration:
            self.seq += 1
            t = time.time()
            try:
                r = self._probe()
            except Exception as e:  # never let one probe kill the job
                r = {"ok": False, "err": "error: %s" % e}
            r["seq"] = self.seq
            r["t"] = round(t, 3)
            r["dst"] = self.dst
            with self.cond:
                self.results.append(r)
                self.cond.notify_all()
            next_t += self.interval
            delay = next_t - time.monotonic()
            if delay < 0:
                next_t = time.monotonic()
                delay = 0
            if self.stop_evt.wait(delay):
                break
        self.state = "stopped" if self.stop_evt.is_set() else "done"
        self.ended = time.time()
        with self.cond:
            self.cond.notify_all()

    def collect(self, after, wait):
        with self.cond:
            newest = self.results[-1]["seq"] if self.results else 0
            if wait > 0 and self.state == "running" and newest <= after:
                self.cond.wait(timeout=wait)
            res = [r for r in self.results if r["seq"] > after]
        return {"id": self.id, "state": self.state, "seq": self.seq, "dst": self.dst, "results": res}

    def stop(self):
        self.stop_evt.set()


class Auth:
    def __init__(self, key_hex):
        self.key = bytes.fromhex(key_hex)
        self.seen = {}
        self.lock = threading.Lock()
        self.pruned = 0.0

    def check(self, header, method, path, body):
        try:
            ts_s, nonce, sig = header.split(".", 2)
            ts = int(ts_s)
        except (ValueError, AttributeError):
            return False
        now = time.time()
        if abs(now - ts) > 120 or not 8 <= len(nonce) <= 64:
            return False
        msg = "%d.%s.%s.%s.%s" % (ts, nonce, method, path, hashlib.sha256(body).hexdigest())
        good = hmac.new(self.key, msg.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(good, sig):
            return False
        with self.lock:
            if now - self.pruned > 10:
                self.seen = {n: t for n, t in self.seen.items() if now - t < 300}
                self.pruned = now
            if nonce in self.seen:
                return False
            self.seen[nonce] = now
        return True


class Agent:
    def __init__(self, conf):
        self.conf = conf
        self.auth = Auth(conf["key"])
        self.nets = [ipaddress.ip_network(c, strict=False) for c in conf["allow_cidrs"]]
        self.hosts = {h.lower() for h in conf["allow_hosts"]}
        self.jobs = {}
        self.lock = threading.Lock()
        threading.Thread(target=self._janitor, daemon=True).start()

    def ip_allowed(self, ip):
        a = ipaddress.ip_address(ip)
        return ip in self.hosts or any(a in n for n in self.nets)

    def resolve_checked(self, host, port):
        try:
            ipaddress.ip_address(host)
            if not self.ip_allowed(host):
                raise PermissionError("target %s is not in this agent's allow list" % host)
            return host
        except ValueError:
            pass
        if host.lower() not in self.hosts:
            raise PermissionError("host %s is not in this agent's allow list" % host)
        infos = socket.getaddrinfo(host, port or 80, socket.AF_INET, socket.SOCK_STREAM)
        if not infos:
            raise OSError("cannot resolve %s" % host)
        return infos[0][4][0]

    def start(self, spec):
        with self.lock:
            running = sum(1 for j in self.jobs.values() if j.state == "running")
            if running >= int(self.conf["max_jobs"]):
                raise RuntimeError("too many running jobs (%d)" % running)
            job = Job(self, spec)
            old = self.jobs.get(job.id)
            if old and old.state == "running":
                raise ValueError("job %s already running" % job.id)
            self.jobs[job.id] = job
        threading.Thread(target=job.run, daemon=True, name="job-" + job.id).start()
        log("job %s started: %s %s every %.1fs for %ds" % (job.id, job.type, job.url or "%s:%s" % (job.dst, job.port),
                                                          job.interval, job.duration))
        return job

    def health(self):
        addrs = sorted({a for a in (_route_src("10.0.0.1"), _route_src("172.16.0.1"), _route_src("1.1.1.1")) if a})
        return {"name": self.conf["name"], "version": VERSION, "os": platform.platform(terse=True),
                "host": socket.gethostname(), "addrs": addrs, "time": time.time(), "icmp": _ICMP_MODE or
                ("icmpapi" if IS_WINDOWS else "unknown"),
                "jobs": sum(1 for j in self.jobs.values() if j.state == "running")}

    def _janitor(self):
        while True:
            time.sleep(30)
            now = time.time()
            with self.lock:
                for jid in [j.id for j in self.jobs.values() if j.ended and now - j.ended > 900]:
                    del self.jobs[jid]


# ----------------------------------------------------------------------------- http api
class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "LZ-TrafficAgent/" + VERSION
    sys_version = ""
    agent = None

    def log_message(self, fmt, *args):
        pass

    def _reply(self, code, obj):
        body = json.dumps(obj, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _handle(self):
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 65536:
                raise ValueError
            body = self.rfile.read(n) if n else b""
        except ValueError:
            self.close_connection = True
            return self._reply(400, {"error": "bad request body"})
        if not self.agent.auth.check(self.headers.get("X-TV-Auth", ""), self.command, self.path, body):
            return self._reply(401, {"error": "unauthorized"})
        u = urllib.parse.urlsplit(self.path)
        parts = [p for p in u.path.split("/") if p]
        q = urllib.parse.parse_qs(u.query)
        try:
            if self.command == "GET" and parts == ["v1", "health"]:
                return self._reply(200, self.agent.health())
            if parts[:2] == ["v1", "jobs"]:
                if len(parts) == 2 and self.command == "POST":
                    job = self.agent.start(json.loads(body or b"{}"))
                    return self._reply(201, job.info())
                if len(parts) == 2 and self.command == "GET":
                    return self._reply(200, {"jobs": [j.info() for j in list(self.agent.jobs.values())]})
                if len(parts) == 3:
                    job = self.agent.jobs.get(parts[2])
                    if job is None:
                        return self._reply(404, {"error": "no such job"})
                    if self.command == "GET":
                        after = int(q.get("after", ["0"])[0])
                        wait = min(max(float(q.get("wait", ["0"])[0]), 0.0), 10.0)
                        return self._reply(200, job.collect(after, wait))
                    if self.command == "DELETE":
                        job.stop()
                        return self._reply(200, job.info())
            return self._reply(404, {"error": "not found"})
        except PermissionError as e:
            return self._reply(403, {"error": str(e)})
        except RuntimeError as e:
            return self._reply(429, {"error": str(e)})
        except (ValueError, KeyError, TypeError) as e:
            return self._reply(400, {"error": str(e)})
        except OSError as e:
            return self._reply(502, {"error": "resolve/socket error: %s" % e})
        except Exception as e:
            log("internal error: %r" % e)
            return self._reply(500, {"error": "internal error"})

    do_GET = do_POST = do_DELETE = _handle


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = not IS_WINDOWS


def main():
    global LOG_FILE
    ap = argparse.ArgumentParser(description="LZ traffic agent")
    ap.add_argument("--config", required=True)
    args = ap.parse_args()
    with open(args.config, encoding="utf-8-sig") as f:
        conf = dict(DEFAULTS, **json.load(f))
    LOG_FILE = conf.get("log_file") or None
    if len(conf.get("key", "")) < 32:
        sys.exit("key missing or too short in %s" % args.config)
    Handler.agent = Agent(conf)
    srv = Server((conf["listen"], int(conf["port"])), Handler)
    log("LZ traffic agent %s (%s) listening on %s:%s" % (VERSION, conf["name"], conf["listen"], conf["port"]))
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
