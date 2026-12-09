import { useState, useEffect } from 'react';
import { api } from '../api';
import type { Project, ProjectDetail, User } from '../api';
import { Users, Calendar, ArrowRight, Plus, X, CheckCircle2, UserPlus } from 'lucide-react';

interface ProjectsViewProps {
  onSelectEmployeeForGraph: (userId: string) => void;
}

export const ProjectsView: React.FC<ProjectsViewProps> = ({
  onSelectEmployeeForGraph,
}) => {
  const [projects, setProjects] = useState<Project[]>([]);
  const [selectedProject, setSelectedProject] = useState<ProjectDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [loadingDetail, setLoadingDetail] = useState(false);
  const [filterStatus, setFilterStatus] = useState<string>('ALL');
  const [allUsers, setAllUsers] = useState<User[]>([]);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newDesc, setNewDesc] = useState('');
  const [newStatus, setNewStatus] = useState<'PLANNING' | 'ACTIVE' | 'COMPLETED' | 'ON_HOLD'>('ACTIVE');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  // Assign member state
  const [assignUserId, setAssignUserId] = useState('');
  const [assignRole, setAssignRole] = useState('Contributor');
  const [assigning, setAssigning] = useState(false);

  const loadProjects = async () => {
    setLoading(true);
    const statusParam = filterStatus === 'ALL' ? undefined : filterStatus;
    try {
      const [data, usersData] = await Promise.all([
        api.getProjects(statusParam),
        api.getUsers({ limit: 100 }).catch(() => []),
      ]);
      setProjects(data);
      setAllUsers(usersData);
      if (data.length > 0 && !selectedProject) {
        loadProjectDetail(data[0].id);
      }
    } catch (err) {
      console.error('Failed to load projects:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadProjects();
  }, [filterStatus]);

  const showNotice = (msg: string) => {
    setNotice(msg);
    setTimeout(() => setNotice(null), 4000);
  };

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const created = await api.createProject({
        name: newName.trim(),
        description: newDesc.trim() || undefined,
        status: newStatus,
      });
      setIsAddOpen(false);
      setNewName('');
      setNewDesc('');
      showNotice(`Created project "${created.name}" & synced to Neo4j!`);
      await loadProjects();
      await loadProjectDetail(created.id);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to create project');
    } finally {
      setSubmitting(false);
    }
  };

  const handleAssignMember = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedProject || !assignUserId) return;
    setAssigning(true);
    try {
      await api.assignProjectMember(selectedProject.id, {
        user_id: assignUserId,
        role_in_project: assignRole.trim() || 'Contributor',
      });
      setAssignUserId('');
      showNotice(`Assigned member to "${selectedProject.name}" & linked in Neo4j!`);
      await loadProjects();
      await loadProjectDetail(selectedProject.id);
    } catch (err: any) {
      showNotice(`Assignment failed: ${err.message}`);
    } finally {
      setAssigning(false);
    }
  };

  const loadProjectDetail = async (id: string) => {
    setLoadingDetail(true);
    try {
      const detail = await api.getProjectDetail(id);
      setSelectedProject(detail);
    } catch (err) {
      console.error('Failed to load project detail:', err);
    } finally {
      setLoadingDetail(false);
    }
  };

  const getStatusClass = (status: string) => {
    switch (status) {
      case 'ACTIVE': return 'status-active';
      case 'PLANNING': return 'status-planning';
      case 'COMPLETED': return 'status-completed';
      case 'ON_HOLD': return 'status-hold';
      default: return '';
    }
  };

  return (
    <div className="projects-container">
      {notice && (
        <div className="notification-toast">
          <CheckCircle2 size={16} className="text-emerald" />
          <span>{notice}</span>
        </div>
      )}

      {/* Header */}
      <div className="projects-header glass-panel">
        <div>
          <h2>Enterprise Strategic Projects</h2>
          <p>Cross-functional teams, roadmap alignment, and resource allocations.</p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          <div className="status-filters">
            {['ALL', 'ACTIVE', 'PLANNING', 'COMPLETED', 'ON_HOLD'].map((st) => (
              <button
                key={st}
                onClick={() => setFilterStatus(st)}
                className={`status-filter-btn ${filterStatus === st ? 'status-filter-active' : ''}`}
              >
                {st.replace('_', ' ')}
              </button>
            ))}
          </div>
          <button onClick={() => { setErrorMsg(null); setIsAddOpen(true); }} className="btn-primary">
            <Plus size={15} />
            <span>Add Project</span>
          </button>
        </div>
      </div>

      {/* Main Grid: Projects List on Left, Selected Team Roster on Right */}
      <div className="projects-grid">
        {/* Left Column: Projects */}
        <div className="projects-list-col">
          {loading ? (
            <div className="skeleton-loader">Loading projects...</div>
          ) : projects.length === 0 ? (
            <div className="empty-message glass-panel">No projects found.</div>
          ) : (
            projects.map((proj) => (
              <div
                key={proj.id}
                onClick={() => loadProjectDetail(proj.id)}
                className={`project-card glass-panel ${selectedProject?.id === proj.id ? 'project-card-active' : ''}`}
              >
                <div className="proj-card-header">
                  <h4 className="proj-name">{proj.name}</h4>
                  <span className={`status-badge ${getStatusClass(proj.status)}`}>
                    {proj.status}
                  </span>
                </div>

                <p className="proj-desc">{proj.description || 'Enterprise project initiatives'}</p>

                <div className="proj-card-meta">
                  <div className="meta-badge">
                    <Users size={14} />
                    <span>{proj.member_count} Members</span>
                  </div>
                  {proj.start_date && (
                    <div className="meta-badge">
                      <Calendar size={14} />
                      <span>{new Date(proj.start_date).toLocaleDateString()}</span>
                    </div>
                  )}
                </div>
              </div>
            ))
          )}
        </div>

        {/* Right Column: Project Team Roster */}
        <div className="project-detail-col glass-panel">
          {selectedProject ? (
            <>
              <div className="detail-header">
                <div>
                  <div className="detail-status-row">
                    <span className={`status-badge ${getStatusClass(selectedProject.status)}`}>
                      {selectedProject.status}
                    </span>
                  </div>
                  <h3 className="detail-title">{selectedProject.name}</h3>
                  <p className="detail-desc">{selectedProject.description}</p>
                </div>
              </div>

              <div className="roster-section">
                <h4 className="roster-title">
                  Allocated Team Members ({selectedProject.members.length})
                </h4>

                {/* Quick Assign Member Row */}
                {allUsers.length > 0 && (
                  <form
                    onSubmit={handleAssignMember}
                    style={{
                      display: 'flex',
                      gap: '8px',
                      marginBottom: '12px',
                      flexWrap: 'wrap',
                    }}
                  >
                    <select
                      value={assignUserId}
                      onChange={(e) => setAssignUserId(e.target.value)}
                      className="form-select"
                      style={{ flex: 2, minWidth: '160px', padding: '7px 10px', fontSize: '0.8rem' }}
                    >
                      <option value="">Select employee to assign...</option>
                      {allUsers.map((u) => (
                        <option key={u.id} value={u.id}>
                          {u.name} ({u.job_title || u.role})
                        </option>
                      ))}
                    </select>
                    <select
                      value={assignRole}
                      onChange={(e) => setAssignRole(e.target.value)}
                      className="form-select"
                      style={{ flex: 1, minWidth: '110px', padding: '7px 10px', fontSize: '0.8rem' }}
                    >
                      <option value="Lead">Lead</option>
                      <option value="Architect">Architect</option>
                      <option value="Contributor">Contributor</option>
                    </select>
                    <button
                      type="submit"
                      disabled={assigning || !assignUserId}
                      className="btn-secondary"
                      style={{ padding: '7px 12px', fontSize: '0.8rem' }}
                    >
                      <UserPlus size={14} />
                      <span>{assigning ? 'Adding...' : 'Assign'}</span>
                    </button>
                  </form>
                )}

                {loadingDetail ? (
                  <div className="skeleton-loader">Loading team roster...</div>
                ) : (
                  <div className="roster-list">
                    {selectedProject.members.map((m) => (
                      <div key={m.user_id} className="roster-item">
                        <div className="roster-avatar">
                          {m.name.split(' ').map((n) => n[0]).join('')}
                        </div>

                        <div className="roster-info">
                          <div className="roster-name-row">
                            <span className="roster-name">{m.name}</span>
                            <span className={`role-badge ${m.role_in_project === 'Lead' ? 'role-lead' : 'role-contributor'}`}>
                              {m.role_in_project}
                            </span>
                          </div>
                          <div className="roster-title-text">{m.job_title}</div>
                          <div className="roster-email">{m.email}</div>
                        </div>

                        <button
                          onClick={() => onSelectEmployeeForGraph(m.user_id)}
                          className="roster-graph-btn"
                          title="View this member in knowledge graph"
                        >
                          Graph <ArrowRight size={13} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : (
            <div className="empty-selection">Select a project to inspect team allocation</div>
          )}
        </div>
      </div>

      {isAddOpen && (
        <div className="modal-backdrop">
          <div className="modal-box modal-md">
            <div className="modal-header">
              <h3>Add Strategic Project</h3>
              <button onClick={() => setIsAddOpen(false)} className="modal-close-btn">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCreateProject} className="ingest-form">
              {errorMsg && <div className="login-error-banner">{errorMsg}</div>}
              <div className="form-group">
                <label className="form-label">Project Name *</label>
                <input
                  type="text"
                  required
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  placeholder="e.g. Project Apollo"
                  className="form-input"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Status</label>
                <select
                  value={newStatus}
                  onChange={(e) => setNewStatus(e.target.value as any)}
                  className="form-select"
                >
                  <option value="ACTIVE">ACTIVE</option>
                  <option value="PLANNING">PLANNING</option>
                  <option value="ON_HOLD">ON_HOLD</option>
                  <option value="COMPLETED">COMPLETED</option>
                </select>
              </div>
              <div className="form-group">
                <label className="form-label">Description</label>
                <textarea
                  rows={3}
                  value={newDesc}
                  onChange={(e) => setNewDesc(e.target.value)}
                  placeholder="Deliverables, technical scope, and target milestones..."
                  className="form-textarea"
                />
              </div>
              <div className="modal-footer">
                <button type="button" onClick={() => setIsAddOpen(false)} className="btn-cancel">
                  Cancel
                </button>
                <button type="submit" disabled={submitting || !newName.trim()} className="btn-primary">
                  <Plus size={15} />
                  <span>{submitting ? 'Creating...' : 'Create Project'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
