import { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, FileText, ChevronRight } from 'lucide-react';
import { format } from 'date-fns';
import { useIncidentDetail } from '../hooks/useIncidentDetail';
import { updateIncidentStatus } from '../api/client';
import SeverityBadge from '../components/ui/SeverityBadge';
import StatusBadge from '../components/ui/StatusBadge';
import LoadingShimmer from '../components/ui/LoadingShimmer';

const STATUS_ORDER = ['OPEN', 'INVESTIGATING', 'RESOLVED', 'CLOSED'];

function getNextStatus(current) {
  const idx = STATUS_ORDER.indexOf(current.toUpperCase());
  if (idx < 0 || idx >= STATUS_ORDER.length - 1) return null;
  return STATUS_ORDER[idx + 1];
}

function getStatusIndex(status) {
  return STATUS_ORDER.indexOf((status || 'OPEN').toUpperCase());
}

function formatDatetime(dateStr) {
  try {
    return format(new Date(dateStr), 'dd MMM yyyy HH:mm:ss');
  } catch {
    return '--';
  }
}

export default function IncidentDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { workItem, signals, rca, loading, refetch } = useIncidentDetail(id);
  const [advancing, setAdvancing] = useState(false);

  if (loading) {
    return (
      <div style={{ maxWidth: 800 }}>
        <LoadingShimmer count={4} />
      </div>
    );
  }

  if (!workItem) {
    return (
      <div style={{ padding: '40px 20px', color: 'var(--text-secondary)' }}>
        Incident Not Found
      </div>
    );
  }

  const severity = (workItem.severity || workItem.priority || 'P3').toUpperCase();
  const status = (workItem.status || 'OPEN').toUpperCase();
  const currentIdx = getStatusIndex(status);
  const nextStatus = getNextStatus(status);
  const signalCount = signals.length || workItem.signal_count || 0;
  const mttr = workItem.mttr_minutes;

  async function handleAdvanceStatus() {
    if (!nextStatus || advancing) return;
    setAdvancing(true);
    try {
      await updateIncidentStatus(id, nextStatus);
      await refetch();
    } catch (err) {
      console.error('Failed to advance status:', err);
    } finally {
      setAdvancing(false);
    }
  }

  return (
    <div className="animate-fade-up">
      {/* Detail Header */}
      <div className="detail-header">
        <div className="detail-header-top">
          <a href="#" className="breadcrumb-link" onClick={(e) => { e.preventDefault(); navigate('/'); }}>
            &larr; Back to Live Feed
          </a>
          <StatusBadge status={status} />
        </div>
        
        <div className="detail-header-title">
          {workItem.title || workItem.description || 'Untitled Incident'}
        </div>
        
        <div className="detail-stats-row">
          <div className="stat-item">
            <span className="stat-item-label">Severity</span>
            <span className="stat-item-value"><SeverityBadge severity={severity} /></span>
          </div>
          <div className="stat-item">
            <span className="stat-item-label">Component</span>
            <span className="stat-item-value">{workItem.component_id || workItem.component || '--'}</span>
          </div>
          <div className="stat-item">
            <span className="stat-item-label">Start Time</span>
            <span className="stat-item-value">{formatDatetime(workItem.created_at || workItem.start_time)}</span>
          </div>
          <div className="stat-item">
            <span className="stat-item-label">Signals</span>
            <span className="stat-item-value">{signalCount}</span>
          </div>
          <div className="stat-item">
            <span className="stat-item-label">MTTR</span>
            <span className="stat-item-value">{mttr != null ? `${mttr} min` : '--'}</span>
          </div>
        </div>
      </div>

      {/* Status Panel */}
      <div className="status-panel">
        <div className="panel-section-title">Incident Lifecycle</div>
        
        <div className="timeline-container">
          {STATUS_ORDER.map((step, idx) => {
            const isPast = idx < currentIdx;
            const isCurrent = idx === currentIdx;
            return (
              <div key={step} className="timeline-step-wrapper">
                <div className="timeline-step">
                  <div className={`timeline-circle ${isPast ? 'past' : ''} ${isCurrent ? 'current' : ''}`}>
                    {isPast && <span style={{color: 'white', fontSize: 12}}>✓</span>}
                  </div>
                  <div className={`timeline-label ${isCurrent ? 'current' : ''}`}>{step}</div>
                </div>
                {idx < STATUS_ORDER.length - 1 && (
                  <div className={`timeline-connector ${idx < currentIdx ? 'active' : ''}`} />
                )}
              </div>
            );
          })}
        </div>

        {status === 'CLOSED' ? (
          <div className="closed-message">
            <span>✓ Incident Closed & RCA Submitted</span>
          </div>
        ) : status === 'RESOLVED' ? (
          <button className="btn-action" onClick={() => navigate(`/incidents/${id}/rca`)}>
            Submit RCA & Close Incident
          </button>
        ) : (
          <button className="btn-action" onClick={handleAdvanceStatus} disabled={advancing}>
            {advancing ? 'Updating...' : `Advance Status to ${nextStatus}`}
          </button>
        )}
      </div>

      {/* Grid: Left log, Right meta */}
      <div className="detail-grid">
        <div className="signal-log">
          <div className="signal-log-header">
            <span>RAW SIGNAL LOG</span>
            <span>{signals.length} Signals</span>
          </div>
          <div className="signal-log-body">
            {signals.length === 0 ? (
              <div style={{ padding: '16px', color: 'var(--text-dim)', fontSize: '12px' }}>
                No raw signals logged for this incident.
              </div>
            ) : (
              signals.map((sig, idx) => {
                const sigSev = (sig.severity || sig.priority || 'P3').toUpperCase();
                return (
                  <div className="signal-row" key={sig._id || idx}>
                    <span className="signal-time">{formatDatetime(sig.timestamp || sig.created_at)}</span>
                    <span><SeverityBadge severity={sigSev} /></span>
                    <span className="signal-msg">{sig.error_message || sig.message || '--'}</span>
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="meta-panel">
          <div className="meta-card">
            <div className="meta-card-title">Metadata</div>
            <div className="meta-row">
              <span className="meta-key">ID</span>
              <span className="meta-val">{workItem.id?.substring(0,8)}...</span>
            </div>
            <div className="meta-row">
              <span className="meta-key">Component Type</span>
              <span className="meta-val">{workItem.component_type || '--'}</span>
            </div>
            <div className="meta-row">
              <span className="meta-key">Last Updated</span>
              <span className="meta-val">{formatDatetime(workItem.updated_at || workItem.created_at)}</span>
            </div>
            <div className="meta-row">
              <span className="meta-key">Assigned To</span>
              <span className="meta-val">{workItem.assigned_to || '--'}</span>
            </div>
          </div>

          {rca && (
            <div className="meta-card animate-fade-up">
              <div className="meta-card-title" style={{ display: 'flex', alignItems: 'center', gap: 6 }}>
                <FileText size={12} /> RCA SUMMARY
              </div>
              <div className="meta-row" style={{ flexDirection: 'column' }}>
                <span className="meta-key">Root Cause</span>
                <span className="meta-val" style={{ textAlign: 'left', marginTop: 4 }}>{rca.root_cause_detail}</span>
              </div>
              <div className="meta-row" style={{ flexDirection: 'column', marginTop: 12 }}>
                <span className="meta-key">Fix Applied</span>
                <span className="meta-val" style={{ textAlign: 'left', marginTop: 4 }}>{rca.fix_applied}</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
