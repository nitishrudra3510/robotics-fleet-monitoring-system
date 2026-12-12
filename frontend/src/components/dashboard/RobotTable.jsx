import { formatTimestamp, statusClass } from '../../utils/format.js';

function RobotLoading() {
  return <p className="panel-message" role="status">Loading robot records…</p>;
}

export default function RobotTable({ robots, loading, error }) {
  if (robots === undefined || robots === null) {
    return (
      <div className="panel-content">
        {loading ? <RobotLoading /> : (
          <p className="panel-message" role="status">
            {error || 'Robot data is not available.'}
          </p>
        )}
      </div>
    );
  }

  if (robots.length === 0) {
    return <p className="panel-message">No robot records returned by the backend.</p>;
  }

  return (
    <div className="table-scroll">
      {error && <p className="inline-warning" role="status">Refresh issue: {error}</p>}
      <table className="robot-table">
        <caption className="visually-hidden">Live robot fleet status</caption>
        <thead>
          <tr>
            <th scope="col">Robot</th>
            <th scope="col">Type</th>
            <th scope="col">Status</th>
            <th scope="col">Battery</th>
            <th scope="col">Location</th>
            <th scope="col">Current task</th>
            <th scope="col">Last updated</th>
          </tr>
        </thead>
        <tbody>
          {robots.map((robot) => (
            <tr key={robot.id}>
              <th scope="row">{robot.robot_code}</th>
              <td>{robot.robot_type}</td>
              <td>
                <span className={`robot-status status--${statusClass(robot.status)}`}>
                  {robot.status}
                </span>
              </td>
              <td>
                <div className="battery-cell">
                  <progress
                    max="100"
                    value={robot.battery_level}
                    aria-label={`${robot.robot_code} battery`}
                  />
                  <span>{Number(robot.battery_level).toFixed(0)}%</span>
                </div>
              </td>
              <td>{robot.current_location || '—'}</td>
              <td>{robot.current_task || 'No task reported'}</td>
              <td title={robot.updated_at}>{formatTimestamp(robot.updated_at)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
