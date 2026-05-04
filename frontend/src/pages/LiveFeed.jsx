import { useState, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import { AlertCircle, Zap, Activity, Clock } from 'lucide-react';
import { formatDistanceToNow } from 'date-fns';
import { useIncidents } from '../hooks/useIncidents';
import MetricCard from '../components/ui/MetricCard';
import SeverityBadge from '../components/ui/SeverityBadge';
import StatusBadge from '../components/ui/StatusBadge';
import LoadingShimmer from '../components/ui/LoadingShimmer';
import EmptyState from '../components/ui/EmptyState';

const FILTERS = ['ALL', 'P0', 'P1', 'P2', 'P3', 'OPEN', 'INVESTIGATING', 'RESOLVED', 'CLOSED'];

export default function LiveFeed() {
  const { incidents, loading } = useIncidents();
  const [activeFilter, setActiveFilter] = useState('ALL');
  const navigate = useNavigate();

  // ── Computed Metrics ───────────────────────────────────────────────────
  const metrics = useMemo(() => {
    const total = incidents.length;
    const p0Count = incidents.filter(i => (i.severity || i.priority || '').toUpperCase() === 'P0').length;
    const activeCount = incidents.filter(i => !['CLOSED'].includes((i.status || '').toUpperCase())).length;
    
    const closedWithMttr = incidents.filter(i => 
      (i.status || '').toUpperCase() === 'CLOSED' && i.mttr_minutes != null
    );
    const avgMttr = closedWithMttr.length > 0 
      ? (closedWithMttr.reduce((sum, i) => sum + i.mttr_minutes, 0) / closedWithMttr.length).toFixed(1)
      : '--';

    return { total, p0Count, activeCount, avgMttr };
  }, [incidents]);

  // ── Filtered Incidents ─────────────────────────────────────────────────
  const filteredIncidents = useMemo(() => {
    if (activeFilter === 'ALL') return incidents;
    return incidents.filter(i => {
      const severity = (i.severity || i.priority || '').toUpperCase();
      const status = (i.status || '').toUpperCase();
      if (['P0', 'P1', 'P2', 'P3'].includes(activeFilter)) return severity === activeFilter;
      return status === activeFilter;
    });
  }, [incidents, activeFilter]);

  if (loading) {
    return <LoadingShimmer count={8} />;
  }

  return (
    <div className="animate-fade-up">
      {/* Metric Cards Grid */}
      <div className="metrics-grid">
        <MetricCard 
          title="Total Incidents" 
          value={metrics.total} 
          icon={AlertCircle} 
        />
        <MetricCard 
          title="P0 Critical" 
          value={metrics.p0Count} 
          icon={Zap} 
          isCritical={true}
        />
        <MetricCard 
          title="Active Systems" 
          value={metrics.activeCount} 
          icon={Activity} 
        />
        <MetricCard 
          title="Avg MTTR" 
          value={metrics.avgMttr === '--' ? '--' : `${metrics.avgMttr}m`} 
          icon={Clock} 
        />
      </div>

      {/* Filter Bar */}
      <div className="filter-bar">
        {FILTERS.map(f => (
          <button
            key={f}
            className={`filter-btn ${activeFilter === f ? 'active' : ''}`}
            onClick={() => setActiveFilter(f)}
          >
            {f}
          </button>
        ))}
      </div>

      {/* Incident List */}
      {filteredIncidents.length === 0 ? (
        <EmptyState />
      ) : (
        <div className="incidents-list">
          {filteredIncidents.map((incident, idx) => {
            const severity = (incident.severity || incident.priority || 'P3').toUpperCase();
            const signalCount = incident.signal_count || 0;
            const timeAgo = incident.created_at 
              ? formatDistanceToNow(new Date(incident.created_at), { addSuffix: true })
              : '--';

            return (
              <div 
                key={incident.id || idx}
                className="incident-card animate-fade-up"
                data-sev={severity}
                style={{ animationDelay: `${idx * 0.05}s` }}
                onClick={() => navigate(`/incidents/${incident.id}`)}
              >
                <div className="card-left">
                  <SeverityBadge severity={severity} />
                </div>

                <div className="card-center">
                  <div className="card-title">{incident.title || 'Untitled Incident'}</div>
                  <div className="card-description">{incident.description || 'No description provided.'}</div>
                  <div className="card-meta">
                    <span className="card-meta-item">⚡ {signalCount} signals</span>
                    <span className="card-meta-item">{incident.component_id}</span>
                  </div>
                </div>

                <div className="card-right">
                  <StatusBadge status={incident.status} />
                  <span className="card-time">{timeAgo}</span>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
