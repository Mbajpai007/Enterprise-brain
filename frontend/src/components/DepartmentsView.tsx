import { useState, useEffect } from 'react';
import { api } from '../api';
import type { Department, User } from '../api';
import { Building2, Users, Crown, ArrowRight, Plus, X, CheckCircle2 } from 'lucide-react';

interface DepartmentsViewProps {
  onSelectEmployeeForGraph: (userId: string) => void;
}

export const DepartmentsView: React.FC<DepartmentsViewProps> = ({
  onSelectEmployeeForGraph,
}) => {
  const [departments, setDepartments] = useState<Department[]>([]);
  const [selectedDept, setSelectedDept] = useState<Department | null>(null);
  const [members, setMembers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMembers, setLoadingMembers] = useState(false);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadDepartments = async () => {
    setLoading(true);
    try {
      const data = await api.getDepartments();
      setDepartments(data);
      if (data.length > 0 && !selectedDept) {
        loadDeptMembers(data[0]);
      }
    } catch (err) {
      console.error('Failed to load departments:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDepartments();
  }, []);

  const handleCreateDept = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const created = await api.createDepartment({
        name: newName.trim(),
        description: newDesc.trim() || undefined,
      });
      setIsAddOpen(false);
      setNewName('');
      setNewDesc('');
      setNotice(`Created department "${created.name}" & synced to Neo4j!`);
      setTimeout(() => setNotice(null), 4000);
      await loadDepartments();
      loadDeptMembers(created);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to create department');
    } finally {
      setSubmitting(false);
    }
  };

  const loadDeptMembers = async (dept: Department) => {
    setSelectedDept(dept);
    setLoadingMembers(true);
    try {
      const data = await api.getDepartmentMembers(dept.id);
      setMembers(data);
    } catch (err) {
      console.error('Failed to load department members:', err);
    } finally {
      setLoadingMembers(false);
    }
  };

  return (
    <div className="departments-container">
      {notice && (
        <div className="notification-toast">
          <CheckCircle2 size={16} className="text-emerald" />
          <span>{notice}</span>
        </div>
      )}

      {/* Header */}
      <div className="departments-header glass-panel" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div>
          <h2>Enterprise Departments & Org Units</h2>
          <p>Organizational divisions, departmental leadership, and team distribution.</p>
        </div>
        <button onClick={() => { setErrorMsg(null); setIsAddOpen(true); }} className="btn-primary">
          <Plus size={16} />
          <span>Add Department</span>
        </button>
      </div>

      <div className="departments-grid">
        {/* Left Column: Department Cards */}
        <div className="dept-cards-col">
          {loading ? (
            <div className="skeleton-loader">Loading departments...</div>
          ) : (
            departments.map((dept) => (
              <div
                key={dept.id}
                onClick={() => loadDeptMembers(dept)}
                className={`dept-card glass-panel ${selectedDept?.id === dept.id ? 'dept-card-active' : ''}`}
              >
                <div className="dept-card-top">
                  <div className="dept-icon-wrapper">
                    <Building2 size={22} className="dept-icon" />
                  </div>
                  <div className="dept-meta-count">
                    <Users size={14} />
                    <span>{dept.employee_count} Members</span>
                  </div>
                </div>

                <h3 className="dept-name">{dept.name}</h3>
                <p className="dept-desc">{dept.description || 'Organizational business unit'}</p>

                {dept.manager_name && (
                  <div className="dept-manager-row">
                    <Crown size={14} className="crown-icon" />
                    <span>Lead: <strong>{dept.manager_name}</strong></span>
                  </div>
                )}
              </div>
            ))
          )}
        </div>

        {/* Right Column: Department Member Roster */}
        <div className="dept-members-col glass-panel">
          {selectedDept ? (
            <>
              <div className="dept-detail-header">
                <div>
                  <h3 className="dept-detail-title">{selectedDept.name} Department</h3>
                  <p className="dept-detail-sub">
                    {members.length} active employees reporting within this unit.
                  </p>
                </div>
              </div>

              <div className="members-list">
                {loadingMembers ? (
                  <div className="skeleton-loader">Loading members...</div>
                ) : members.length === 0 ? (
                  <div className="empty-message">No members found in this department.</div>
                ) : (
                  members.map((m) => (
                    <div key={m.id} className="member-row-item">
                      <div className="member-avatar">
                        {m.name.split(' ').map((n) => n[0]).join('')}
                      </div>

                      <div className="member-info">
                        <div className="member-name-row">
                          <span className="member-name">{m.name}</span>
                          <span className={`role-badge role-${m.role.toLowerCase()}`}>
                            {m.role}
                          </span>
                        </div>
                        <div className="member-title">{m.job_title}</div>
                        <div className="member-email">{m.email}</div>
                      </div>

                      <button
                        onClick={() => onSelectEmployeeForGraph(m.id)}
                        className="member-graph-btn"
                        title="View employee in knowledge graph"
                      >
                        Graph <ArrowRight size={13} />
                      </button>
                    </div>
                  ))
                )}
              </div>
            </>
          ) : (
            <div className="empty-selection">Select a department to view team members</div>
          )}
        </div>
      </div>

      {isAddOpen && (
        <div className="modal-backdrop">
          <div className="modal-box modal-md">
            <div className="modal-header">
              <h3>Add Department</h3>
              <button onClick={() => setIsAddOpen(false)} className="modal-close-btn">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCreateDept} className="ingest-form">
              {errorMsg && <div className="login-error-banner">{errorMsg}</div>}
              <div className="form-group">
                <label className="form-label">Department Name *</label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. AI Research & Engineering"
                  className="form-input"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Description</label>
                <textarea
                  rows={3}
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="Core mission and responsibilities..."
                  className="form-textarea"
                />
              </div>
              <div className="modal-footer">
                <button type="button" onClick={() => setIsAddOpen(false)} className="btn-cancel">
                  Cancel
                </button>
                <button type="submit" disabled={submitting || !newName.trim()} className="btn-primary">
                  <Plus size={15} />
                  <span>{submitting ? 'Creating...' : 'Create Department'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
