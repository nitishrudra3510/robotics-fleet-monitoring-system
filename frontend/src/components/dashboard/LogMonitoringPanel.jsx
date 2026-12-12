import { useEffect, useState } from 'react';
import useLogMonitoring from '../../hooks/useLogMonitoring.js';
import { formatTimestamp, statusClass } from '../../utils/format.js';

const PAGE_SIZE = 25;

function asUtc(value) {
  return value ? new Date(value).toISOString() : '';
}

export default function LogMonitoringPanel({ robots, summary }) {
  const [robotId, setRobotId] = useState('');
  const [severity, setSeverity] = useState('');
  const [component, setComponent] = useState('');
  const [search, setSearch] = useState('');
  const [searchQuery, setSearchQuery] = useState('');
  const [eventCode, setEventCode] = useState('');
  const [startTime, setStartTime] = useState('');
  const [endTime, setEndTime] = useState('');
  const [offset, setOffset] = useState(0);

  useEffect(() => {
    const timer = window.setTimeout(() => setSearchQuery(search.trim()), 300);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => setOffset(0), [
    robotId,
    severity,
    component,
    searchQuery,
    eventCode,
    startTime,
    endTime,
  ]);

  const filters = {
    robot_id: robotId,
    severity,
    component,
    event_code: eventCode.trim().toUpperCase(),
    search: searchQuery,
    start_time: asUtc(startTime),
    end_time: asUtc(endTime),
    limit: PAGE_SIZE,
    offset,
  };
  const { page, error, loading, refreshing, refresh } = useLogMonitoring(filters);
  const logs = page?.items;
  const totalPages = page ? Math.ceil(page.total / PAGE_SIZE) : 0;
  const currentPage = page ? Math.floor(page.offset / PAGE_SIZE) + 1 : 0;

  return (
    <section className="log-section page-width" id="logs" aria-labelledby="logs-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">OPERATIONAL TRACE</p>
          <h2 id="logs-title">Log monitoring</h2>
        </div>
        <button
          className="refresh-button"
          type="button"
          onClick={refresh}
          disabled={refreshing}
          aria-label="Refresh operational logs"
        >
          {refreshing ? 'Refreshing…' : 'Refresh logs'}
        </button>
      </div>

      <article className="panel log-panel">
        <div className="log-summary" aria-label="Operational log summary">
          <strong>{summary?.total ?? '—'} total events</strong>
          {['CRITICAL', 'ERROR', 'WARNING', 'INFO', 'DEBUG'].map((level) => (
            <span key={level} className={`robot-status status--${statusClass(level)}`}>
              {level} {summary?.by_severity?.[level] ?? '—'}
            </span>
          ))}
        </div>
        <div className="log-filter-grid">
          <label>
            Robot
            <select value={robotId} onChange={(event) => setRobotId(event.target.value)}>
              <option value="">All robots</option>
              {(robots || []).map((robot) => (
                <option key={robot.id} value={robot.robot_code}>{robot.robot_code}</option>
              ))}
            </select>
          </label>
          <label>
            Severity
            <select value={severity} onChange={(event) => setSeverity(event.target.value)}>
              <option value="">All severities</option>
              {['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'].map((value) => (
                <option key={value} value={value}>{value}</option>
              ))}
            </select>
          </label>
          <label>
            Component
            <select value={component} onChange={(event) => setComponent(event.target.value)}>
              <option value="">All components</option>
              {['navigation', 'battery', 'communication', 'motor', 'sensor', 'task', 'PLC', 'MQTT'].map((value) => (
                <option key={value} value={value}>{value}</option>
              ))}
            </select>
          </label>
          <label>
            Event code
            <input
              value={eventCode}
              onChange={(event) => setEventCode(event.target.value)}
              placeholder="Exact code"
              maxLength={96}
            />
          </label>
          <label>
            Search message or code
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search events"
              maxLength={128}
            />
          </label>
          <label>
            From
            <input
              type="datetime-local"
              value={startTime}
              onChange={(event) => setStartTime(event.target.value)}
            />
          </label>
          <label>
            To
            <input
              type="datetime-local"
              value={endTime}
              onChange={(event) => setEndTime(event.target.value)}
            />
          </label>
        </div>

        {error && <p className="inline-error" role="alert">{error}</p>}
        {loading && !page ? (
          <p className="panel-message" role="status">Loading operational logs…</p>
        ) : !logs?.length ? (
          <p className="panel-message">{error ? 'Log data unavailable.' : 'No logs match these filters.'}</p>
        ) : (
          <div className="table-scroll log-table-scroll">
            <table className="log-table">
              <caption className="visually-hidden">Filtered operational log events</caption>
              <thead>
                <tr>
                  <th scope="col" title="Stored in UTC and displayed in local time">Timestamp</th>
                  <th scope="col">Robot</th>
                  <th scope="col">Severity</th>
                  <th scope="col">Component</th>
                  <th scope="col">Event</th>
                  <th scope="col">Message</th>
                  <th scope="col">Details</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td>{formatTimestamp(log.timestamp)}</td>
                    <td>{log.robot_id || 'System'}</td>
                    <td>
                      <span className={`robot-status status--${statusClass(log.severity)}`}>
                        {log.severity}
                      </span>
                    </td>
                    <td>{log.component}</td>
                    <td className="mono-cell">{log.event_code}</td>
                    <td>{log.message}</td>
                    <td>
                      <details className="log-details">
                        <summary>View</summary>
                        <dl>
                          <dt>Location</dt><dd>{log.location || '—'}</dd>
                          <dt>Robot type</dt><dd>{log.robot_type || '—'}</dd>
                          <dt>Metadata</dt>
                          <dd>{log.metadata ? JSON.stringify(log.metadata) : 'None'}</dd>
                        </dl>
                      </details>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {page && (
          <div className="log-pagination">
            <span>{page.total} matching events · Page {currentPage} of {totalPages || 1}</span>
            <div>
              <button
                type="button"
                className="control-button"
                disabled={offset === 0 || refreshing}
                onClick={() => setOffset((value) => Math.max(0, value - PAGE_SIZE))}
              >
                Previous
              </button>
              <button
                type="button"
                className="control-button"
                disabled={!page || offset + PAGE_SIZE >= page.total || refreshing}
                onClick={() => setOffset((value) => value + PAGE_SIZE)}
              >
                Next
              </button>
            </div>
          </div>
        )}
      </article>
    </section>
  );
}
