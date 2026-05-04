export default function StatusBadge({ status }) {
  const s = (status || 'OPEN').toUpperCase();
  const lowerS = s.toLowerCase();
  
  return (
    <span className={`status-badge ${lowerS}`}>
      {s === 'CLOSED' && '✓ '}
      {s.replace('_', ' ')}
    </span>
  );
}
