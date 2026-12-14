import { formatTimestamp, statusClass } from '../../utils/format.js';

function StateTile({ label, value, tone = 'neutral' }) {
  return (
    <div className="plc-state-tile">
      <span>{label}</span>
      <strong className={`state-value state-value--${tone}`}>{value}</strong>
    </div>
  );
}

export default function PLCPanel({
  plc,
  conveyor,
  faults,
  robots,
  errors,
  loading,
  busyAction,
  actionError,
  actionSuccess,
  authEnabled,
  authenticated,
  onModeChange,
  onStart,
  onStop,
  onEmergencyStop,
  onReleaseEmergencyStop,
  onReset,
}) {
  const conveyorIsNewer = Boolean(
    plc
    && conveyor?.updated_at
    && Date.parse(conveyor.updated_at) > Date.parse(plc.updated_at),
  );
  const plcReady = conveyorIsNewer ? conveyor.plc_ready : plc?.plc_ready;
  const motorState = conveyorIsNewer
    ? conveyor?.motor_state ?? plc?.conveyor_motor_state
    : plc?.conveyor_motor_state ?? conveyor?.motor_state;
  const sensorState = conveyorIsNewer
    ? conveyor?.sensor_state ?? plc?.conveyor_sensor_state
    : plc?.conveyor_sensor_state ?? conveyor?.sensor_state;
  const totePresent = conveyorIsNewer
    ? conveyor?.sensor_tote_present ?? plc?.sensor_tote_present
    : plc?.sensor_tote_present ?? conveyor?.sensor_tote_present;
  const emergencyStopActive = conveyorIsNewer
    ? conveyor?.emergency_stop_active ?? plc?.emergency_stop_active
    : plc?.emergency_stop_active ?? conveyor?.emergency_stop_active;
  const transferStationReady = conveyorIsNewer
    ? conveyor?.transfer_station_ready ?? plc?.transfer_station_ready
    : plc?.transfer_station_ready ?? conveyor?.transfer_station_ready;
  const activeCriticalFault = faults?.some(
    (fault) => fault.active && fault.severity === 'critical' && fault.fault_code !== 'E_STOP_ACTIVE',
  );
  const resetPermitted = Boolean(
    plc
    && plc.manual_reset_required
    && !plc.emergency_stop_active
    && plc.connected
    && faults
    && !activeCriticalFault
    && plc.conveyor_sensor_state !== 'FAULT',
  );
  const startPermitted = Boolean(
    plc
    && plc.connected
    && plc.health === 'ONLINE'
    && plc.mode === 'AUTO'
    && !emergencyStopActive
    && !plc.manual_reset_required
    && sensorState === 'CLEAR'
    && transferStationReady
    && !totePresent
    && conveyor?.can_start
    && motorState !== 'RUNNING',
  );
  const commandDisabled = Boolean(
    busyAction || (authEnabled && !authenticated),
  );
  const waitingAgvs = robots?.filter(
    (robot) => robot.robot_type === 'AGV'
      && robot.current_location === 'Transfer Station'
      && robot.current_task === 'Waiting for PLC_READY'
      && plc
      && !plcReady,
  ) || [];

  return (
    <section className="panel plc-panel" aria-labelledby="plc-title">
      <div className="panel-heading">
        <div>
          <p className="eyebrow">TRANSFER STATION · SIMULATION</p>
          <h2 id="plc-title">PLC &amp; conveyor</h2>
        </div>
        {plc && (
          <span className={`robot-status status--${statusClass(plc.health)}`}>
            {plc.health}
          </span>
        )}
      </div>

      {errors.plcStatus && <p className="inline-error" role="alert">{errors.plcStatus}</p>}
      {errors.conveyor && <p className="inline-error" role="alert">{errors.conveyor}</p>}
      {errors.plcFaults && <p className="inline-error" role="alert">{errors.plcFaults}</p>}
      {loading && !plc && <p className="panel-message" role="status">Loading PLC status…</p>}
      {!loading && !plc && !errors.plcStatus && (
        <p className="panel-message">PLC status is not available.</p>
      )}

      {plc && (
        <>
          <div className="plc-state-grid">
            <StateTile
              label="PLC_READY handshake"
              value={plcReady ? 'READY' : 'NOT READY'}
              tone={plcReady ? 'good' : 'bad'}
            />
            <StateTile
              label="PLC connection"
              value={plc.connected ? 'Connected' : 'Disconnected'}
              tone={plc.connected ? 'good' : 'bad'}
            />
            <StateTile label="Operating mode" value={plc.mode} />
            <StateTile
              label="Conveyor motor"
              value={motorState}
              tone={motorState === 'RUNNING' ? 'good' : 'neutral'}
            />
            <StateTile
              label="Sensor"
              value={sensorState}
              tone={sensorState === 'FAULT' ? 'bad' : 'neutral'}
            />
            <StateTile
              label="Tote present"
              value={totePresent ? 'Present' : 'Clear'}
              tone={totePresent ? 'warn' : 'good'}
            />
            <StateTile
              label="Emergency stop"
              value={emergencyStopActive ? 'ACTIVE' : 'Clear'}
              tone={emergencyStopActive ? 'bad' : 'good'}
            />
            <StateTile
              label="Transfer station"
              value={transferStationReady ? 'Ready' : 'Unavailable'}
              tone={transferStationReady ? 'good' : 'warn'}
            />
          </div>

          <p className="plc-update">
            PLC_READY := Conv2_Running AND NOT Conv2_TotePresent AND NOT EStop_Active.
            Conveyor start interlocks are checked separately.
          </p>

          <p className="plc-update">
            PLC health: <strong>{plc.health}</strong>
            {plc.manual_reset_required && <span className="reset-required"> · Manual reset required</span>}
            {plc.current_fault && <span> · Current fault: {plc.current_fault}</span>}
            <span> · Updated {formatTimestamp(plc.updated_at)}</span>
          </p>

          {conveyor?.interlock_reasons?.length > 0 && (
            <div className="interlock-message" role="status">
              <strong>Start interlocks:</strong> {conveyor.interlock_reasons.join('; ')}
            </div>
          )}
          {waitingAgvs.length > 0 && (
            <div className="interlock-message" role="status">
              <strong>AGV transfer waiting:</strong>{' '}
              {waitingAgvs.map((robot) => robot.robot_code).join(', ')} at the Transfer Station;
              {' '}PLC_READY is not met by the current simulated PLC state.
            </div>
          )}

          <div className="plc-controls">
            <label className="mode-control" htmlFor="plc-mode">
              <span>PLC mode</span>
              <select
                id="plc-mode"
                value={plc.mode}
                disabled={!plc.connected || commandDisabled}
                onChange={(event) => onModeChange(event.target.value)}
              >
                <option value="AUTO">AUTO</option>
                <option value="MANUAL">MANUAL</option>
                <option value="STOPPED">STOPPED</option>
              </select>
            </label>
            <div className="control-buttons">
              <button
                className="control-button control-button--primary"
                type="button"
                disabled={!startPermitted || commandDisabled}
                onClick={onStart}
              >
                {busyAction === 'start' ? 'Starting…' : 'Start conveyor'}
              </button>
              <button
                className="control-button"
                type="button"
                disabled={conveyor?.motor_state !== 'RUNNING' || commandDisabled}
                onClick={onStop}
              >
                {busyAction === 'stop' ? 'Stopping…' : 'Stop conveyor'}
              </button>
              {!plc.emergency_stop_active ? (
                <button
                  className="control-button control-button--danger"
                  type="button"
                  disabled={commandDisabled}
                  onClick={onEmergencyStop}
                >
                  {busyAction === 'emergency-stop' ? 'Activating…' : 'Emergency stop'}
                </button>
              ) : (
                <button
                  className="control-button"
                  type="button"
                  disabled={!plc.connected || commandDisabled}
                  onClick={onReleaseEmergencyStop}
                >
                  {busyAction === 'release-estop' ? 'Releasing…' : 'Release E-stop'}
                </button>
              )}
              <button
                className="control-button"
                type="button"
                disabled={!resetPermitted || commandDisabled}
                onClick={onReset}
              >
                {busyAction === 'reset' ? 'Resetting…' : 'Reset PLC'}
              </button>
            </div>
          </div>

          {actionError && <p className="inline-error action-feedback" role="alert">{actionError}</p>}
          {actionSuccess && <p className="inline-success action-feedback" role="status">{actionSuccess}</p>}
        </>
      )}
    </section>
  );
}
