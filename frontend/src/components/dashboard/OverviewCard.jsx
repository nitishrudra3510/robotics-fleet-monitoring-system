export default function OverviewCard({ label, value, detail, icon }) {
  return (
    <article className="overview-card">
      <div className="card-topline">
        <span className="card-icon" aria-hidden="true">{icon}</span>
        <span className="card-indicator" aria-hidden="true" />
      </div>
      <p className="card-label">{label}</p>
      <p className="card-value">{value}</p>
      <p className="card-detail">{detail}</p>
    </article>
  );
}
