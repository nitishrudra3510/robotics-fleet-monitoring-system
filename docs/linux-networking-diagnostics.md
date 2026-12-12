# Linux and Networking Diagnostics

This guide is for a beginner Robotics Support Specialist. It separates what a command proves from what it does not prove and provides Windows alternatives for this project.

## Linux process and service inspection

| Command | It proves | It does not prove |
|---|---|---|
| `top` | Current CPU/process activity | The command does not identify application correctness or a network service |
| `ps aux` | Processes and command lines currently running | It does not prove an application is responsive |
| `systemctl status fastapi` | Systemd unit state and recent service log excerpt | It does not prove every endpoint works or a dependency is healthy |
| `systemctl status mosquitto` | Mosquitto unit state | It does not prove the broker listener or client authentication works |
| `journalctl -u fastapi -n 200 --no-pager` | Recent service logs | It does not capture earlier logs after rotation, and application logging may differ |

Use `systemctl status` and logs before any restart decision. Restarting is a state-changing action and requires authorization.

## CPU, memory, disk, and uptime

- `uptime`: load and elapsed runtime; does not prove saturation.
- `free -h`: memory availability and cache; does not prove application memory health alone.
- `df -h`: filesystem capacity; may miss inode exhaustion.
- `df -i`: inode usage, useful for SQLite/log failures.
- `dmesg --time --level=err,warn` (if authorized): kernel hardware or storage warnings; do not use on systems you cannot access.

## Network interfaces and routes

- `ip addr`: interface addresses and link state.
- `ip route`: route selection and default gateway.
- `nmcli device status`: NetworkManager device state where available.
- `ip -s link`: interface counters that can reveal errors or drops.

These commands prove local interface/route configuration, not end-to-end broker/API reachability.

## Reachability and DNS

- `ping 127.0.0.1`: local TCP/IP stack is responding to loopback.
- `ping <broker-host>`: remote IP reachability, subject to ICMP filtering.
- `nslookup <broker-hostname>`: resolves the name on the configured resolver.
- `getent hosts <broker-hostname>`: alternative resolver check on Linux.

Ping failure does not prove MQTT or HTTP is failing. Ping success does not prove an application listener is healthy.

## Routes and paths

- `traceroute <host>` or `tracepath <host>`: observes hops and routing; may be blocked.
- `mtr <host>`: repeated route/loss observations if authorized and installed.

Do not interpret a missing hop as proof of packet loss if ICMP or telemetry filtering is in use.

## Listening ports and connections

- `ss -tulpn`: listening ports, protocols, and process ownership.
- `ss -tnp`: TCP connections and process ownership.
- `lsof -iTCP:8000 -sTCP:LISTEN`: which process owns port 8000, if installed.
- `lsof -iTCP:1883 -sTCP:LISTEN`: which process owns the MQTT listener.

No listener on port 8000 can explain a REST outage. An occupied port can explain a server startup conflict. Neither proves the application endpoint is valid.

## Backend API checks

```bash
curl -i http://127.0.0.1:8000/health
curl -s http://127.0.0.1:8000/api/robots | jq
curl -s http://127.0.0.1:8000/api/fleet/summary | jq
curl -s http://127.0.0.1:8000/api/mqtt/status | jq
curl -s http://127.0.0.1:8000/api/plc/status | jq
curl -s http://127.0.0.1:8000/api/plc/conveyor | jq
```

`curl /health` proves HTTP and backend process availability. It does not prove MQTT or PLC/robot telemetry correctness. `/api/mqtt/status` must be checked separately.

## MQTT TCP and broker checks

```bash
nc -vz 127.0.0.1 1883
```

`nc` proves only that a TCP connection reached the port. MQTT authentication and subscriptions are not tested. Broker and client logs provide more evidence.

For the Docker Compose Mosquitto service:

```bash
docker compose ps
docker compose logs --tail=200 mosquitto
```

The compose configuration uses loopback port 1883 for local development. The log commands do not alter state. Do not expose broker credentials in shell history or documentation.

## Log inspection

```bash
journalctl -u fastapi --since "2026-12-12 10:30" --until "2026-12-12 11:10"
tail -n 200 /var/log/<application-log>
curl -G --data-urlencode "robot_id=AMR-07" --data-urlencode "limit=50" \
  http://127.0.0.1:8000/api/logs
```

For this project, the SQLite-backed `/api/logs` and alert/incident APIs are more direct than assuming application logs contain every event.

## Supplied robot log examples

These commands inspect a host's application log. They do not prove that this simulated project accessed a physical robot or customer host.

```bash
tail -n 50 /var/log/robot.log
tail -f /var/log/robot.log
```

`tail -n 50` captures the latest 50 lines for a timestamped snapshot; `tail -f` follows new lines until interrupted. Both require permission and do not validate what an application log field means.

Additional checks:

```bash
ip addr
df -h
ping -c 4 <host-or-address>
nc -zv <mqtt-broker-host> 1883
traceroute <host>
ssh -o BatchMode=yes -o ConnectTimeout=10 <support-user>@<robot-or-fleet-host>
```

PowerShell equivalents:

```powershell
Get-NetIPAddress
Get-PSDrive C
Test-Connection -Count 4 <host-or-address>
Test-NetConnection <mqtt-broker-host> -Port 1883
tracert <host>
ssh <support-user>@<robot-or-fleet-host>
```

## SSH and firewall interpretation

- A TCP 22 refusal can indicate no SSH listener, network filtering, or a firewall policy.
- Authentication failure proves the route and listener may work but the account/key or credentials do not.
- Timeouts are not proof that SSH is the root cause; test DNS, route, host reachability, and local/remote firewall policy separately.
- Obtain authorization before opening ports or changing firewall rules. Never include private keys or passwords in logs or customer evidence.

## Windows PowerShell equivalents

| PowerShell command | Equivalent check |
|---|---|
| `Get-Process` | Running processes |
| `Get-Counter '\Processor(_Total)\% Processor Time'` | CPU sample |
| `Get-CimInstance Win32_OperatingSystem` | Memory and uptime-related system data |
| `Get-PSDrive C` | Drive free space |
| `(Get-Date) - (gcim Win32_OperatingSystem).LastBootUpTime` | Approximate uptime |
| `Get-NetIPAddress` | Interface addresses |
| `Get-NetRoute` | Route table |
| `Test-NetConnection 127.0.0.1 -Port 8000` | Backend TCP listener |
| `Test-NetConnection 127.0.0.1 -Port 1883` | MQTT TCP listener |
| `Resolve-DnsName <host>` | DNS lookup |
| `Invoke-RestMethod http://127.0.0.1:8000/health` | Backend health |
| `Get-NetTCPConnection -State Listen -LocalPort 8000,1883` | Project listening ports |

Do not run `Stop-Process`, `Restart-Service`, `docker compose restart`, or `systemctl restart` merely because a service appears stale. Collect evidence and obtain authorization first.
