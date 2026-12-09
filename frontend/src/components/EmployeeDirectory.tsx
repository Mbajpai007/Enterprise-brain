import { useState, useEffect } from 'react';
import { api } from '../api';
import type { User, UserDetail, Department, Skill } from '../api';
import { Search, Building, X, ExternalLink, ShieldAlert, ShieldCheck, Upload, UserPlus, CheckCircle2 } from 'lucide-react';

interface EmployeeDirectoryProps {
  onSelectEmployeeForGraph: (userId: string) => void;
}

export const EmployeeDirectory: React.FC<EmployeeDirectoryProps> = ({
  onSelectEmployeeForGraph,
}) => {
  const [users, setUsers] = useState<User[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [skills, setSkills] = useState<Skill[]>([]);
  const [selectedDept, setSelectedDept] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [loading, setLoading] = useState(true);
  const [selectedUserDetail, setSelectedUserDetail] = useState<UserDetail | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [importingCsv, setImportingCsv] = useState(false);

  // Add Employee Modal state
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [empName, setEmpName] = useState('');
  const [empEmail, setEmpEmail] = useState('');
  const [empPassword, setEmpPassword] = useState('Demo@1234');
  const [empRole, setEmpRole] = useState<'EMPLOYEE' | 'MANAGER' | 'ADMIN'>('EMPLOYEE');
  const [empTitle, setEmpTitle] = useState('');
  const [empDeptId, setEmpDeptId] = useState('');
  const [empManagerId, setEmpManagerId] = useState('');
  const [empIncome, setEmpIncome] = useState('9500');
  const [empPerf, setEmpPerf] = useState('3');
  const [empHrNotes, setEmpHrNotes] = useState('');
  const [empSkillId, setEmpSkillId] = useState('');
  const [empSkillProf, setEmpSkillProf] = useState('3');
  const [empSkillYrs, setEmpSkillYrs] = useState('4');
  const [submitting, setSubmitting] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const loadDirectory = async () => {
    setLoading(true);
    try {
      const [deptData, userData, skillData] = await Promise.all([
        api.getDepartments(),
        api.getUsers({ limit: 100 }),
        api.getSkills().catch(() => []),
      ]);
      setDepartments(deptData);
      setUsers(userData);
      setSkills(skillData);
    } catch (err) {
      console.error('Failed to load directory data:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDirectory();
  }, []);

  const showNotice = (msg: string) => {
    setNotice(msg);
    setTimeout(() => setNotice(null), 5000);
  };

  const handleCsvUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setImportingCsv(true);
    try {
      const res = await api.importEmployeesCsv(file);
      showNotice(res.message);
      await loadDirectory();
    } catch (err: any) {
      showNotice(`CSV Import failed: ${err.message}`);
    } finally {
      setImportingCsv(false);
      e.target.value = '';
    }
  };

  const handleCreateEmployee = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!empName.trim() || !empEmail.trim()) return;
    setSubmitting(true);
    setModalError(null);
    try {
      await api.createUser({
        name: empName.trim(),
        email: empEmail.trim(),
        password: empPassword || 'Demo@1234',
        role: empRole,
        job_title: empTitle.trim() || 'Engineer',
        department_id: empDeptId || undefined,
        manager_id: empManagerId || undefined,
        monthly_income: empIncome ? parseInt(empIncome, 10) : undefined,
        performance_rating: empPerf ? parseInt(empPerf, 10) : 3,
        hr_notes: empHrNotes.trim() || undefined,
        skills: empSkillId
          ? [
              {
                skill_id: empSkillId,
                proficiency_level: parseInt(empSkillProf, 10) || 2,
                years_experience: parseInt(empSkillYrs, 10) || 2,
              },
            ]
          : [],
      });
      setIsAddOpen(false);
      setEmpName('');
      setEmpEmail('');
      setEmpTitle('');
      setEmpHrNotes('');
      setEmpSkillId('');
      showNotice(`Added employee "${empName.trim()}" & synced to Neo4j Knowledge Graph!`);
      await loadDirectory();
    } catch (err: any) {
      setModalError(err.message || 'Failed to add employee');
    } finally {
      setSubmitting(false);
    }
  };

  const handleOpenUserModal = async (userId: string) => {
    try {
      const detail = await api.getUserDetail(userId);
      setSelectedUserDetail(detail);
    } catch (err) {
      console.error('Failed to load user detail:', err);
    }
  };

  const filteredUsers = users.filter((u) => {
    const matchesDept = selectedDept === 'all' || u.department_id === selectedDept;
    const matchesQuery =
      u.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      u.email.toLowerCase().includes(searchQuery.toLowerCase()) ||
      (u.job_title && u.job_title.toLowerCase().includes(searchQuery.toLowerCase()));
    return matchesDept && matchesQuery;
  });

  return (
    <div className="directory-container">
      {notice && (
        <div className="notification-toast">
          <CheckCircle2 size={16} className="text-emerald" />
          <span>{notice}</span>
        </div>
      )}

      {/* Search & Filter Header */}
      <div className="directory-header glass-panel">
        <div className="directory-header-text">
          <h2>Enterprise Team Directory</h2>
          <p>Browse team members, upload an organization CSV, or add employees directly to PostgreSQL & Neo4j.</p>
        </div>

        <div className="directory-controls" style={{ flexWrap: 'wrap' }}>
          <div className="search-box">
            <Search size={16} className="search-icon" />
            <input
              type="text"
              placeholder="Search by name, role, or title..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="search-input"
            />
          </div>

          <select
            value={selectedDept}
            onChange={(e) => setSelectedDept(e.target.value)}
            className="dept-select"
          >
            <option value="all">All Departments</option>
            {departments.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name} ({d.employee_count})
              </option>
            ))}
          </select>

          <label className="btn-secondary" style={{ cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
            <Upload size={15} />
            <span>{importingCsv ? 'Importing CSV...' : 'Upload Org CSV'}</span>
            <input
              type="file"
              accept=".csv"
              disabled={importingCsv}
              onChange={handleCsvUpload}
              style={{ display: 'none' }}
            />
          </label>

          <button onClick={() => { setModalError(null); setIsAddOpen(true); }} className="btn-primary">
            <UserPlus size={15} />
            <span>Add Employee</span>
          </button>
        </div>
      </div>

      {/* Directory Grid */}
      {loading ? (
        <div className="skeleton-loader">Loading directory...</div>
      ) : filteredUsers.length === 0 ? (
        <div className="empty-message glass-panel">No team members match your criteria.</div>
      ) : (
        <div className="directory-grid">
          {filteredUsers.map((user) => (
            <div key={user.id} className="employee-card glass-panel">
              <div className="emp-card-top">
                <div className="emp-avatar">
                  {user.name.split(' ').map((n) => n[0]).join('')}
                </div>
                <div className="emp-badge-group">
                  <span className={`role-tag role-${user.role.toLowerCase()}`}>
                    {user.role}
                  </span>
                </div>
              </div>

              <div className="emp-card-body">
                <h4 className="emp-name">{user.name}</h4>
                <div className="emp-job-title">{user.job_title || 'Team Member'}</div>
                <div className="emp-dept-pill">
                  <Building size={13} /> {user.department_name || 'Engineering'}
                </div>
                <div className="emp-email-text">{user.email}</div>
                <div style={{ marginTop: '8px' }}>
                  {user.is_compensation_masked ? (
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '4px',
                        fontSize: '0.68rem',
                        fontWeight: 600,
                        padding: '2px 8px',
                        borderRadius: '4px',
                        background: 'rgba(244, 63, 94, 0.1)',
                        color: '#fb7185',
                        border: '1px solid rgba(244, 63, 94, 0.25)',
                      }}
                      title="Confidential under RBAC SEC-STD-409"
                    >
                      <ShieldAlert size={11} />
                      <span>Compensation Masked (RBAC)</span>
                    </span>
                  ) : (
                    <span
                      style={{
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '4px',
                        fontSize: '0.68rem',
                        fontWeight: 700,
                        padding: '2px 8px',
                        borderRadius: '4px',
                        background: 'rgba(16, 185, 129, 0.12)',
                        color: '#34d399',
                        border: '1px solid rgba(16, 185, 129, 0.3)',
                        fontFamily: 'var(--font-mono)',
                      }}
                      title="Authorized Compensation Clearance"
                    >
                      <ShieldCheck size={11} />
                      <span>${user.monthly_income?.toLocaleString()}/mo</span>
                    </span>
                  )}
                </div>
              </div>

              <div className="emp-card-footer">
                <button
                  onClick={() => handleOpenUserModal(user.id)}
                  className="profile-modal-btn"
                >
                  View Profile
                </button>
                <button
                  onClick={() => onSelectEmployeeForGraph(user.id)}
                  className="icon-graph-btn"
                  title="View in Graph"
                >
                  <ExternalLink size={15} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Profile Detail Modal */}
      {selectedUserDetail && (
        <div className="modal-backdrop" onClick={() => setSelectedUserDetail(null)}>
          <div className="modal-content glass-panel" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <div className="modal-title-group">
                <div className="modal-avatar">
                  {selectedUserDetail.name.split(' ').map((n) => n[0]).join('')}
                </div>
                <div>
                  <h3 className="modal-emp-name">{selectedUserDetail.name}</h3>
                  <div className="modal-emp-title">
                    {selectedUserDetail.job_title} • {selectedUserDetail.department_name}
                  </div>
                  <div className="modal-emp-email">{selectedUserDetail.email}</div>
                </div>
              </div>

              <button
                onClick={() => setSelectedUserDetail(null)}
                className="modal-close-btn"
              >
                <X size={18} />
              </button>
            </div>

            <div className="modal-body">
              {/* Organization Relationships */}
              <div className="modal-section">
                <div className="section-title">Organizational Reporting</div>
                <div className="org-chain">
                  {selectedUserDetail.manager_name && (
                    <div className="chain-item">
                      <span className="chain-label">Reports to Manager:</span>
                      <span className="chain-val">{selectedUserDetail.manager_name}</span>
                    </div>
                  )}
                  <div className="chain-item">
                    <span className="chain-label">Direct Reports:</span>
                    <span className="chain-val">
                      {selectedUserDetail.direct_reports_count} direct team member
                      {selectedUserDetail.direct_reports_count === 1 ? '' : 's'}
                    </span>
                  </div>
                </div>
              </div>

              {/* RBAC Compensation & Appraisal Section (Thesis Challenge #2) */}
              <div className="modal-section">
                <div className="section-title" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>Compensation & Appraisal</span>
                  <span style={{ fontSize: '0.65rem', fontFamily: 'var(--font-mono)', color: 'var(--accent-cyan)' }}>
                    SEC-STD-409
                  </span>
                </div>
                {selectedUserDetail.is_compensation_masked ? (
                  <div
                    style={{
                      background: 'rgba(244, 63, 94, 0.08)',
                      border: '1px solid rgba(244, 63, 94, 0.25)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '10px 14px',
                      display: 'flex',
                      alignItems: 'center',
                      gap: '10px',
                    }}
                  >
                    <ShieldAlert size={20} style={{ color: '#f43f5e', flexShrink: 0 }} />
                    <div>
                      <div style={{ fontSize: '0.8rem', fontWeight: 600, color: '#fecdd3' }}>
                        Restricted under RBAC Privacy Guardrail
                      </div>
                      <div style={{ fontSize: '0.72rem', color: '#fda4af' }}>
                        Private compensation, ratings, and HR appraisal notes are masked for non-management roles.
                      </div>
                    </div>
                  </div>
                ) : (
                  <div
                    style={{
                      background: 'rgba(16, 185, 129, 0.08)',
                      border: '1px solid rgba(16, 185, 129, 0.25)',
                      borderRadius: 'var(--radius-sm)',
                      padding: '10px 14px',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '8px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.8rem' }}>
                      <span style={{ color: 'var(--text-muted)' }}>Monthly Base Salary:</span>
                      <span style={{ fontWeight: 700, color: 'var(--accent-emerald)', fontFamily: 'var(--font-mono)' }}>
                        ${selectedUserDetail.monthly_income?.toLocaleString() || '6,000'}.00 / mo
                      </span>
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: '0.8rem' }}>
                      <span style={{ color: 'var(--text-muted)' }}>Performance Appraisal:</span>
                      <span style={{ fontWeight: 600, color: 'var(--text-primary)' }}>
                        Level {selectedUserDetail.performance_rating || 3} of 4
                      </span>
                    </div>
                    {selectedUserDetail.hr_notes && (
                      <div style={{ borderTop: '1px solid rgba(255, 255, 255, 0.08)', paddingTop: '6px' }}>
                        <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', display: 'block', marginBottom: '3px' }}>
                          Confidential HR Notes:
                        </span>
                        <p style={{ fontSize: '0.74rem', fontStyle: 'italic', color: '#cbd5e1', margin: 0 }}>
                          "{selectedUserDetail.hr_notes}"
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Skills breakdown */}
              <div className="modal-section">
                <div className="section-title">Verified Skills & Proficiencies</div>
                <div className="skills-badge-list">
                  {selectedUserDetail.skills.map((s) => (
                    <div key={s.skill_id} className="skill-chip">
                      <span className="chip-name">{s.skill_name}</span>
                      <span className="chip-stars">
                        {'★'.repeat(s.proficiency_level)}
                        {'☆'.repeat(3 - s.proficiency_level)}
                      </span>
                      <span className="chip-exp">{s.years_experience}y</span>
                    </div>
                  ))}
                </div>
              </div>

              {/* Projects */}
              <div className="modal-section">
                <div className="section-title">Active Project Assignments</div>
                <div className="projects-mini-list">
                  {selectedUserDetail.projects.length === 0 ? (
                    <div className="empty-sub">No current project assignments</div>
                  ) : (
                    selectedUserDetail.projects.map((p) => (
                      <div key={p.project_id} className="project-mini-item">
                        <div>
                          <div className="proj-mini-name">{p.project_name}</div>
                          <span className="proj-mini-role">Role: {p.role_in_project}</span>
                        </div>
                        <span className={`status-pill status-${p.status.toLowerCase()}`}>
                          {p.status}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>

            <div className="modal-footer">
              <button
                onClick={() => {
                  const id = selectedUserDetail.id;
                  setSelectedUserDetail(null);
                  onSelectEmployeeForGraph(id);
                }}
                className="modal-action-primary"
              >
                <ExternalLink size={16} /> Explore In Knowledge Graph
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Add Employee Modal */}
      {isAddOpen && (
        <div className="modal-backdrop">
          <div className="modal-box modal-lg">
            <div className="modal-header">
              <div className="modal-header-brand">
                <UserPlus className="text-cyan" size={20} />
                <h3>Add Employee to PostgreSQL & Neo4j</h3>
              </div>
              <button onClick={() => setIsAddOpen(false)} className="modal-close-btn">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCreateEmployee} className="ingest-form">
              {modalError && <div className="login-error-banner">{modalError}</div>}

              <div className="form-row-2">
                <div className="form-group">
                  <label className="form-label">Full Name *</label>
                  <input
                    type="text"
                    required
                    value={empName}
                    onChange={(e) => setEmpName(e.target.value)}
                    placeholder="e.g. Elena Vance"
                    className="form-input"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Work Email *</label>
                  <input
                    type="email"
                    required
                    value={empEmail}
                    onChange={(e) => setEmpEmail(e.target.value)}
                    placeholder="e.g. elena.vance@enterprisebrain.com"
                    className="form-input"
                  />
                </div>
              </div>

              <div className="form-row-3">
                <div className="form-group">
                  <label className="form-label">Role *</label>
                  <select value={empRole} onChange={(e) => setEmpRole(e.target.value as any)} className="form-select">
                    <option value="EMPLOYEE">EMPLOYEE</option>
                    <option value="MANAGER">MANAGER</option>
                    <option value="ADMIN">ADMIN</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Job Title</label>
                  <input
                    type="text"
                    value={empTitle}
                    onChange={(e) => setEmpTitle(e.target.value)}
                    placeholder="e.g. Staff AI Engineer"
                    className="form-input"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Login Password</label>
                  <input
                    type="text"
                    value={empPassword}
                    onChange={(e) => setEmpPassword(e.target.value)}
                    className="form-input"
                  />
                </div>
              </div>

              <div className="form-row-2">
                <div className="form-group">
                  <label className="form-label">Department</label>
                  <select value={empDeptId} onChange={(e) => setEmpDeptId(e.target.value)} className="form-select">
                    <option value="">None / Unassigned</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>{d.name}</option>
                    ))}
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Reports To (Manager)</label>
                  <select value={empManagerId} onChange={(e) => setEmpManagerId(e.target.value)} className="form-select">
                    <option value="">None / Top-level</option>
                    {users.map((u) => (
                      <option key={u.id} value={u.id}>{u.name} ({u.role})</option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="form-row-3">
                <div className="form-group">
                  <label className="form-label">Monthly Salary (USD)</label>
                  <input
                    type="number"
                    value={empIncome}
                    onChange={(e) => setEmpIncome(e.target.value)}
                    placeholder="e.g. 12500"
                    className="form-input"
                  />
                </div>
                <div className="form-group">
                  <label className="form-label">Performance (1-4)</label>
                  <select value={empPerf} onChange={(e) => setEmpPerf(e.target.value)} className="form-select">
                    <option value="4">4 - Outstanding</option>
                    <option value="3">3 - Exceeds</option>
                    <option value="2">2 - Meets</option>
                    <option value="1">1 - Needs Improvement</option>
                  </select>
                </div>
                <div className="form-group">
                  <label className="form-label">Primary Skill (Optional)</label>
                  <select value={empSkillId} onChange={(e) => setEmpSkillId(e.target.value)} className="form-select">
                    <option value="">None</option>
                    {skills.map((s) => (
                      <option key={s.id} value={s.id}>{s.name} ({s.category})</option>
                    ))}
                  </select>
                </div>
              </div>

              {empSkillId && (
                <div className="form-row-2">
                  <div className="form-group">
                    <label className="form-label">Skill Proficiency (1-3)</label>
                    <select value={empSkillProf} onChange={(e) => setEmpSkillProf(e.target.value)} className="form-select">
                      <option value="3">Level 3 - Expert</option>
                      <option value="2">Level 2 - Intermediate</option>
                      <option value="1">Level 1 - Beginner</option>
                    </select>
                  </div>
                  <div className="form-group">
                    <label className="form-label">Years Experience</label>
                    <input
                      type="number"
                      min="0"
                      max="30"
                      value={empSkillYrs}
                      onChange={(e) => setEmpSkillYrs(e.target.value)}
                      className="form-input"
                    />
                  </div>
                </div>
              )}

              <div className="form-group">
                <label className="form-label">Confidential HR Notes (Protected by RBAC)</label>
                <input
                  type="text"
                  value={empHrNotes}
                  onChange={(e) => setEmpHrNotes(e.target.value)}
                  placeholder="e.g. Fast-track for Principal Engineer promotion Q3"
                  className="form-input"
                />
              </div>

              <div className="modal-footer">
                <button type="button" onClick={() => setIsAddOpen(false)} className="btn-cancel">
                  Cancel
                </button>
                <button type="submit" disabled={submitting || !empName.trim() || !empEmail.trim()} className="btn-primary">
                  <UserPlus size={15} />
                  <span>{submitting ? 'Creating...' : 'Create Employee'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
