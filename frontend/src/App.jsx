import { useEffect, useState } from 'react';
import ActivityPanel from './components/dashboard/ActivityPanel.jsx';
import LogMonitoringPanel from './components/dashboard/LogMonitoringPanel.jsx';
import OverviewCard from './components/dashboard/OverviewCard.jsx';
import PLCPanel from './components/dashboard/PLCPanel.jsx';
import RobotTable from './components/dashboard/RobotTable.jsx';
import TroubleshootingPanel from './components/dashboard/TroubleshootingPanel.jsx';
import Header from './components/layout/Header.jsx';
import useDashboardData from './hooks/useDashboardData.js';
import { api } from './services/api.js';

const technology = [
  { name: 'React + Vite', area: 'Web interface', mark: 'UI' },
  { name: 'FastAPI', area: 'Service layer', mark: 'API' },
  { name: 'SQLite', area: 'Data store', mark: 'DB' },
  { name: 'MQTT · Mosquitto', area: 'Messaging', mark: 'MQ' },
];

function ArrowIcon() {
  return (
    <svg viewBox="0 0 16 16" fill="none" aria-hidden="true">
      <path d="M3 8h10m-4-4 4 4-4 4" />
    </svg>
  );
}

function displayCount(value) {
  return value == null ? '—' : String(value).padStart(2, '0');
}

function ApiNotice({ error, source }) {
  if (!error) {
    return null;
  }
  return (
    <p className="inline-warning" role="status">
      {source}: {error}
    </p>
  );
}

function App() {
  const {
    data,
    errors,
    loading,
    refreshing,
    lastUpdated,
    refresh,
    updateData,
  } = useDashboardData();
  const [actionState, setActionState] = useState({
    busy: null,
    error: null,
    success: null,
  });
  const [authState, setAuthState] = useState({
    checking: true,
    enabled: false,
    authenticated: false,
    username: null,
  });
  const [loginState, setLoginState] = useState({
    username: '',
    password: '',
    busy: false,
    error: null,
  });

  useEffect(() => {
    let active = true;
    api.authMe()
      .then((status) => {
        if (active) {
          setAuthState({
            checking: false,
            enabled: status.enabled,
            authenticated: status.authenticated,
            username: status.username || null,
          });
        }
      })
      .catch(() => {
        if (active) {
          setAuthState({
            checking: false,
            enabled: false,
            authenticated: false,
            username: null,
          });
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const login = async (event) => {
    event.preventDefault();
    setLoginState((current) => ({ ...current, busy: true, error: null }));
    try {
      const status = await api.login(loginState.username, loginState.password);
      setAuthState({
        checking: false,
        enabled: status.enabled,
        authenticated: status.authenticated,
        username: status.username || null,
      });
      setLoginState({ username: '', password: '', busy: false, error: null });
      await refresh(true);
    } catch (error) {
      setLoginState((current) => ({
        ...current,
        password: '',
        busy: false,
        error: error.message || 'Login failed.',
      }));
    }
  };

  const logout = async () => {
    try {
      await api.logout();
      setAuthState((current) => ({
        ...current,
        authenticated: false,
        username: null,
      }));
    } catch (error) {
      setActionState((current) => ({
        ...current,
        error: error.message || 'Logout failed.',
      }));
    }
  };

  const runPLCAction = async (action, request, responseKey, successMessage) => {
    if (authState.enabled && !authState.authenticated) {
      setActionState({
        busy: null,
        error: 'Sign in to use protected PLC controls.',
        success: null,
      });
      return;
    }
    setActionState({ busy: action, error: null, success: null });
    try {
      const response = await request();
      updateData({ [responseKey]: response });
      await refresh(true);
      setActionState({ busy: null, error: null, success: successMessage });
    } catch (error) {
      setActionState({
        busy: null,
        error: error.message || 'The PLC command could not be completed.',
        success: null,
      });
      void refresh(true);
    }
  };

  const summary = data.fleetSummary;
  const robots = data.robots;
  const activeCount = robots
    ? robots.filter((robot) => robot.status === 'moving' || robot.status === 'online').length
    : null;
  const equipmentDetails = data.equipment
    ? data.equipment.length
      ? data.equipment.slice(0, 3).map((item) => item.equipment_code).join(' · ')
      : 'No equipment registered'
    : 'Waiting for equipment API';

  const fleetCards = [
    {
      label: 'Total robots',
      value: summary?.total_robots ?? (loading ? '…' : '—'),
      detail: 'Fleet API',
      icon: 'FLT',
    },
    {
      label: 'Autonomous mobile robots',
      value: summary?.amr_count == null ? (loading ? '…' : '—') : displayCount(summary.amr_count),
      detail: 'AMR fleet',
      icon: 'AMR',
    },
    {
      label: 'Automated guided vehicles',
      value: summary?.agv_count == null ? (loading ? '…' : '—') : displayCount(summary.agv_count),
      detail: 'AGV fleet',
      icon: 'AGV',
    },
    {
      label: 'Active robots',
      value: activeCount ?? (loading ? '…' : '—'),
      detail: 'Moving or online',
      icon: 'ACT',
    },
    {
      label: 'Idle robots',
      value: summary?.idle_count ?? (loading ? '…' : '—'),
      detail: 'Awaiting a task',
      icon: 'IDL',
    },
    {
      label: 'Offline / error',
      value: summary
        ? summary.offline_count + summary.error_count
        : (loading ? '…' : '—'),
      detail: 'Not available for tasks',
      icon: 'FLT',
    },
    {
      label: 'Average battery',
      value: summary ? `${Number(summary.average_battery_level).toFixed(1)}%` : (loading ? '…' : '—'),
      detail: 'Fleet average',
      icon: 'BAT',
    },
    {
      label: 'Registered equipment',
      value: data.equipment ? data.equipment.length : (loading ? '…' : '—'),
      detail: equipmentDetails,
      icon: 'EQP',
    },
  ];

  return (
    <div className="app-shell" id="overview">
      <Header
        health={data.health}
        healthError={errors.health}
        mqttStatus={data.mqttStatus}
        mqttError={errors.mqttStatus}
      />

      {authState.enabled && (
        <section className="auth-strip page-width" aria-label="Dashboard authentication">
          {authState.checking ? (
            <span>Checking sign-in status…</span>
          ) : authState.authenticated ? (
            <>
              <span>Signed in as <strong>{authState.username}</strong></span>
              <button className="control-button" type="button" onClick={() => void logout()}>
                Logout
              </button>
            </>
          ) : (
            <form className="login-form" onSubmit={login}>
              <label>
                Username
                <input
                  value={loginState.username}
                  onChange={(event) => setLoginState((current) => ({
                    ...current,
                    username: event.target.value,
                  }))}
                  autoComplete="username"
                  required
                />
              </label>
              <label>
                Password
                <input
                  type="password"
                  value={loginState.password}
                  onChange={(event) => setLoginState((current) => ({
                    ...current,
                    password: event.target.value,
                  }))}
                  autoComplete="current-password"
                  required
                />
              </label>
              <button className="control-button control-button--primary" type="submit" disabled={loginState.busy}>
                {loginState.busy ? 'Signing in…' : 'Sign in'}
              </button>
              {loginState.error && <span className="inline-error" role="alert">{loginState.error}</span>}
            </form>
          )}
        </section>
      )}

      <main>
        <section className="hero page-width" aria-labelledby="hero-title">
          <div className="hero-copy">
            <p className="eyebrow"><span /> WAREHOUSE AUTOMATION PLATFORM</p>
            <h1 id="hero-title">
              One fleet.
              <br />
              <span>One clear view.</span>
            </h1>
            <p className="hero-description">
              A unified monitoring foundation for the mobile robots and
              connected systems moving your warehouse forward.
            </p>
            <p className="simulation-disclaimer" role="note">
              <strong>SIMULATION ONLY:</strong> Robots, PLC/conveyor behavior,
              warehouse conditions, and RSSI scenarios are software-modelled.
              MQTT status reports the backend broker connection; no physical
              devices or customer network are represented.
            </p>
            <a className="primary-link" href="#fleet">
              Explore the fleet <ArrowIcon />
            </a>
            <div className="hero-footnote">
              <span className="footnote-line" />
              <span>
                {data.health?.status === 'healthy'
                  ? `BACKEND ONLINE · ${lastUpdated ? `UPDATED ${lastUpdated.toLocaleTimeString()}` : 'LOADING LIVE DATA'}`
                  : 'SIMULATED OPERATIONAL DATA'}
              </span>
            </div>
          </div>

          <div className="hero-visual" aria-label="Illustration of connected warehouse robots">
            <div className="visual-grid" />
            <div className="visual-orbit orbit-outer" />
            <div className="visual-orbit orbit-inner" />
            <div className="visual-hub">
              <span className="hub-core">
                <svg viewBox="0 0 64 64" fill="none" aria-hidden="true">
                  <path d="M17 25h30v22H17zM23 18h18v7H23z" />
                  <path d="M23 32h4m10 0h4M24 39h16M22 47v5m20-5v5" />
                  <circle cx="21" cy="49" r="4" />
                  <circle cx="43" cy="49" r="4" />
                </svg>
              </span>
              <span className="hub-caption">FLEET<br />MANAGER</span>
            </div>
            <div className="visual-node node-amr">
              <span className="node-symbol">A</span>
              <span><strong>AMR FLEET</strong><small>{displayCount(summary?.amr_count)} UNITS</small></span>
            </div>
            <div className="visual-node node-agv">
              <span className="node-symbol">G</span>
              <span><strong>AGV FLEET</strong><small>{displayCount(summary?.agv_count)} UNITS</small></span>
            </div>
            <div className="visual-node node-plc">
              <span className="node-symbol">P</span>
              <span><strong>OMRON PLC</strong><small>{data.plcStatus?.health || 'STATUS PENDING'}</small></span>
            </div>
            <span className="visual-coordinate coordinate-top">SYSTEM / 01</span>
            <span className="visual-coordinate coordinate-bottom">SIMULATED WAREHOUSE NETWORK</span>
          </div>
        </section>

        <section className="fleet-section page-width" id="fleet" aria-labelledby="fleet-title">
          <div className="section-heading">
            <div>
              <p className="eyebrow">THE CONNECTED FLOOR</p>
              <h2 id="fleet-title">Warehouse at a glance</h2>
            </div>
            <div className="refresh-controls">
              <p className="section-aside">
                {lastUpdated
                  ? `Last successful refresh ${lastUpdated.toLocaleTimeString()}`
                  : 'Waiting for the backend'}
              </p>
              <button
                className="refresh-button"
                type="button"
                disabled={refreshing}
                onClick={() => void refresh(true)}
                aria-label="Refresh dashboard data"
              >
                {refreshing ? 'Refreshing…' : 'Refresh'}
              </button>
            </div>
          </div>

          {errors.dashboard && <ApiNotice error={errors.dashboard} source="Dashboard" />}
          <ApiNotice error={errors.health} source="Backend health" />
          <ApiNotice error={errors.fleetSummary} source="Fleet summary" />
          <div className="overview-grid">
            {fleetCards.map((item) => (
              <OverviewCard key={item.label} {...item} />
            ))}
          </div>

          <div className="equipment-strip" aria-label="Registered equipment">
            <span className="strip-label">REGISTERED EQUIPMENT</span>
            {data.equipment === undefined && loading ? (
              <span className="equipment-empty">Loading equipment…</span>
            ) : data.equipment === undefined ? (
              <span className="equipment-empty">{errors.equipment || 'Equipment data unavailable'}</span>
            ) : data.equipment.length === 0 ? (
              <span className="equipment-empty">No equipment registered in the backend.</span>
            ) : (
              data.equipment.map((item) => (
                <span className="equipment-item" key={item.id}>
                  <i className={`equipment-dot equipment-dot--${item.status === 'online' ? 'online' : 'other'}`} />
                  {item.equipment_code} · {item.equipment_type} · {item.status}
                  {item.location ? ` · ${item.location}` : ''}
                </span>
              ))
            )}
          </div>
          {data.equipment && errors.equipment && <ApiNotice error={errors.equipment} source="Equipment refresh" />}

          <div className="panel robot-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">ROBOT INVENTORY · SOFTWARE SIMULATION</p>
                <h2>Fleet status</h2>
              </div>
              <span className="panel-count">{robots ? `${robots.length} robots` : '— robots'}</span>
            </div>
            <RobotTable robots={robots} loading={loading} error={errors.robots} />
          </div>
        </section>

        <section className="operations-section page-width" id="operations" aria-label="Warehouse operations">
          <PLCPanel
            plc={data.plcStatus}
            conveyor={data.conveyor}
            faults={data.plcFaults}
            robots={data.robots}
            errors={errors}
            loading={loading}
            busyAction={actionState.busy}
            actionError={actionState.error}
            actionSuccess={actionState.success}
            authEnabled={authState.enabled}
            authenticated={authState.authenticated}
            onModeChange={(mode) => void runPLCAction(
              'mode',
              () => api.setPlcMode(mode),
              'plcStatus',
              `PLC mode confirmed as ${mode}.`,
            )}
            onStart={() => void runPLCAction(
              'start',
              api.startConveyor,
              'conveyor',
              'Conveyor start confirmed by the backend.',
            )}
            onStop={() => void runPLCAction(
              'stop',
              api.stopConveyor,
              'conveyor',
              'Conveyor stop confirmed by the backend.',
            )}
            onEmergencyStop={() => void runPLCAction(
              'emergency-stop',
              () => api.setEmergencyStop(true),
              'plcStatus',
              'Emergency stop activation confirmed by the backend.',
            )}
            onReleaseEmergencyStop={() => void runPLCAction(
              'release-estop',
              () => api.setEmergencyStop(false),
              'plcStatus',
              'Emergency stop release confirmed. Reset and explicit restart may still be required.',
            )}
            onReset={() => void runPLCAction(
              'reset',
              api.resetPLC,
              'plcStatus',
              'PLC reset acknowledged. The conveyor remains stopped until explicitly started.',
            )}
          />

          <ActivityPanel
            alerts={data.alerts}
            faults={data.plcFaults}
            transfers={data.transfers}
            errors={errors}
            loading={loading}
          />
        </section>

        <TroubleshootingPanel
          robots={data.robots}
          incidents={data.incidents}
          error={errors.incidents}
          loading={loading}
          authEnabled={authState.enabled}
          authenticated={authState.authenticated}
          onRefresh={() => refresh(true)}
        />
        <LogMonitoringPanel robots={data.robots} summary={data.logSummary} />

        <section className="technology-section" id="technology" aria-labelledby="technology-title">
          <div className="page-width technology-inner">
            <div className="technology-intro">
              <p className="eyebrow">BUILT TO WORK TOGETHER</p>
              <h2 id="technology-title">A modular technology stack.</h2>
              <p>Separate concerns. Clear interfaces. Ready to grow with your operation.</p>
            </div>
            <div className="technology-grid">
              {technology.map((item) => (
                <article className="technology-card" key={item.name}>
                  <span className="technology-mark">{item.mark}</span>
                  <div>
                    <h3>{item.name}</h3>
                    <p>{item.area}</p>
                  </div>
                  <ArrowIcon />
                </article>
              ))}
            </div>
          </div>
        </section>
      </main>

      <footer className="site-footer page-width">
        <a className="footer-brand" href="#overview">FLEET<span>OPS</span></a>
        <p>Robotics Fleet Monitoring &amp; Support System</p>
        <span className="footer-note">LIVE API · PLC SOFTWARE SIMULATION</span>
      </footer>
    </div>
  );
}

export default App;
