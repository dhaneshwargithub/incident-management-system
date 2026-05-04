export default function SeverityBadge({ severity }) {
  const level = (severity || 'P3').toUpperCase();
  const cName = `severity-badge ${level.toLowerCase()}`;
  return (
    <span className={cName}>
      {level}
    </span>
  );
}
