#!/usr/bin/env python3
"""Local TCP port that tunnels to HOST:PORT through the session's HTTPS egress proxy (HTTP CONNECT).

KiwiSDR clients open a plain TCP socket (ws://host:8073) and cannot use a proxy; in this environment only the
egress proxy reaches the internet, and it tunnels CONNECT.  Point the client at 127.0.0.1:LOCAL_PORT instead.

    python3 examples/dec05/m1-capture/connect_shim.py LOCAL_PORT HOST PORT

The first HTTP request's Host header is rewritten to HOST:PORT: the egress proxy checks that the Host header of a
tunnelled request names the host it allowed (a client that says "Host: 127.0.0.1:LOCAL_PORT" gets a 403), and the
real destination is exactly what the proxy is meant to see.  The egress proxy also adds a "Connection: close" line to
the 101 response of a websocket upgrade, after the receiver's own "Connection: Upgrade"; a strict websocket client
(kiwiclient) rejects two Connection headers, so that one added line is dropped from the first response.  Same host,
same port, nothing else is touched.  Listens on 127.0.0.1 only.  One upstream CONNECT per
accepted connection; nothing is logged but failures.
"""
import os
import re
import socket
import sys
import threading
from urllib.parse import urlsplit


def proxy():
    u = urlsplit(os.environ.get('HTTPS_PROXY') or os.environ['https_proxy'])
    return u.hostname, u.port


def pump(src, dst):
    try:
        while True:
            data = src.recv(65536)
            if not data:
                break
            dst.sendall(data)
    except OSError:
        pass
    finally:
        for s in (src, dst):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def first_request(client, up, host, port):
    """Forward the client's first HTTP header block with a truthful Host header, then return."""
    buf = b''
    while b'\r\n\r\n' not in buf and len(buf) < 65536:
        chunk = client.recv(65536)
        if not chunk:
            break
        buf += chunk
    head, sep, rest = buf.partition(b'\r\n\r\n')
    head = re.sub(rb'(?im)^Host:[^\r\n]*', f'Host: {host}:{port}'.encode(), head, count=1)
    up.sendall(head + sep + rest)


def first_response(up, client):
    """Forward the upstream's first HTTP header block; for a 101, drop an added 'Connection: close' line."""
    buf = b''
    while b'\r\n\r\n' not in buf and len(buf) < 65536:
        chunk = up.recv(65536)
        if not chunk:
            break
        buf += chunk
    head, sep, rest = buf.partition(b'\r\n\r\n')
    if head.startswith(b'HTTP/1.1 101'):
        head = re.sub(rb'(?im)^Connection:\s*close\r\n', b'', head + b'\r\n')[:-2]
    client.sendall(head + sep + rest)


def handle(client, host, port):
    try:
        up = socket.create_connection(proxy(), timeout=30)
        up.sendall(f'CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n\r\n'.encode())
        buf = b''
        while b'\r\n\r\n' not in buf:
            chunk = up.recv(4096)
            if not chunk:
                break
            buf += chunk
        if not buf.split(b' ', 2)[1:2] == [b'200']:
            print(f'shim: proxy refused {host}:{port}: {buf[:80]!r}', file=sys.stderr, flush=True)
            client.close()
            up.close()
            return
        rest = buf.split(b'\r\n\r\n', 1)[1]
        if rest:
            client.sendall(rest)
        up.settimeout(None)
        first_request(client, up, host, port)
        threading.Thread(target=pump, args=(client, up), daemon=True).start()
        first_response(up, client)
        pump(up, client)
    except OSError as e:
        print(f'shim: {e}', file=sys.stderr, flush=True)
        client.close()


def main():
    local, host, port = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(('127.0.0.1', local))
    srv.listen(8)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle, args=(c, host, port), daemon=True).start()


if __name__ == '__main__':
    main()
