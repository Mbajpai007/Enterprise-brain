import { useState, useEffect } from 'react';
import { api } from '../api';
import type { Skill, SkillExpert } from '../api';
import { Search, Sparkles, Clock, ArrowRight, ExternalLink, Plus, X, CheckCircle2 } from 'lucide-react';

interface TalentFinderProps {
  onSelectEmployeeForGraph: (userId: string) => void;
  onSelectSkillForGraph: (skillId: string) => void;
}

const CATEGORIES = ['All', 'AI/ML', 'Backend', 'Data', 'Frontend', 'DevOps'];

export const TalentFinder: React.FC<TalentFinderProps> = ({
  onSelectEmployeeForGraph,
  onSelectSkillForGraph,
}) => {
  const [skills, setSkills] = useState<Skill[]>([]);
  const [selectedSkill, setSelectedSkill] = useState<Skill | null>(null);
  const [experts, setExperts] = useState<SkillExpert[]>([]);
  const [loadingSkills, setLoadingSkills] = useState(true);
  const [loadingExperts, setLoadingExperts] = useState(false);
  const [selectedCategory, setSelectedCategory] = useState('All');
  const [searchQuery, setSearchQuery] = useState('');
  const [minProficiency, setMinProficiency] = useState(1);
  const [isAddOpen, setIsAddOpen] = useState(false);
  const [newSkillName, setNewSkillName] = useState('');
  const [newSkillCategory, setNewSkillCategory] = useState('AI/ML');
  const [submitting, setSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadSkills = async () => {
    setLoadingSkills(true);
    const categoryParam = selectedCategory === 'All' ? undefined : selectedCategory;
    try {
      const data = await api.getSkills(categoryParam);
      setSkills(data);
      if (data.length > 0 && !selectedSkill) {
        setSelectedSkill(data[0]);
      }
    } catch (err) {
      console.error('Failed to load skills:', err);
    } finally {
      setLoadingSkills(false);
    }
  };

  // Fetch skills
  useEffect(() => {
    loadSkills();
  }, [selectedCategory]);

  const handleCreateSkill = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSkillName.trim()) return;
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const created = await api.createSkill({
        name: newSkillName.trim(),
        category: newSkillCategory,
      });
      setIsAddOpen(false);
      setNewSkillName('');
      setNotice(`Added skill "${created.name}" & synced to Neo4j!`);
      setTimeout(() => setNotice(null), 4000);
      await loadSkills();
      setSelectedSkill(created);
    } catch (err: any) {
      setErrorMsg(err.message || 'Failed to create skill');
    } finally {
      setSubmitting(false);
    }
  };

  // Fetch experts when selectedSkill or minProficiency changes
  useEffect(() => {
    if (!selectedSkill) return;
    setLoadingExperts(true);
    api.getSkillExperts(selectedSkill.id, minProficiency)
      .then(setExperts)
      .catch((err) => console.error('Failed to load experts:', err))
      .finally(() => setLoadingExperts(false));
  }, [selectedSkill, minProficiency]);

  const filteredSkills = skills.filter((s) =>
    s.name.toLowerCase().includes(searchQuery.toLowerCase())
  );

  const getProficiencyBadge = (level: number) => {
    switch (level) {
      case 3:
        return <span className="badge-expert">Level 3 • Expert</span>;
      case 2:
        return <span className="badge-intermediate">Level 2 • Proficient</span>;
      default:
        return <span className="badge-beginner">Level 1 • Beginner</span>;
    }
  };

  return (
    <div className="talent-finder-container">
      {notice && (
        <div className="notification-toast">
          <CheckCircle2 size={16} className="text-emerald" />
          <span>{notice}</span>
        </div>
      )}

      {/* Search Header */}
      <div className="talent-header glass-panel">
        <div className="talent-header-content">
          <div className="talent-badge">
            <Sparkles size={14} /> AI Talent Locator
          </div>
          <h2>Find Enterprise Skill Experts</h2>
          <p>
            Locate internal team members with proven skills and experience across projects.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
          {/* Category Pills */}
          <div className="category-pills">
            {CATEGORIES.map((cat) => (
              <button
                key={cat}
                onClick={() => setSelectedCategory(cat)}
                className={`category-pill ${selectedCategory === cat ? 'category-pill-active' : ''}`}
              >
                {cat}
              </button>
            ))}
          </div>
          <button onClick={() => { setErrorMsg(null); setIsAddOpen(true); }} className="btn-primary">
            <Plus size={15} />
            <span>Add Skill</span>
          </button>
        </div>
      </div>

      {/* Main Grid: Skills List on Left, Experts on Right */}
      <div className="talent-grid">
        {/* Left Column: Skill Selector */}
        <div className="skills-sidebar glass-panel">
          <div className="search-box">
            <Search size={16} className="search-icon" />
            <input
              type="text"
              placeholder="Search skills (e.g. Python, RAG, Neo4j)..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="search-input"
            />
          </div>

          <div className="skills-list">
            {loadingSkills ? (
              <div className="skeleton-loader">Loading skills...</div>
            ) : filteredSkills.length === 0 ? (
              <div className="empty-message">No matching skills found.</div>
            ) : (
              filteredSkills.map((skill) => (
                <div
                  key={skill.id}
                  onClick={() => setSelectedSkill(skill)}
                  className={`skill-list-card ${selectedSkill?.id === skill.id ? 'skill-card-active' : ''}`}
                >
                  <div className="skill-info">
                    <span className="skill-name">{skill.name}</span>
                    <span className="skill-cat">{skill.category}</span>
                  </div>
                  <div className="skill-count-badge">
                    {skill.employee_count} {skill.employee_count === 1 ? 'person' : 'people'}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Right Column: Ranked Experts */}
        <div className="experts-panel glass-panel">
          {selectedSkill ? (
            <>
              <div className="experts-header">
                <div>
                  <div className="skill-category-tag">{selectedSkill.category}</div>
                  <h3 className="experts-title">
                    Top Talent in <span className="highlight-text">{selectedSkill.name}</span>
                  </h3>
                  <p className="experts-sub">
                    {experts.length} matching employee{experts.length === 1 ? '' : 's'} identified in the knowledge graph.
                  </p>
                </div>

                <div className="proficiency-filter">
                  <span className="filter-text">Min Level:</span>
                  <div className="proficiency-buttons">
                    {[1, 2, 3].map((lvl) => (
                      <button
                        key={lvl}
                        onClick={() => setMinProficiency(lvl)}
                        className={`prof-btn ${minProficiency === lvl ? 'prof-btn-active' : ''}`}
                      >
                        {lvl === 3 ? 'Expert (3)' : lvl === 2 ? 'Mid+ (2)' : 'All (1+)'}
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {/* View Skill In Graph Button */}
              <div className="skill-graph-action-banner">
                <span>Explore the full {selectedSkill.name} network in Neo4j</span>
                <button
                  onClick={() => onSelectSkillForGraph(selectedSkill.id)}
                  className="view-graph-btn"
                >
                  <ExternalLink size={14} /> Open Skill Subgraph
                </button>
              </div>

              {/* Experts Roster */}
              <div className="experts-list">
                {loadingExperts ? (
                  <div className="skeleton-loader">Finding expert rankings...</div>
                ) : experts.length === 0 ? (
                  <div className="empty-message">No employees found matching this criteria.</div>
                ) : (
                  experts.map((exp, idx) => (
                    <div key={exp.user_id} className="expert-card">
                      <div className="expert-rank">#{idx + 1}</div>
                      
                      <div className="expert-avatar">
                        {exp.name.split(' ').map((n) => n[0]).join('')}
                      </div>

                      <div className="expert-main-info">
                        <div className="expert-name-row">
                          <span className="expert-name">{exp.name}</span>
                          {getProficiencyBadge(exp.proficiency_level)}
                        </div>
                        <div className="expert-title">
                          {exp.job_title || 'Software Engineer'} • <span className="expert-dept">{exp.department_name}</span>
                        </div>
                        <div className="expert-email">{exp.email}</div>
                      </div>

                      <div className="expert-metrics">
                        <div className="metric-item">
                          <Clock size={14} className="metric-icon" />
                          <span><strong>{exp.years_experience}</strong> yrs exp</span>
                        </div>
                        <button
                          onClick={() => onSelectEmployeeForGraph(exp.user_id)}
                          className="graph-link-btn"
                          title="View this employee's knowledge graph"
                        >
                          Graph <ArrowRight size={14} />
                        </button>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </>
          ) : (
            <div className="empty-selection">Select a skill to view experts</div>
          )}
        </div>
      </div>

      {isAddOpen && (
        <div className="modal-backdrop">
          <div className="modal-box modal-md">
            <div className="modal-header">
              <h3>Add Skill to Ontology</h3>
              <button onClick={() => setIsAddOpen(false)} className="modal-close-btn">
                <X size={18} />
              </button>
            </div>
            <form onSubmit={handleCreateSkill} className="ingest-form">
              {errorMsg && <div className="login-error-banner">{errorMsg}</div>}
              <div className="form-group">
                <label className="form-label">Skill Name *</label>
                <input
                  type="text"
                  required
                  value={newSkillName}
                  onChange={(e) => setNewSkillName(e.target.value)}
                  placeholder="e.g. LangGraph, Kubernetes, Neo4j"
                  className="form-input"
                />
              </div>
              <div className="form-group">
                <label className="form-label">Category *</label>
                <select
                  value={newSkillCategory}
                  onChange={(e) => setNewSkillCategory(e.target.value)}
                  className="form-select"
                >
                  <option value="AI/ML">AI/ML</option>
                  <option value="Backend">Backend</option>
                  <option value="Data">Data</option>
                  <option value="Frontend">Frontend</option>
                  <option value="DevOps">DevOps</option>
                  <option value="Product">Product</option>
                </select>
              </div>
              <div className="modal-footer">
                <button type="button" onClick={() => setIsAddOpen(false)} className="btn-cancel">
                  Cancel
                </button>
                <button type="submit" disabled={submitting || !newSkillName.trim()} className="btn-primary">
                  <Plus size={15} />
                  <span>{submitting ? 'Adding...' : 'Create Skill'}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
