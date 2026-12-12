const navigation = [
  { label: 'Overview', href: '#overview' },
  { label: 'Fleet', href: '#fleet' },
  { label: 'Operations', href: '#operations' },
  { label: 'Troubleshooting', href: '#troubleshooting' },
  { label: 'Logs', href: '#logs' },
  { label: 'Technology', href: '#technology' },
];

function ConnectionStatus({ label, value, tone }) {
  return (
    <span className={`connection-status connection-status--${tone}`}>
      <span className="connection-dot" aria-hidden="true" />
      <span>{label}: {value}</span>
    </span>
  );
}

export default function Header({ health, healthError, mqttStatus, mqttError }) {
  const backendValue = healthError
    ? 'Offline'
    : health
    ? (health.status === 'healthy' ? 'Online' : 'Offline')
    : 'Checking';
  const backendTone = healthError
    ? 'bad'
    : health
    ? (health.status === 'healthy' ? 'good' : 'bad')
    : 'neutral';
  const mqttValue = mqttError
    ? 'Unknown'
    : mqttStatus
    ? (mqttStatus.connected ? 'Connected' : 'Disconnected')
    : 'Checking';
  const mqttTone = mqttError
    ? 'neutral'
    : mqttStatus
    ? (mqttStatus.connected ? 'good' : 'bad')
    : 'neutral';

  return (
    <header className="site-header">
      <a className="brand" href="#overview" aria-label="Robotics Fleet home">
        <span className="brand-mark" aria-hidden="true">
          <svg viewBox="0 0 32 32" fill="none">
            <path d="M7 10.5h18v13H7zM11 7h10v3.5H11z" />
            <path d="M12 15h2m4 0h2M12 19h8M11 23.5v2m10-2v2" />
            <circle cx="10" cy="24" r="2" />
            <circle cx="22" cy="24" r="2" />
          </svg>
        </span>
        <span className="brand-copy">
          <strong>FLEET<span>OPS</span></strong>
          <small>ROBOTICS MONITOR</small>
        </span>
      </a>

      <nav className="main-nav" aria-label="Main navigation">
        {navigation.map((item, index) => (
          <a
            className={index === 0 ? 'nav-link active' : 'nav-link'}
            href={item.href}
            key={item.label}
          >
            {item.label}
          </a>
        ))}
      </nav>

      <div className="header-status" aria-label="System connectivity">
        <ConnectionStatus label="Backend" value={backendValue} tone={backendTone} />
        <ConnectionStatus label="MQTT" value={mqttValue} tone={mqttTone} />
      </div>
    </header>
  );
}
