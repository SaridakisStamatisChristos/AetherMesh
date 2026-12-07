"""Python runtime network guard; browser subprocess traffic is separately intercepted."""
import ipaddress
import socket
import os
import pytest

@pytest.fixture(autouse=True)
def local_network_only(monkeypatch):
    if os.environ.get("AETHER_REQUIRE_OFFLINE")!="1":return
    connect=socket.socket.connect
    connect_ex=socket.socket.connect_ex
    getaddrinfo=socket.getaddrinfo
    def allowed(host):
        if host is None or host=="localhost":return
        try:ok=ipaddress.ip_address(host).is_loopback
        except ValueError:ok=False
        if not ok:raise OSError("qualification prohibits non-loopback network: "+str(host))
    def guarded(fn):
        def call(sock,address):
            if sock.family in (socket.AF_INET,socket.AF_INET6):allowed(address[0])
            return fn(sock,address)
        return call
    def resolve(host,*a,**k):
        allowed(host);return getaddrinfo(host,*a,**k)
    monkeypatch.setattr(socket.socket,"connect",guarded(connect))
    monkeypatch.setattr(socket.socket,"connect_ex",guarded(connect_ex))
    monkeypatch.setattr(socket,"getaddrinfo",resolve)
