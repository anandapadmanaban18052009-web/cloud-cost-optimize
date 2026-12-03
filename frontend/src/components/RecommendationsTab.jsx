import { useState } from 'react';
import {
  ArrowRightIcon,
  CheckCircleIcon,
  LockIcon,
  RefreshIcon,
  ShieldIcon,
  SparklesIcon,
  TrendingDownIcon,
} from './Icons';

export default function RecommendationsTab({
  recommendations,
  savings,
  auditLog,
  onDecision,
  onResetSimulation,
}) {
  const [modalRec, setModalRec] = useState(null);
  const [adminName, setAdminName] = useState('Admin Operator');
  const [comment, setComment] = useState('');
  const [confirmGuard, setConfirmGuard] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const openApproval = (rec) => {
    setModalRec(rec);
    setComment('');
    setConfirmGuard(false);
    setError('');
  };

  const submitDecision = async (decision) => {
    if (!modalRec) return;
    setError('');
    if (decision === 'approve' && !confirmGuard) {
      setError('Please confirm the administrator safety check before applying this change.');
      return;
    }
    setSubmitting(true);
    try {
      await onDecision(modalRec.rec_id, {
        decision,
        admin_name: adminName,
        comment,
        confirm_guard: confirmGuard,
      });
      setModalRec(null);
    } catch (err) {
      setError(err.message || 'Failed to record decision');
    } finally {
      setSubmitting(false);
    }
  };

  const approvalRatio =
    savings.total_estimated_monthly_savings > 0
      ? Math.min(
          100,
          Math.max(
            0,
            Math.round((savings.approved_monthly_savings / savings.total_estimated_monthly_savings) * 100)
          )
        )
      : 0;

  return (
    <div className="tab-stack">
      {/* Savings Dashboard Banner */}
      <section className="savings-hero card">
        <div className="savings-hero-top">
          <div>
            <span className="eyebrow">
              <TrendingDownIcon size={15} /> SAVINGS DASHBOARD &amp; GOVERNANCE
            </span>
            <h2>Estimated Monthly &amp; Yearly Cost Savings</h2>
            <p className="card-sub">
              Review AI rightsizing, idle hibernation, and scheduled scaling recommendations before administrator approval.
            </p>
          </div>
          <button className="btn-ghost btn-sm" onClick={onResetSimulation} title="Reset sandbox approvals">
            <RefreshIcon size={14} /> Reset Sandbox Approvals
          </button>
        </div>

        <div className="savings-grid">
          <div className="savings-stat">
            <span>Total Net Monthly Savings</span>
            <strong className="mono green-text">${savings.total_estimated_monthly_savings.toFixed(2)}/mo</strong>
            <small>Gross waste identified: ${savings.gross_waste_monthly.toFixed(2)}/mo</small>
          </div>
          <div className="savings-stat">
            <span>Total Net Annual Savings</span>
            <strong className="mono green-text">${savings.total_estimated_annual_savings.toFixed(2)}/yr</strong>
            <small>{savings.optimization_potential_pct}% net cloud bill reduction</small>
          </div>
          <div className="savings-stat">
            <span>Approved in Sandbox</span>
            <strong className="mono">${savings.approved_monthly_savings.toFixed(2)}/mo</strong>
            <small className="mono">${savings.approved_annual_savings.toFixed(2)}/yr realized</small>
          </div>
          <div className="savings-stat">
            <span>Projected Optimized Spend</span>
            <strong className="mono">${savings.projected_optimized_monthly_spend.toFixed(2)}/mo</strong>
            <small>Down from ${savings.current_monthly_spend.toFixed(2)}/mo</small>
          </div>
        </div>

        <div className="approval-progress">
          <div className="breakdown-meta">
            <span>Administrator Approval Progress</span>
            <span className="mono">{approvalRatio}% of net savings approved</span>
          </div>
          <div className="progress-track lg">
            <div className="progress-fill" style={{ width: `${approvalRatio}%`, background: '#10b981' }} />
          </div>
        </div>
      </section>

      {/* Governance Notice */}
      <div className="governance-banner">
        <LockIcon size={17} />
        <div>
          <strong>Administrator Approval Required:</strong> Real AWS infrastructure modifications are locked.
          Approving an item below updates only the local simulation sandbox and writes an immutable entry to the audit log.
        </div>
      </div>

      {/* Optimization Comparison Cards */}
      <div className="rec-cards-grid">
        {recommendations.map((rec) => {
          const isPositive = rec.monthly_savings >= 0;
          const isApproved = rec.status === 'approved';
          const isRejected = rec.status === 'rejected';
          return (
            <article key={rec.rec_id} className={`card rec-card ${isApproved ? 'rec-approved' : ''}`}>
              <div className="rec-card-head">
                <div className="rec-tags">
                  <span className="mono rec-id">{rec.rec_id}</span>
                  <span className={`badge ${rec.priority === 'critical' ? 'badge-red' : 'badge-green'}`}>
                    {rec.priority}
                  </span>
                  <span className="badge badge-slate">{rec.environment}</span>
                  <span className="badge badge-cyan">{rec.confidence_pct}% ML confidence</span>
                </div>
                <div>
                  {isApproved ? (
                    <span className="badge badge-green">
                      <CheckCircleIcon size={13} /> Approved by {rec.approved_by}
                    </span>
                  ) : isRejected ? (
                    <span className="badge badge-amber">Rejected</span>
                  ) : (
                    <span className="badge badge-amber">Pending Admin Approval</span>
                  )}
                </div>
              </div>

              <h3 className="rec-title">{rec.title}</h3>

              {/* Side-by-side Optimization Comparison */}
              <div className="comparison-box">
                <div className="compare-col current">
                  <span className="compare-label">Current Configuration</span>
                  <strong className="mono">{rec.current_config.instance_type}</strong>
                  <div className="compare-specs">
                    <span>{rec.current_config.vcpu} vCPU · {rec.current_config.ram_gb} GB RAM</span>
                    <span>Peak: {rec.current_config.peak_cpu_pct}% CPU / {rec.current_config.peak_ram_pct}% RAM</span>
                  </div>
                  <div className="compare-cost mono">${rec.current_config.monthly_cost.toFixed(2)}/mo</div>
                </div>

                <div className="compare-arrow">
                  <ArrowRightIcon size={20} />
                </div>

                <div className="compare-col target">
                  <span className="compare-label">Recommended Configuration</span>
                  <strong className="mono green-text">{rec.recommended_config.instance_type}</strong>
                  <div className="compare-specs">
                    <span>{rec.recommended_config.vcpu} vCPU · {rec.recommended_config.ram_gb} GB RAM</span>
                    <span>
                      Projected Peak: {rec.recommended_config.projected_peak_cpu_pct}% CPU / {rec.recommended_config.projected_peak_ram_pct}% RAM
                    </span>
                  </div>
                  <div className="compare-cost mono green-text">${rec.recommended_config.monthly_cost.toFixed(2)}/mo</div>
                </div>
              </div>

              {/* Why generated */}
              <div className="why-box">
                <div className="why-label">
                  <SparklesIcon size={14} /> Why AI generated this recommendation
                </div>
                <p>{rec.why_explanation}</p>
              </div>

              <div className="rec-card-foot">
                <div className="savings-pill">
                  <span>Estimated Impact:</span>
                  {isPositive ? (
                    <strong className="mono green-text">
                      Save ${rec.monthly_savings.toFixed(2)}/mo (${rec.annual_savings.toFixed(2)}/yr)
                    </strong>
                  ) : (
                    <strong className="mono amber-text">
                      +${Math.abs(rec.monthly_savings).toFixed(2)}/mo (Prevents SLA outage)
                    </strong>
                  )}
                </div>

                <div className="rec-actions">
                  {rec.status === 'pending_admin_approval' ? (
                    <button className="btn-primary" onClick={() => openApproval(rec)}>
                      <ShieldIcon size={15} /> Review &amp; Approve
                    </button>
                  ) : (
                    <button
                      className="btn-ghost btn-sm"
                      onClick={() =>
                        onDecision(rec.rec_id, {
                          decision: 'reset',
                          admin_name: adminName,
                          comment: 'Reopened for review',
                          confirm_guard: false,
                        })
                      }
                    >
                      Reopen Review
                    </button>
                  )}
                </div>
              </div>
            </article>
          );
        })}
      </div>

      {/* Audit Log */}
      <section className="card">
        <div className="card-header">
          <div>
            <h3>Administrator Approval Audit Log</h3>
            <p className="card-sub">Every cloud optimization decision is logged with administrator identity &amp; execution scope</p>
          </div>
        </div>
        {auditLog.length === 0 ? (
          <div className="empty-box">No administrator decisions recorded yet. Approve or reject a recommendation above to test governance.</div>
        ) : (
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Audit ID</th>
                  <th>Timestamp</th>
                  <th>Rec / Server</th>
                  <th>Decision</th>
                  <th>Administrator</th>
                  <th>Impact</th>
                  <th>Execution Scope</th>
                </tr>
              </thead>
              <tbody>
                {auditLog.map((entry) => (
                  <tr key={entry.audit_id}>
                    <td className="mono">{entry.audit_id}</td>
                    <td className="mono">{entry.timestamp.slice(0, 19).replace('T', ' ')}Z</td>
                    <td>
                      <strong>{entry.rec_id}</strong> · {entry.server_name}
                    </td>
                    <td>
                      <span className={`badge ${entry.action === 'APPROVE' ? 'badge-green' : 'badge-amber'}`}>
                        {entry.action}
                      </span>
                    </td>
                    <td>{entry.admin_name}</td>
                    <td className="mono">${entry.monthly_impact.toFixed(2)}/mo</td>
                    <td className="cell-sub">{entry.execution_target}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Admin Approval Modal */}
      {modalRec && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card">
            <div className="modal-head">
              <h3>
                <ShieldIcon size={18} /> Administrator Approval Required
              </h3>
              <button className="btn-ghost btn-sm" onClick={() => setModalRec(null)}>
                Close
              </button>
            </div>
            <p className="modal-sub">
              Reviewing <strong>{modalRec.rec_id}</strong> for <strong>{modalRec.server_name}</strong>:
            </p>
            <div className="modal-diff mono">
              {modalRec.current_config.instance_type} (${modalRec.current_config.monthly_cost.toFixed(2)}/mo) →{' '}
              {modalRec.recommended_config.instance_type} (${modalRec.recommended_config.monthly_cost.toFixed(2)}/mo)
            </div>

            <div className="form-group">
              <label htmlFor="admin-name">Administrator Name</label>
              <input
                id="admin-name"
                type="text"
                className="text-input full"
                value={adminName}
                onChange={(e) => setAdminName(e.target.value)}
              />
            </div>

            <div className="form-group">
              <label htmlFor="admin-note">Audit Note (optional)</label>
              <input
                id="admin-note"
                type="text"
                className="text-input full"
                placeholder="e.g., Verified peak CPU headroom during hackathon demo"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
              />
            </div>

            <label className="checkbox-row">
              <input
                type="checkbox"
                checked={confirmGuard}
                onChange={(e) => setConfirmGuard(e.target.checked)}
              />
              <span>
                I confirm administrator sign-off. Apply this change to the <strong>Simulation Sandbox</strong> only (real AWS resources remain protected).
              </span>
            </label>

            {error && <div className="error-banner">{error}</div>}

            <div className="modal-actions">
              <button
                className="btn-ghost"
                disabled={submitting}
                onClick={() => submitDecision('reject')}
              >
                Reject Recommendation
              </button>
              <button
                className="btn-primary"
                disabled={submitting}
                onClick={() => submitDecision('approve')}
              >
                {submitting ? 'Applying...' : 'Approve & Apply in Sandbox'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
