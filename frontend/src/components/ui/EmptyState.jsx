import { ShieldCheck } from 'lucide-react';

export default function EmptyState({
  title = 'All Systems Operational',
  subtitle = 'No active incidents detected. Monitoring continues.',
}) {
  return (
    <div style={{ textAlign: 'center', padding: '60px 20px', color: 'var(--text-secondary)' }}>
      <div style={{ color: 'var(--st-closed)', marginBottom: '16px' }}>
        <ShieldCheck size={56} style={{ margin: '0 auto' }} />
      </div>
      <h3 style={{ fontSize: '16px', color: 'var(--text-primary)', marginBottom: '8px' }}>{title}</h3>
      <p style={{ fontSize: '13px' }}>{subtitle}</p>
    </div>
  );
}
