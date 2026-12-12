import { formatTimestamp, statusClass } from '../../utils/format.js';

function SourceMessage({ loading, error, empty }) {
  if (error) {
    return <p className="panel-message panel-message--error" role="alert">{error}</p>;
  }
  if (loading) {
    return <p className="panel-message" role="status">Loading…</p>;
  }
  return <p className="panel-message">{empty}</p>;
}

function AlertList({ alerts, loading, error }) {
  if (!alerts) {
    return <SourceMessage loading={loading} error={error} empty="Alert data is not available." />;
  }
  if (alerts.length === 0) {
    return (
      <>
        {error && <p className="inline-warning" role="status">Refresh issue: {error}</p>}
        <p className="panel-message">No alerts recorded.</p>
      </>
    );
  }
  return (
    <>
      {error && <p className="inline-warning" role="status">Refresh issue: {error}</p>}
      <ul className="record-list">
        {alerts.map((alert) => (
          <li className="record-item" key={alert.id}>
            <span className={`severity-mark severity--${statusClass(alert.severity)}`} aria-hidden="true" />
            <div className="record-main">
              <div className="record-title-row">
                <strong>{alert.category}</strong>
                <span className={`robot-status status--${statusClass(alert.status)}`}>{alert.status}</span>
              </div>
              <p>{alert.message}</p>
              <small>
                {alert.equipment_code} · {alert.severity} · {formatTimestamp(alert.created_at)}
              </small>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

function FaultList({ faults, loading, error }) {
  if (!faults) {
    return <SourceMessage loading={loading} error={error} empty="PLC fault history is not available." />;
  }
  if (faults.length === 0) {
    return (
      <>
        {error && <p className="inline-warning" role="status">Refresh issue: {error}</p>}
        <p className="panel-message">No PLC faults recorded.</p>
      </>
    );
  }
  return (
    <>
      {error && <p className="inline-warning" role="status">Refresh issue: {error}</p>}
      <ul className="record-list">
        {faults.map((fault) => (
          <li className="record-item" key={fault.id}>
            <span className={`severity-mark severity--${statusClass(fault.severity)}`} aria-hidden="true" />
            <div className="record-main">
              <div className="record-title-row">
                <strong>{fault.fault_code}</strong>
                <span className={`robot-status status--${fault.active ? 'fault' : 'resolved'}`}>
                  {fault.active ? 'Active' : 'Cleared'}
                </span>
              </div>
              <p>{fault.message}</p>
              <small>
                {fault.severity} · Raised {formatTimestamp(fault.created_at)}
                {fault.cleared_at && ` · Cleared ${formatTimestamp(fault.cleared_at)}`}
              </small>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

function TransferList({ transfers, loading, error }) {
  if (!transfers) {
    return <SourceMessage loading={loading} error={error} empty="Transfer history is not available." />;
  }
  if (transfers.length === 0) {
    return (
      <>
        {error && <p className="inline-warning" role="status">Refresh issue: {error}</p>}
        <p className="panel-message">No transfers recorded.</p>
      </>
    );
  }
  return (
    <>
      {error && <p className="inline-warning" role="status">Refresh issue: {error}</p>}
      <ul className="record-list">
        {transfers.map((transfer) => (
          <li className="record-item" key={transfer.id}>
            <span className={`severity-mark ${transfer.accepted ? 'severity--success' : 'severity--critical'}`} aria-hidden="true" />
            <div className="record-main">
              <div className="record-title-row">
                <strong>{transfer.tote_code}</strong>
                <span className={`robot-status status--${statusClass(transfer.status)}`}>
                  {transfer.status}
                </span>
              </div>
              <p>{transfer.agv_code} → {transfer.station_code}</p>
              <small>
                {transfer.reason || 'Transfer completed'} · {formatTimestamp(transfer.completed_at || transfer.created_at)}
              </small>
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}

export default function ActivityPanel({ alerts, faults, transfers, errors, loading }) {
  return (
    <section className="activity-section" id="activity" aria-labelledby="activity-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">OPERATIONS HISTORY</p>
          <h2 id="activity-title">Alerts &amp; transfer history</h2>
        </div>
      </div>
      <div className="activity-grid">
        <article className="panel history-panel">
          <div className="panel-heading">
            <h3>Alerts</h3>
            <span className="panel-count">{alerts?.length ?? '—'}</span>
          </div>
          <AlertList alerts={alerts} loading={loading} error={errors.alerts} />
        </article>
        <article className="panel history-panel">
          <div className="panel-heading">
            <h3>PLC fault history</h3>
            <span className="panel-count">{faults?.filter((fault) => fault.active).length ?? '—'} active</span>
          </div>
          <FaultList faults={faults} loading={loading} error={errors.plcFaults} />
        </article>
        <article className="panel history-panel">
          <div className="panel-heading">
            <h3>Conveyor transfers</h3>
            <span className="panel-count">{transfers?.length ?? '—'}</span>
          </div>
          <TransferList transfers={transfers} loading={loading} error={errors.transfers} />
        </article>
      </div>
    </section>
  );
}
