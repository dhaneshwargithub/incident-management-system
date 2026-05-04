export default function MetricCard({ title, value, icon: Icon, isCritical = false }) {
  return (
    <div className={`metric-card ${isCritical ? 'critical' : ''}`}>
      <div className="metric-label">
        {Icon && <Icon size={14} />}
        {title}
      </div>
      <div className="metric-value">
        {value}
      </div>
    </div>
  );
}
