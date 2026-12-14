import { useState } from 'react';
import { api } from '../../services/api.js';
import { formatTimestamp, statusClass } from '../../utils/format.js';

function IncidentCard({ incident, busy, onInvestigate, onRecover }) {
  const [outcome, setOutcome] = useState('');
  const isPending = incident.status === 'recovery_pending';

  return (
    <article className="incident-card">
      <div className="record-title-row">
        <strong>{incident.scenario_code.replaceAll('_', ' ')}</strong>
        <span className={`robot-status status--${statusClass(incident.status)}`}>
          {incident.status.replaceAll('_', ' ')}
        </span>
      </div>
      <p className="incident-observation">
        <strong>Observed:</strong> {incident.robot_id || 'PLC'} · last known location {incident.location || '—'}
        {incident.current_robot_status && ` · last backend-reported status ${incident.current_robot_status}`}
        {incident.current_battery_level != null && ` · battery ${Number(incident.current_battery_level).toFixed(1)}%`}
        {incident.plc_fault_code && ` · fault ${incident.plc_fault_code}`}
      </p>
      {incident.details?.rssi_dbm != null && (
        <p className="incident-observation">
          <strong>Simulated weak-signal evidence:</strong> RSSI {Number(incident.details.rssi_dbm).toFixed(1)} dBm
          {incident.details.keepalive_seconds != null && ` · MQTT keepalive ${incident.details.keepalive_seconds}s`}
          . Broker and backend status are unchanged.
        </p>
      )}
      {incident.details?.localization_score != null && (
        <p className="incident-observation">
          <strong>Simulated localization evidence:</strong>{' '}
          score {Number(incident.details.localization_score).toFixed(2)} against
          {' '}threshold {Number(incident.details.localization_threshold).toFixed(2)};
          {' '}{Number(incident.details.lidar_beams_outside_map_percent).toFixed(0)}%
          {' '}of LiDAR beams are outside the map.
        </p>
      )}
      {isPending && (
        <p className="inline-warning" role="status">
          The PLC fault is cleared. Acknowledge the reset in the PLC panel, then confirm recovery here. Conveyor restart remains a separate explicit action.
        </p>
      )}
      {incident.investigation_outcome && (
        <p className="incident-outcome"><strong>Recorded outcome:</strong> {incident.investigation_outcome}</p>
      )}
      {incident.related_alerts.length > 0 && (
        <div className="incident-alerts">
          <h4>Linked operational alerts</h4>
          <ul>
            {incident.related_alerts.map((alert) => (
              <li key={alert.id}>
                <span className={`robot-status status--${statusClass(alert.status)}`}>
                  {alert.status}
                </span>
                <strong>{alert.category}</strong>
                <span>{alert.message}</span>
                <small>{formatTimestamp(alert.created_at)}</small>
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="incident-evidence">
        <h4>Latest relevant events</h4>
        {!incident.latest_events.length ? (
          <p className="panel-message">No related log events yet.</p>
        ) : (
          <ul>
            {incident.latest_events.map((event) => (
              <li key={event.id}>
                <span className={`robot-status status--${statusClass(event.severity)}`}>{event.severity}</span>
                <strong>{event.event_code}</strong>
                <span>{event.message}</span>
                <small>{formatTimestamp(event.timestamp)}</small>
              </li>
            ))}
          </ul>
        )}
      </div>
      <div className="suggested-checks">
        <h4>Suggested checks · not confirmed diagnoses</h4>
        <ul>{incident.suggested_checks.map((check) => <li key={check}>{check}</li>)}</ul>
      </div>
      {incident.status !== 'resolved' && (
        <div className="incident-actions">
          <form
            onSubmit={(event) => {
              event.preventDefault();
              if (outcome.trim()) onInvestigate(incident.id, outcome.trim());
            }}
          >
            <label>
              Investigation outcome
              <textarea
                value={outcome}
                onChange={(event) => setOutcome(event.target.value)}
                minLength={5}
                maxLength={2000}
                required
                placeholder="Record observed checks and results"
              />
            </label>
            <button type="submit" className="control-button" disabled={busy || outcome.trim().length < 5}>
              Record outcome
            </button>
          </form>
          <button
            type="button"
            className="control-button control-button--primary"
            disabled={busy}
            onClick={() => onRecover(incident.id)}
          >
            {isPending ? 'Confirm recovery after reset' : 'Confirm recovery'}
          </button>
        </div>
      )}
    </article>
  );
}

export default function TroubleshootingPanel({
  robots,
  incidents,
  error,
  loading,
  onRefresh,
  authEnabled,
  authenticated,
}) {
  const [selectedRobot, setSelectedRobot] = useState('AMR-07');
  const [batteryLevel, setBatteryLevel] = useState('18');
  const [threshold, setThreshold] = useState('20');
  const [rssiDbm, setRssiDbm] = useState('-79');
  const [keepaliveSeconds, setKeepaliveSeconds] = useState('60');
  const [action, setAction] = useState({ busy: false, error: null, success: null });
  const robot = robots?.find((item) => item.robot_code === selectedRobot);
  const activeIncidents = (incidents || []).filter((item) => item.status !== 'resolved');

  const runAction = async (operation, successMessage) => {
    if (authEnabled && !authenticated) {
      setAction({
        busy: false,
        error: 'Sign in to activate or recover troubleshooting scenarios.',
        success: null,
      });
      return;
    }
    setAction({ busy: true, error: null, success: null });
    try {
      const result = await operation();
      const message = result.status === 'recovery_pending'
        ? 'Fault cleared. PLC reset is still required; the conveyor remains stopped.'
        : successMessage;
      setAction({ busy: false, error: null, success: message });
      await onRefresh();
    } catch (requestError) {
      setAction({
        busy: false,
        error: requestError.message || 'Troubleshooting action failed.',
        success: null,
      });
      await onRefresh();
    }
  };

  const hasIncident = (scenario, robotId = null) => activeIncidents.some(
    (item) => item.scenario_code === scenario && (robotId === null || item.robot_id === robotId),
  );

  return (
    <section className="troubleshooting-section page-width" id="troubleshooting" aria-labelledby="troubleshooting-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">EVIDENCE-BASED SUPPORT</p>
          <h2 id="troubleshooting-title">Troubleshooting</h2>
        </div>
      </div>

      <div className="troubleshooting-grid">
        <article className="panel scenario-panel">
          <div className="panel-heading">
            <div>
              <h3>Controlled scenarios</h3>
              <span className="panel-count">Manual activation only</span>
            </div>
          </div>
          <p className="scenario-note">
            These controls create simulated events. RSSI and battery defaults are example inputs, not live readings; enter supplied log values when available. Communication scenarios do not change backend health or the shared MQTT broker.
          </p>
          <label className="scenario-field">
            Selected robot
            <select value={selectedRobot} onChange={(event) => setSelectedRobot(event.target.value)}>
              {(robots || []).map((item) => (
                <option key={item.id} value={item.robot_code}>{item.robot_code}</option>
              ))}
            </select>
          </label>
          {robot ? (
            <p className="robot-observation">
              <strong>Current observation:</strong> {robot.robot_code} · {robot.status} · {robot.current_location || 'location unavailable'} · battery {Number(robot.battery_level).toFixed(1)}%
            </p>
          ) : (
            <p className="panel-message">{loading ? 'Loading robot state…' : 'Selected robot data is unavailable.'}</p>
          )}
          <div className="scenario-buttons">
            <button
              type="button"
              className="control-button"
              disabled={(authEnabled && !authenticated) || action.busy || hasIncident('amr07_obstruction')}
              onClick={() => void runAction(
                api.activateObstruction,
                'AMR-07 obstruction scenario activated.',
              )}
            >
              Simulate AMR-07 obstruction
            </button>
            <button
              type="button"
              className="control-button"
              disabled={(authEnabled && !authenticated) || action.busy || hasIncident('amr07_localization')}
              onClick={() => void runAction(
                api.activateLocalization,
                'AMR-07 localization uncertainty scenario activated.',
              )}
            >
              Simulate AMR-07 localization loss
            </button>
            <button
              type="button"
              className="control-button"
              disabled={(authEnabled && !authenticated) || !robot || action.busy || hasIncident('communication_loss', selectedRobot)}
              onClick={() => void runAction(
                () => api.activateCommunicationLoss(
                  selectedRobot,
                  Number(rssiDbm),
                  Number(keepaliveSeconds),
                ),
                `Simulated communication loss for ${selectedRobot}.`,
              )}
            >
              Simulate communication loss
            </button>
          </div>
          <div className="scenario-battery" aria-label="Simulated communication evidence">
            <label>
              Simulated RSSI dBm
              <input
                type="number"
                min="-100"
                max="-30"
                step="1"
                value={rssiDbm}
                onChange={(event) => setRssiDbm(event.target.value)}
              />
            </label>
            <label>
              Simulated MQTT keepalive seconds
              <input
                type="number"
                min="1"
                max="3600"
                step="1"
                value={keepaliveSeconds}
                onChange={(event) => setKeepaliveSeconds(event.target.value)}
              />
            </label>
          </div>
          <div className="scenario-battery">
            <label>
              Simulated battery %
              <input
                type="number"
                min="0"
                max="100"
                step="0.1"
                value={batteryLevel}
                onChange={(event) => setBatteryLevel(event.target.value)}
              />
            </label>
            <label>
              Warning threshold %
              <input
                type="number"
                min="0.1"
                max="100"
                step="0.1"
                value={threshold}
                onChange={(event) => setThreshold(event.target.value)}
              />
            </label>
            <button
              type="button"
              className="control-button"
              disabled={(authEnabled && !authenticated) || !robot || action.busy || hasIncident('low_battery', selectedRobot)}
              onClick={() => void runAction(
                () => api.activateLowBattery(
                  selectedRobot,
                  Number(batteryLevel),
                  Number(threshold),
                ),
                `Low-battery scenario activated for ${selectedRobot}.`,
              )}
            >
              Simulate low battery
            </button>
          </div>
          <div className="scenario-buttons">
            <button
              type="button"
              className="control-button control-button--danger"
              disabled={(authEnabled && !authenticated) || action.busy || hasIncident('plc_sensor_fault')}
              onClick={() => void runAction(
                () => api.activatePlcFault('SENSOR_FAULT'),
                'PLC sensor fault activated. Existing conveyor interlocks remain in control.',
              )}
            >
              Simulate sensor fault
            </button>
            <button
              type="button"
              className="control-button control-button--danger"
              disabled={(authEnabled && !authenticated) || action.busy || hasIncident('plc_motor_fault')}
              onClick={() => void runAction(
                () => api.activatePlcFault('CONVEYOR_MOTOR_FAULT'),
                'PLC conveyor motor fault activated.',
              )}
            >
              Simulate conveyor motor fault
            </button>
          </div>
          {action.error && <p className="inline-error" role="alert">{action.error}</p>}
          {action.success && <p className="inline-success" role="status">{action.success}</p>}
        </article>

        <article className="panel incidents-panel">
          <div className="panel-heading">
            <div>
              <h3>Active incidents</h3>
              <span className="panel-count">{activeIncidents.length}</span>
            </div>
          </div>
          {error && <p className="inline-error" role="alert">{error}</p>}
          {loading && !incidents ? (
            <p className="panel-message" role="status">Loading incidents…</p>
          ) : activeIncidents.length === 0 ? (
            <p className="panel-message">No active troubleshooting incidents.</p>
          ) : (
            <div className="incident-list">
              {activeIncidents.map((incident) => (
                <IncidentCard
                  key={incident.id}
                  incident={incident}
                  busy={action.busy || (authEnabled && !authenticated)}
                  onInvestigate={(id, outcome) => void runAction(
                    () => api.recordInvestigation(id, outcome),
                    'Investigation outcome recorded.',
                  )}
                  onRecover={(id) => void runAction(
                    () => api.recoverIncident(id),
                    'Recovery confirmed from current system state.',
                  )}
                />
              ))}
            </div>
          )}
        </article>
      </div>
    </section>
  );
}
