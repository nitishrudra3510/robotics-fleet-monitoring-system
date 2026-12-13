# Render deployment guide

This guide prepares the existing React/Vite frontend and FastAPI backend for
Render. The root [`render.yaml`](../render.yaml) defines separate static-site
and Python web services; no services are created by this repository change.

## Service settings

| Service | Root directory | Build command | Start / publish setting |
| --- | --- | --- | --- |
| FastAPI web service | `backend` | `pip install -r requirements.txt` | `uvicorn app.main:app --host 0.0.0.0 --port $PORT` |
| Static frontend | `frontend` | `npm ci && npm run build` | Publish `dist`; rewrite `/*` to `/index.html` |

The backend health check is `GET /health`. The backend service uses a
single-instance `0.5c-512mb` plan and a 1 GB persistent disk mounted at
`/var/data`. Render's service port is supplied through `PORT`; do not set a
fixed production port.

## Environment variables

Set these in Render; do not put production URLs or credentials in `.env`
files or source control.

### Backend

| Variable | Value |
| --- | --- |
| `ROBOTICS_DATABASE_URL` | `sqlite:////var/data/robotics_fleet.db` |
| `ROBOTICS_SIMULATION_INTERVAL_SECONDS` | `5` |
| `MQTT_ENABLED` | `false` |
| `CORS_ALLOWED_ORIGINS` | The exact frontend origin, e.g. `https://<your-static-site>.onrender.com` |

### Frontend

| Variable | Value |
| --- | --- |
| `VITE_API_BASE_URL` | The backend origin, e.g. `https://<your-api-service>.onrender.com` |

`CORS_ALLOWED_ORIGINS` and `VITE_API_BASE_URL` are marked `sync: false` in
the Blueprint so the actual service URLs are supplied in Render rather than
invented here. `VITE_API_BASE_URL` is a build-time setting: redeploy the
static site after changing it. The production frontend no longer falls back
to a localhost API URL.

## Deployment sequence

1. Push the reviewed project and `render.yaml` to the Git branch Render will
   use, then create a Blueprint from that repository.
2. Create the backend service with the settings above and wait for
   `GET /health` to pass.
3. Create the static site and set `VITE_API_BASE_URL` to the backend's actual
   HTTPS origin. Confirm that the frontend build uses this value.
4. Set backend `CORS_ALLOWED_ORIGINS` to the static site's exact HTTPS origin,
   with no trailing slash, then redeploy the backend.
5. Verify the browser can load dashboard data and that `/api/mqtt/status`
   reports MQTT disconnected while `MQTT_ENABLED=false`.
6. Initialize the simulated fleet once with `POST /api/fleet/initialize` if
   the dashboard has no robots. The deployed database is separate from the
   local development database; no local records are copied automatically.

## Persistence, MQTT, and hardware limitations

Render's ordinary service filesystem is ephemeral. The Blueprint attaches a
persistent disk and points the existing SQLite configuration at it, so
database files under `/var/data` survive service restarts and deploys. This
requires a paid web-service plan. SQLite on one persistent disk is appropriate
only for this small, single-instance simulation; a disk is mounted by one
instance, prevents horizontal scaling, and causes a short interruption during
deploys. For a multi-instance or operational production system, use managed
PostgreSQL instead, after adding and testing a PostgreSQL driver and planning a
non-destructive data migration. Neither database option copies the local
SQLite file by itself.

MQTT is disabled by default, and the Mosquitto service in `docker-compose.yml`
is for local development only. The simulated fleet, PLC, conveyor, and
warehouse do not require a separate broker. Enabling MQTT on Render requires
a separately hosted, network-accessible broker; the current integration has
username/password settings but no TLS configuration, so do not expose it over
an untrusted network as-is.

All robots, PLC/conveyor behavior, warehouse conditions, and MQTT telemetry
remain software simulations. This deployment does not connect to physical
robots, a PLC, or a customer network.

## Production security blocker

The current API has no authentication or authorization, while exposing
write-capable robot, alert, simulation, troubleshooting, and PLC routes. CORS
is a browser policy, not API access control. Therefore this configuration is
for deployment preparation or a controlled simulation demo only; **do not
use it for a public production system or connect it to real equipment** until
authentication, authorization, and an operational security review are added.
