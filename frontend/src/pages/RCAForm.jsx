import { useState, useMemo, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { AlertTriangle, CheckCircle, Loader2 } from 'lucide-react';
import { useIncidentDetail } from '../hooks/useIncidentDetail';
import { submitRCA } from '../api/client';
import SeverityBadge from '../components/ui/SeverityBadge';
import StatusBadge from '../components/ui/StatusBadge';

const CATEGORIES = [
  'DATABASE',
  'NETWORK',
  'APPLICATION',
  'CACHE',
  'QUEUE',
  'INFRASTRUCTURE',
  'UNKNOWN',
];

const INITIAL_FORM = {
  root_cause_category: '',
  incident_start: '',
  incident_end: '',
  root_cause_detail: '',
  fix_applied: '',
  prevention_steps: '',
  submitted_by: '',
};

export default function RCAForm() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { workItem, loading: detailLoading } = useIncidentDetail(id);

  const [form, setForm] = useState(INITIAL_FORM);
  const [errors, setErrors] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState(null);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [touched, setTouched] = useState({});

  useEffect(() => {
    if (workItem && workItem.created_at) {
      try {
        const dt = new Date(workItem.created_at);
        const localISO = new Date(dt.getTime() - dt.getTimezoneOffset() * 60000)
          .toISOString()
          .slice(0, 16);
        setForm((prev) => ({
          ...prev,
          incident_start: prev.incident_start || localISO,
        }));
      } catch {
        // ignore
      }
    }
  }, [workItem]);

  function updateField(field, value) {
    setForm((prev) => ({ ...prev, [field]: value }));
    setTouched((prev) => ({ ...prev, [field]: true }));
    if (errors[field]) {
      setErrors((prev) => {
        const next = { ...prev };
        delete next[field];
        return next;
      });
    }
  }

  const validation = useMemo(() => {
    const errs = {};
    if (!form.root_cause_category) errs.root_cause_category = 'Required';
    if (!form.incident_start) errs.incident_start = 'Required';
    if (!form.incident_end) errs.incident_end = 'Required';
    if (form.incident_start && form.incident_end) {
      if (new Date(form.incident_end) <= new Date(form.incident_start)) {
        errs.incident_end = 'End time must be after start time';
      }
    }
    if (!form.root_cause_detail || form.root_cause_detail.length < 20) {
      errs.root_cause_detail = 'Minimum 20 chars';
    }
    if (!form.fix_applied || form.fix_applied.length < 10) {
      errs.fix_applied = 'Minimum 10 chars';
    }
    if (!form.prevention_steps || form.prevention_steps.length < 10) {
      errs.prevention_steps = 'Minimum 10 chars';
    }
    if (!form.submitted_by || !form.submitted_by.trim()) {
      errs.submitted_by = 'Required';
    }
    return errs;
  }, [form]);

  const isValid = Object.keys(validation).length === 0;

  const mttrPreview = useMemo(() => {
    if (!form.incident_start || !form.incident_end) return null;
    const start = new Date(form.incident_start);
    const end = new Date(form.incident_end);
    if (isNaN(start) || isNaN(end) || end <= start) return null;

    const diffMs = end - start;
    const totalSeconds = Math.floor(diffMs / 1000);
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);

    const parts = [];
    if (hours > 0) parts.push(`${hours}h`);
    if (minutes > 0) parts.push(`${minutes}m`);

    return parts.join(' ');
  }, [form.incident_start, form.incident_end]);

  async function handleSubmit(e) {
    e.preventDefault();

    if (!isValid) {
      setErrors(validation);
      return;
    }

    setSubmitting(true);
    setSubmitError(null);

    try {
      await submitRCA(id, {
        root_cause_category: form.root_cause_category,
        incident_start: new Date(form.incident_start).toISOString(),
        incident_end: new Date(form.incident_end).toISOString(),
        root_cause_detail: form.root_cause_detail,
        fix_applied: form.fix_applied,
        prevention_steps: form.prevention_steps,
        submitted_by: form.submitted_by.trim(),
      });

      setSubmitSuccess(true);
      setTimeout(() => navigate(`/incidents/${id}`), 1500);
    } catch (err) {
      setSubmitError(
        err.response?.data?.detail || err.message || 'Failed to submit RCA'
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (detailLoading) {
    return <div style={{ color: 'var(--text-secondary)' }}>Loading form...</div>;
  }

  const severity = (workItem?.severity || workItem?.priority || 'P3').toUpperCase();
  const status = (workItem?.status || 'RESOLVED').toUpperCase();

  return (
    <div className="animate-fade-up rca-page">
      <div className="rca-header">
        <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 8 }}>
          <a href="#" className="breadcrumb-link" onClick={(e) => { e.preventDefault(); navigate(`/incidents/${id}`); }}>
            &larr; Back
          </a>
          <SeverityBadge severity={severity} />
          <StatusBadge status={status} />
          <span style={{ fontSize: 13, color: 'var(--text-secondary)' }}>
            {workItem?.component_id || '--'}
          </span>
        </div>
        
        <h2 style={{ fontSize: 24, fontWeight: 500 }}>Submit RCA</h2>
        
        <div className="warning-banner">
          <AlertTriangle size={16} />
          Submitting this RCA will permanently CLOSE this incident.
        </div>
      </div>

      <form className="rca-card" onSubmit={handleSubmit}>
        
        {submitError && (
          <div style={{ color: 'var(--sev-p0)', marginBottom: 16, fontSize: 13 }}>
            {submitError}
          </div>
        )}

        <div className="field-group">
          <label className="field-label">Root Cause Category <span className="required">*</span></label>
          <select
            className="field-select"
            value={form.root_cause_category}
            onChange={(e) => updateField('root_cause_category', e.target.value)}
          >
            <option value="">Select a category...</option>
            {CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>{cat}</option>
            ))}
          </select>
          {errors.root_cause_category && <div className="field-error">{errors.root_cause_category}</div>}
        </div>

        <div className="date-row">
          <div className="field-group">
            <label className="field-label">Incident Start <span className="required">*</span></label>
            <input
              type="datetime-local"
              className="field-input"
              value={form.incident_start}
              onChange={(e) => updateField('incident_start', e.target.value)}
            />
            {errors.incident_start && <div className="field-error">{errors.incident_start}</div>}
          </div>

          <div className="field-group">
            <label className="field-label">Incident End <span className="required">*</span></label>
            <input
              type="datetime-local"
              className="field-input"
              value={form.incident_end}
              onChange={(e) => updateField('incident_end', e.target.value)}
            />
            {errors.incident_end && <div className="field-error">{errors.incident_end}</div>}
            
            {mttrPreview && <div className="mttr-preview">Est MTTR: {mttrPreview}</div>}
          </div>
        </div>

        <div className="field-group">
          <label className="field-label">Root Cause Detail <span className="required">*</span></label>
          <textarea
            className="field-textarea"
            rows={3}
            value={form.root_cause_detail}
            onChange={(e) => updateField('root_cause_detail', e.target.value)}
            style={{
              borderColor: touched.root_cause_detail 
                ? (form.root_cause_detail.length < 20 ? 'rgba(248,113,113,0.5)' : 'rgba(52,211,153,0.4)')
                : 'var(--border-subtle)'
            }}
          />
          <div 
            className={`char-counter ${form.root_cause_detail.length >= 20 ? 'valid' : ''}`}
            style={{ color: form.root_cause_detail.length < 20 ? '#f87171' : '#34d399' }}
          >
            {form.root_cause_detail.length} / 20 chars
          </div>
          {errors.root_cause_detail && <div className="field-error">{errors.root_cause_detail}</div>}
        </div>

        <div className="field-group">
          <label className="field-label">Fix Applied <span className="required">*</span></label>
          <textarea
            className="field-textarea"
            rows={2}
            value={form.fix_applied}
            onChange={(e) => updateField('fix_applied', e.target.value)}
            style={{
              borderColor: touched.fix_applied 
                ? (form.fix_applied.length < 10 ? 'rgba(248,113,113,0.5)' : 'rgba(52,211,153,0.4)')
                : 'var(--border-subtle)'
            }}
          />
          <div 
            className={`char-counter ${form.fix_applied.length >= 10 ? 'valid' : ''}`}
            style={{ color: form.fix_applied.length < 10 ? '#f87171' : '#34d399' }}
          >
            {form.fix_applied.length} / 10 chars
          </div>
          {errors.fix_applied && <div className="field-error">{errors.fix_applied}</div>}
        </div>

        <div className="field-group">
          <label className="field-label">Prevention Steps <span className="required">*</span></label>
          <textarea
            className="field-textarea"
            rows={2}
            value={form.prevention_steps}
            onChange={(e) => updateField('prevention_steps', e.target.value)}
            style={{
              borderColor: touched.prevention_steps 
                ? (form.prevention_steps.length < 10 ? 'rgba(248,113,113,0.5)' : 'rgba(52,211,153,0.4)')
                : 'var(--border-subtle)'
            }}
          />
          <div 
            className={`char-counter ${form.prevention_steps.length >= 10 ? 'valid' : ''}`}
            style={{ color: form.prevention_steps.length < 10 ? '#f87171' : '#34d399' }}
          >
            {form.prevention_steps.length} / 10 chars
          </div>
          {errors.prevention_steps && <div className="field-error">{errors.prevention_steps}</div>}
        </div>

        <div className="field-group">
          <label className="field-label">Submitted By <span className="required">*</span></label>
          <input
            type="text"
            className="field-input"
            value={form.submitted_by}
            onChange={(e) => updateField('submitted_by', e.target.value)}
          />
          {errors.submitted_by && <div className="field-error">{errors.submitted_by}</div>}
        </div>

        {!isValid && !submitSuccess && (
          <div className="validation-summary" style={{
            background: 'rgba(248,113,113,0.06)',
            border: '1px solid rgba(248,113,113,0.2)',
            borderRadius: '8px',
            padding: '12px 16px',
            fontSize: '12px',
            color: '#f87171',
            marginBottom: '12px'
          }}>
            <p style={{ fontWeight: 600, marginBottom: '4px' }}>Please fix these before submitting:</p>
            <ul style={{ paddingLeft: '20px' }}>
              {form.root_cause_detail.length < 20 &&
                <li>Root Cause Detail needs {20 - form.root_cause_detail.length} more characters</li>}
              {form.fix_applied.length < 10 &&
                <li>Fix Applied needs {10 - form.fix_applied.length} more characters</li>}
              {form.prevention_steps.length < 10 &&
                <li>Prevention Steps needs {10 - form.prevention_steps.length} more characters</li>}
              {!form.submitted_by &&
                <li>Engineer name is required</li>}
              {!form.incident_start &&
                <li>Incident start time is required</li>}
              {!form.incident_end &&
                <li>Incident end time is required</li>}
              {form.incident_start && form.incident_end && new Date(form.incident_end) <= new Date(form.incident_start) &&
                <li>End time must be after start time</li>}
            </ul>
          </div>
        )}

        <button
          type="submit"
          className="btn-submit"
          disabled={!isValid || submitting || submitSuccess}
          title={!isValid ? "Complete all required fields to submit" : ""}
        >
          {submitting ? 'Submitting...' : submitSuccess ? 'Success!' : 'Submit RCA & Close Incident'}
        </button>
      </form>
    </div>
  );
}
