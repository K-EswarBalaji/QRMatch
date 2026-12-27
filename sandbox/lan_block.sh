#!/bin/sh
# Give the safe box a network that reaches the internet but not the laptop or the home/college LAN.
# Run as root inside WSL. Safe to run again; WSL forgets iptables rules on restart, so the visitor runs it every time.
set -e
NET=saydo-visit SUBNET=172.30.99.0/24 BRIDGE=saydo0
docker network inspect $NET >/dev/null 2>&1 ||
  docker network create --subnet $SUBNET -o com.docker.network.bridge.name=$BRIDGE $NET >/dev/null
# private, link-local (cloud metadata) and carrier-grade NAT ranges; Docker's own DNS runs outside this path
for dst in 10.0.0.0/8 172.16.0.0/12 192.168.0.0/16 169.254.0.0/16 100.64.0.0/10; do
  iptables -C DOCKER-USER -s $SUBNET -d $dst -j DROP 2>/dev/null ||
    iptables -I DOCKER-USER -s $SUBNET -d $dst -j DROP
done
# the WSL machine itself (ports opened by other containers or services)
iptables -C INPUT -i $BRIDGE -j DROP 2>/dev/null || iptables -I INPUT -i $BRIDGE -j DROP
