#!/usr/bin/env python3
"""CONNECT tunnel through the egress HTTP proxy (reads https_proxy from env).
Buffered bidirectional pump over raw fds; handles partial writes."""
import os, socket, sys, base64, select
from urllib.parse import urlparse

def main():
    host, port = sys.argv[1], int(sys.argv[2])
    proxy = os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
    u = urlparse(proxy)
    s = socket.create_connection((u.hostname, u.port or 3128), timeout=30)
    req = f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n"
    if u.username:
        auth = base64.b64encode(f"{u.username}:{u.password or ''}".encode()).decode()
        req += f"Proxy-Authorization: Basic {auth}\r\n"
    req += "Proxy-Connection: Keep-Alive\r\n\r\n"
    s.sendall(req.encode())
    resp = b""
    while b"\r\n\r\n" not in resp:
        chunk = s.recv(4096)
        if not chunk:
            break
        resp += chunk
    if b" 200 " not in resp.split(b"\r\n", 1)[0]:
        sys.stderr.write(f"proxy CONNECT failed: {resp[:200]!r}\n")
        sys.exit(1)
    to_stdout = bytearray(resp.split(b"\r\n\r\n", 1)[1])
    to_sock = bytearray()
    s.setblocking(False)
    os.set_blocking(0, False)
    os.set_blocking(1, False)
    stdin_open = True
    sock_open = True
    while sock_open or to_stdout:
        rlist = []
        if sock_open:
            rlist.append(s.fileno())
        if stdin_open and len(to_sock) < 1 << 20:
            rlist.append(0)
        wlist = []
        if to_sock:
            wlist.append(s.fileno())
        if to_stdout:
            wlist.append(1)
        if not rlist and not wlist:
            break
        r, w, _ = select.select(rlist, wlist, [], 60)
        for fd in r:
            if fd == 0:
                try:
                    data = os.read(0, 65536)
                except BlockingIOError:
                    data = None
                if data == b"":
                    stdin_open = False
                    if not to_sock:
                        try:
                            s.shutdown(socket.SHUT_WR)
                        except Exception:
                            pass
                elif data:
                    to_sock += data
            else:
                try:
                    data = s.recv(65536)
                except BlockingIOError:
                    data = None
                if data == b"":
                    sock_open = False
                elif data:
                    to_stdout += data
        for fd in w:
            if fd == 1 and to_stdout:
                try:
                    n = os.write(1, to_stdout)
                    del to_stdout[:n]
                except BlockingIOError:
                    pass
            elif fd == s.fileno() and to_sock:
                try:
                    n = s.send(to_sock)
                    del to_sock[:n]
                    if not to_sock and not stdin_open:
                        try:
                            s.shutdown(socket.SHUT_WR)
                        except Exception:
                            pass
                except BlockingIOError:
                    pass

if __name__ == "__main__":
    main()
