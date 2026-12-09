import React, { useState, useEffect } from 'react';
import {
  Bot,
  Calendar as CalendarIcon,
  Clock,
  Shield,
  AlertTriangle,
  CheckCircle2,
  Sparkles,
  RefreshCw,
  Plus,
  Trash2,
  Network,
  Layers,
  X,
  Play,
  UserCheck,
  CalendarCheck,
} from 'lucide-react';
import { api } from '../api';
import type {
  CalendarEvent,
  ConflictDetectionResult,
  DailyBriefingResponse,
  EventType,
  EventPriority,
  Project,
  User,
} from '../api';

interface CoordinatorAgentViewProps {
  currentUser: User | null;
}

function toLocalDateTimeInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

export const CoordinatorAgentView: React.FC<CoordinatorAgentViewProps> = ({ currentUser }) => {
  const [events, setEvents] = useState<CalendarEvent[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [briefing, setBriefing] = useState<DailyBriefingResponse | null>(null);
  const [conflictScenario, setConflictScenario] = useState<any | null>(null);
  const [conflictResult, setConflictResult] = useState<ConflictDetectionResult | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [actionLoading, setActionLoading] = useState<boolean>(false);
  const [notification, setNotification] = useState<string | null>(null);

  // New Event Modal
  const [isModalOpen, setIsModalOpen] = useState<boolean>(false);
  const [newTitle, setNewTitle] = useState<string>('');
  const [newDescription, setNewDescription] = useState<string>('');
  const [newType, setNewType] = useState<EventType>('DEEP_WORK');
  const [newPriority, setNewPriority] = useState<EventPriority>('P1_HIGH');
  const [newProjectId, setNewProjectId] = useState<string>('');
  const [newStartTime, setNewStartTime] = useState<string>('');
  const [newEndTime, setNewEndTime] = useState<string>('');
  const [checkConflictOnBook, setCheckConflictOnBook] = useState<boolean>(true);
  const [modalError, setModalError] = useState<string | null>(null);

  useEffect(() => {
    loadData();
  }, [currentUser?.id]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [eventsData, briefingData, projectsData] = await Promise.all([
        api.getCalendarEvents({ user_id: currentUser?.id, days_ahead: 30 }),
        api.getDailyBriefing(currentUser?.id).catch(() => null),
        api.getProjects().catch(() => []),
      ]);
      setEvents(eventsData);
      setBriefing(briefingData);
      setProjects(projectsData);
    } catch (err: any) {
      console.error('Failed to load coordinator agent data:', err);
    } finally {
      setLoading(false);
    }
  };

  const openBookModal = () => {
    const start = new Date();
    start.setMinutes(0, 0, 0);
    start.setHours(start.getHours() + 1);
    const end = new Date(start.getTime() + 60 * 60 * 1000);
    setNewStartTime(toLocalDateTimeInput(start));
    setNewEndTime(toLocalDateTimeInput(end));
    setNewTitle('');
    setNewDescription('');
    setNewProjectId(projects[0]?.id || '');
    setModalError(null);
    setCheckConflictOnBook(true);
    setIsModalOpen(true);
  };

  const showToast = (msg: string) => {
    setNotification(msg);
    setTimeout(() => setNotification(null), 4500);
  };

  // Seed the exact Section 8 Proposal Scenario
  const handleSeedScenario = async () => {
    setLoading(true);
    try {
      const res = await api.seedCalendarScenario();
      setConflictScenario(res.incoming_conflict_scenario);
      setConflictResult(null);
      showToast(res.message);
      await loadData();
    } catch (err: any) {
      showToast(`Seed failed: ${err.message}`);
    } finally {
      setLoading(false);
    }
  };

  // Step 1 & 2: Trigger Conflict Detection & Graph Priority Check
  const handleTriggerConflictSimulation = async () => {
    let scenarioToRun = conflictScenario;

    // Allow live simulation against ANY manually booked Deep Work block (no seed data required!)
    if (!scenarioToRun) {
      const deepWork = events.find((e) => e.event_type === 'DEEP_WORK') || events[0];
      if (!deepWork) {
        showToast('Book a Deep Work slot first using "Book Slot" so the agent has a block to protect.');
        return;
      }
      const startDt = new Date(deepWork.start_time);
      const endDt = new Date(startDt.getTime() + 60 * 60 * 1000);
      scenarioToRun = {
        user_id: deepWork.user_id,
        title: 'Emergency Bug Fix: Production Neo4j Lock Triage',
        description: 'P0 incident triggered live against your booked focus block.',
        event_type: 'EMERGENCY_FIX',
        priority: 'P0_CRITICAL',
        start_time: startDt.toISOString(),
        end_time: endDt.toISOString(),
        project_id: deepWork.project_id || projects[0]?.id || undefined,
      };
      setConflictScenario(scenarioToRun);
    }

    setActionLoading(true);
    try {
      const result = await api.checkCalendarConflict({
        user_id: scenarioToRun.user_id,
        title: scenarioToRun.title,
        start_time: scenarioToRun.start_time,
        end_time: scenarioToRun.end_time,
        event_type: scenarioToRun.event_type,
        priority: scenarioToRun.priority,
        project_id: scenarioToRun.project_id,
        organizer_id: scenarioToRun.organizer_id,
      });
      setConflictResult(result);
      showToast('Coordinator Agent detected conflict and evaluated Graph Priority!');
    } catch (err: any) {
      showToast(`Conflict check error: ${err.message}`);
    } finally {
      setActionLoading(false);
    }
  };

  // Step 3 & 4: Execute the Autonomous Reschedule
  const handleApproveReschedule = async () => {
    if (!conflictResult || !conflictResult.proposed_reschedule_slot) return;

    setActionLoading(true);
    try {
      const slot = conflictResult.proposed_reschedule_slot;
      const res = await api.resolveCalendarConflict({
        event_to_reschedule_id: slot.event_id,
        new_start_time: slot.suggested_start,
        new_end_time: slot.suggested_end,
        incoming_event_data: conflictScenario,
      });

      showToast(`Rescheduled! ${res.message}`);
      setConflictResult(null);
      setConflictScenario(null);
      await loadData();
    } catch (err: any) {
      showToast(`Execution error: ${err.message}`);
    } finally {
      setActionLoading(false);
    }
  };

  const handleDeleteEvent = async (id: string, title: string) => {
    if (!window.confirm(`Delete calendar event "${title}"?`)) return;
    try {
      await api.deleteCalendarEvent(id);
      showToast(`Deleted "${title}"`);
      await loadData();
    } catch (err: any) {
      showToast(`Delete failed: ${err.message}`);
    }
  };

  const handleCreateEvent = async (e: React.FormEvent) => {
    e.preventDefault();
    setModalError(null);

    if (!newTitle.trim() || !newStartTime || !newEndTime) {
      setModalError('Please fill in Title, Start Time, and End Time.');
      return;
    }

    const startDate = new Date(newStartTime);
    const endDate = new Date(newEndTime);
    if (isNaN(startDate.getTime()) || isNaN(endDate.getTime())) {
      setModalError('Invalid start or end date/time.');
      return;
    }
    if (endDate <= startDate) {
      setModalError('End Time must be later than Start Time.');
      return;
    }

    setActionLoading(true);
    try {
      const targetUserId = currentUser?.id || events[0]?.user_id || undefined;
      const payload = {
        user_id: targetUserId,
        title: newTitle.trim(),
        description: newDescription.trim() || undefined,
        event_type: newType,
        priority: newPriority,
        project_id: newProjectId || undefined,
        start_time: startDate.toISOString(),
        end_time: endDate.toISOString(),
      };

      // Check for calendar conflicts with the Coordinator Agent first if enabled
      if (checkConflictOnBook && events.length > 0) {
        const conflictCheck = await api.checkCalendarConflict(payload);
        if (conflictCheck.has_conflict) {
          setConflictScenario(payload);
          setConflictResult(conflictCheck);
          setIsModalOpen(false);
          showToast('Conflict detected! Coordinator Agent prepared a resolution plan below.');
          return;
        }
      }

      await api.createCalendarEvent(payload);

      showToast(`Booked "${newTitle.trim()}" successfully!`);
      setIsModalOpen(false);
      setNewTitle('');
      setNewDescription('');
      await loadData();
    } catch (err: any) {
      setModalError(err.message || 'Could not book slot.');
      showToast(`Booking error: ${err.message}`);
    } finally {
      setActionLoading(false);
    }
  };

  const getEventTypePill = (type: EventType) => {
    switch (type) {
      case 'DEEP_WORK':
        return <span className="type-badge badge-emerald">Protected Deep Work</span>;
      case 'EMERGENCY_FIX':
        return <span className="type-badge badge-rose">P0 Emergency Fix</span>;
      case 'SPRINT_REVIEW':
        return <span className="type-badge badge-cyan">Sprint Review</span>;
      default:
        return <span className="type-badge badge-blue">Meeting</span>;
    }
  };

  const getPriorityPill = (prio: EventPriority) => {
    switch (prio) {
      case 'P0_CRITICAL':
        return <span className="prio-pill prio-p0">P0 Critical</span>;
      case 'P1_HIGH':
        return <span className="prio-pill prio-p1">P1 High</span>;
      case 'P2_MEDIUM':
        return <span className="prio-pill prio-p2">P2 Medium</span>;
      default:
        return <span className="prio-pill prio-p3">P3 Routine</span>;
    }
  };

  return (
    <div className="agent-container">
      {/* Toast Notification */}
      {notification && (
        <div className="notification-toast">
          <CheckCircle2 size={16} className="text-emerald" />
          <span>{notification}</span>
        </div>
      )}

      {/* Header */}
      <div className="agent-header">
        <div>
          <div className="section-eyebrow">
            <Bot size={15} />
            <span>AUTONOMOUS AGENT LAYER (PROPOSAL SECTION 8)</span>
          </div>
          <h1 className="agent-title">
            Autonomous <span className="text-gradient">Coordinator Agent & Calendar</span>
          </h1>
          <p className="agent-subtitle">
            Autonomous Deep Work protection, Graph-Priority conflict resolution, and RAG-powered daily briefings.
          </p>
        </div>

        <div className="agent-header-actions">
          <button
            onClick={handleSeedScenario}
            disabled={loading}
            className="btn-secondary"
            title="Seed Proposal Section 8 scenario (2 PM Deep Work + 4 PM Status + Incoming P0 Conflict)"
          >
            <RefreshCw size={14} className={loading ? 'spin-icon' : ''} />
            <span>Seed Proposal Scenario</span>
          </button>
          <button
            onClick={handleTriggerConflictSimulation}
            disabled={actionLoading || (!conflictScenario && events.length === 0)}
            className="btn-primary"
            title="Simulate an emergency P0 meeting clash against your booked schedule"
          >
            <Play size={14} />
            <span>Simulate P0 Conflict</span>
          </button>
          <button onClick={openBookModal} className="btn-secondary">
            <Plus size={15} />
            <span>Book Slot</span>
          </button>
        </div>
      </div>

      {/* Stats Ribbon */}
      <div className="agent-stats-strip">
        <div className="agent-stat-pill">
          <Shield size={16} className="text-emerald" />
          <div>
            <div className="stat-label">Protected Deep Work Today</div>
            <div className="stat-value">{briefing?.focus_hours_today || 0} Hours (Policy HR-POL-2026-08)</div>
          </div>
        </div>

        <div className="agent-stat-pill">
          <CalendarIcon size={16} className="text-cyan" />
          <div>
            <div className="stat-label">Scheduled Meetings</div>
            <div className="stat-value">{briefing?.meetings_count || events.length} Sessions</div>
          </div>
        </div>

        <div className="agent-stat-pill">
          <Network size={16} className="text-purple" />
          <div>
            <div className="stat-label">Graph Master (Neo4j)</div>
            <div className="stat-value">Active Priority Engine</div>
          </div>
        </div>

        <div className="agent-stat-pill">
          <Bot size={16} className="text-cyan" />
          <div>
            <div className="stat-label">Coordinator Agent Status</div>
            <div className="stat-value text-emerald">● Monitoring Conflicts</div>
          </div>
        </div>
      </div>

      {/* SECTION 8: ACTIVE CONFLICT & AGENT NEGOTIATION CONSOLE */}
      {conflictResult && (
        <div className="conflict-console-card">
          <div className="conflict-card-header">
            <div className="conflict-header-title">
              <AlertTriangle className="text-rose" size={20} />
              <h3>Autonomous Conflict Resolution: Proposal Section 8 Scenario</h3>
            </div>
            <span className="conflict-severity-tag">CLASH DETECTED</span>
          </div>

          <div className="conflict-steps-grid">
            {/* Step 1: Detection */}
            <div className="conflict-step-box">
              <div className="step-num-pill">Step 1: Detection</div>
              <h4 className="step-title">Focus Block Violation Detected</h4>
              <p className="step-desc">
                An organizer scheduled <strong>"{conflictResult.incoming_event?.title}"</strong> during your protected{' '}
                <strong className="text-emerald">{conflictResult.conflicting_event?.title}</strong>.
              </p>
              <div className="conflict-overlap-badge">
                <Clock size={13} />
                <span>
                  Clash window: {new Date(conflictResult.incoming_event?.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                </span>
              </div>
            </div>

            {/* Step 2: The Negotiator & Graph Priority */}
            <div className="conflict-step-box">
              <div className="step-num-pill">Step 2: The Negotiator</div>
              <h4 className="step-title">Graph-Master Priority Check</h4>
              <p className="step-desc">{conflictResult.graph_priority_analysis}</p>
              <div className="graph-decision-pill">
                <Network size={13} className="text-cyan" />
                <span>Priority: P0 Critical &gt; P3 Routine Status Meeting</span>
              </div>
            </div>
          </div>

          {/* Step 3: The Action Dialogue */}
          <div className="agent-dialogue-box">
            <div className="agent-dialogue-header">
              <div className="agent-avatar">
                <Bot size={18} className="text-cyan" />
              </div>
              <span className="agent-name">Coordinator Agent to Meeting Organizer</span>
            </div>
            <p className="agent-speech-text">{conflictResult.negotiation_dialogue}</p>

            {conflictResult.proposed_reschedule_slot && (
              <div className="reschedule-proposal-card">
                <div className="proposal-header">
                  <Sparkles size={14} className="text-cyan" />
                  <span>Proposed Automated Reschedule Plan</span>
                </div>
                <div className="proposal-body">
                  Move <strong>"{conflictResult.proposed_reschedule_slot.event_title}"</strong> →{' '}
                  <span className="text-cyan">
                    {new Date(conflictResult.proposed_reschedule_slot.suggested_start).toLocaleString([], {
                      weekday: 'short',
                      month: 'short',
                      day: 'numeric',
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                </div>
              </div>
            )}
          </div>

          {/* Step 4: The Completion Action */}
          <div className="conflict-actions-footer">
            <button
              onClick={() => setConflictResult(null)}
              className="btn-cancel"
            >
              Protect Deep Work / Decline Fix
            </button>
            <button
              onClick={handleApproveReschedule}
              disabled={actionLoading}
              className="btn-primary btn-execute"
            >
              {actionLoading ? <div className="spinner-small" /> : <CheckCircle2 size={16} />}
              <span>Approve Autonomous Reschedule</span>
            </button>
          </div>
        </div>
      )}

      {/* Main Grid: Schedule Timeline & Morning Briefing */}
      <div className="agent-main-grid">
        {/* Left Column: Visual Calendar & Timeline */}
        <div className="timeline-column">
          <div className="column-header-row">
            <div className="column-title-group">
              <CalendarCheck size={18} className="text-cyan" />
              <h3>Employee Schedule & Protected Blocks</h3>
            </div>
            <button onClick={handleSeedScenario} className="btn-text-action">
              <RefreshCw size={13} />
              <span>Reset Schedule</span>
            </button>
          </div>

          <div className="events-timeline-list">
            {events.length === 0 ? (
              <div className="empty-events-card">
                <CalendarIcon size={36} className="text-muted" />
                <p>No calendar events scheduled yet. Click "Book Slot" to schedule Deep Work or meetings live!</p>
                <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', marginTop: '10px' }}>
                  <button onClick={openBookModal} className="btn-primary">
                    <Plus size={14} />
                    <span>Book First Slot</span>
                  </button>
                  <button onClick={handleSeedScenario} className="btn-secondary">
                    <RefreshCw size={14} />
                    <span>Seed Sample Schedule</span>
                  </button>
                </div>
              </div>
            ) : (
              events.map((ev) => {
                const startTime = new Date(ev.start_time);
                const endTime = new Date(ev.end_time);
                const isDeepWork = ev.event_type === 'DEEP_WORK';
                const isEmergency = ev.event_type === 'EMERGENCY_FIX';

                return (
                  <div
                    key={ev.id}
                    className={`timeline-event-card ${isDeepWork ? 'card-deep-work' : ''} ${isEmergency ? 'card-emergency' : ''}`}
                  >
                    <div className="event-time-col">
                      <span className="event-time-text">
                        {startTime.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                      </span>
                      <span className="event-duration-text">
                        {Math.round((endTime.getTime() - startTime.getTime()) / (1000 * 60))}m
                      </span>
                    </div>

                    <div className="event-details-col">
                      <div className="event-top-row">
                        <h4 className="event-title">{ev.title}</h4>
                        <div className="event-badges-row">
                          {getEventTypePill(ev.event_type)}
                          {getPriorityPill(ev.priority)}
                        </div>
                      </div>

                      {ev.description && <p className="event-desc">{ev.description}</p>}

                      <div className="event-footer-row">
                        <span className="event-date-pill">
                          {startTime.toLocaleDateString([], { weekday: 'short', month: 'short', day: 'numeric' })}
                        </span>
                        {ev.project_name && (
                          <span className="event-project-pill">
                            <Layers size={11} />
                            {ev.project_name}
                          </span>
                        )}
                        <button
                          onClick={() => handleDeleteEvent(ev.id, ev.title)}
                          className="btn-delete-event"
                          title="Cancel meeting"
                        >
                          <Trash2 size={13} />
                        </button>
                      </div>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        {/* Right Column: Daily Briefing & Pre-Meeting RAG Prep */}
        <div className="briefing-column">
          <div className="column-header-row">
            <div className="column-title-group">
              <Sparkles size={18} className="text-purple" />
              <h3>Context-Aware Daily Briefing</h3>
            </div>
            <span className="live-date-pill">{briefing?.date_formatted || 'Today'}</span>
          </div>

          {/* Morning Executive Summary */}
          <div className="briefing-card">
            <div className="briefing-card-header">
              <Bot size={16} className="text-cyan" />
              <h4>Executive Assistant Briefing</h4>
            </div>
            <p className="briefing-body-text">
              {briefing?.executive_summary ||
                'Good morning. Your schedule is optimized for Deep Work. No high-priority conflicts are currently pending.'}
            </p>
          </div>

          {/* Pre-Meeting RAG Context Generator */}
          <div className="pre-meeting-section">
            <h4 className="pre-meeting-heading">
              <Layers size={14} className="text-cyan" />
              <span>Pre-Meeting RAG Intelligence ({briefing?.pre_meeting_preps?.length || 0})</span>
            </h4>

            {(!briefing?.pre_meeting_preps || briefing.pre_meeting_preps.length === 0) ? (
              <div className="empty-prep-card">
                <p>No meetings scheduled requiring background briefing.</p>
              </div>
            ) : (
              briefing.pre_meeting_preps.map((prep, idx) => (
                <div key={idx} className="prep-item-card">
                  <div className="prep-top">
                    <span className="prep-time">
                      {new Date(prep.start_time).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </span>
                    <h5 className="prep-title">{prep.meeting_title}</h5>
                  </div>
                  <div className="prep-attendees-row">
                    <UserCheck size={12} className="text-muted" />
                    <span>Attendees: {prep.attendees.join(', ')}</span>
                  </div>
                  <div className="prep-brief-box">
                    <p className="prep-brief-text">{prep.context_brief}</p>
                    {prep.cited_sources.length > 0 && (
                      <span className="prep-source-tag">
                        RAG Grounding: {prep.cited_sources[0]}
                      </span>
                    )}
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Book Event Modal */}
      {isModalOpen && (
        <div className="modal-backdrop">
          <div className="modal-box modal-md">
            <div className="modal-header">
              <h3>Book Calendar Slot or Focus Block</h3>
              <button onClick={() => setIsModalOpen(false)} className="modal-close-btn">
                <X size={18} />
              </button>
            </div>

            <form onSubmit={handleCreateEvent} className="ingest-form">
              {modalError && (
                <div className="login-error-banner" style={{ marginBottom: '4px' }}>
                  {modalError}
                </div>
              )}

              <div className="form-group">
                <label className="form-label">Title *</label>
                <input
                  type="text"
                  required
                  value={newTitle}
                  onChange={(e) => setNewTitle(e.target.value)}
                  placeholder="e.g. Protected Deep Work: Project Apollo Core"
                  className="form-input"
                />
              </div>

              <div className="form-group">
                <label className="form-label">Description (Optional)</label>
                <input
                  type="text"
                  value={newDescription}
                  onChange={(e) => setNewDescription(e.target.value)}
                  placeholder="Agenda, goals, or HR Policy reference..."
                  className="form-input"
                />
              </div>

              <div className="form-row-2">
                <div className="form-group">
                  <label className="form-label">Type</label>
                  <select
                    value={newType}
                    onChange={(e) => setNewType(e.target.value as EventType)}
                    className="form-select"
                  >
                    <option value="DEEP_WORK">Protected Deep Work</option>
                    <option value="MEETING">Meeting</option>
                    <option value="SPRINT_REVIEW">Sprint Review</option>
                    <option value="ONE_ON_ONE">1-on-1 Sync</option>
                    <option value="EMERGENCY_FIX">Emergency Fix</option>
                  </select>
                </div>

                <div className="form-group">
                  <label className="form-label">Priority</label>
                  <select
                    value={newPriority}
                    onChange={(e) => setNewPriority(e.target.value as EventPriority)}
                    className="form-select"
                  >
                    <option value="P0_CRITICAL">P0 Critical</option>
                    <option value="P1_HIGH">P1 High</option>
                    <option value="P2_MEDIUM">P2 Medium</option>
                    <option value="P3_LOW">P3 Routine</option>
                  </select>
                </div>
              </div>

              {projects.length > 0 && (
                <div className="form-group">
                  <label className="form-label">Project (Optional — used by Graph Priority Engine)</label>
                  <select
                    value={newProjectId}
                    onChange={(e) => setNewProjectId(e.target.value)}
                    className="form-select"
                  >
                    <option value="">None / General</option>
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.status})
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="form-row-2">
                <div className="form-group">
                  <label className="form-label">Start Time *</label>
                  <input
                    type="datetime-local"
                    required
                    value={newStartTime}
                    onChange={(e) => setNewStartTime(e.target.value)}
                    className="form-input"
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">End Time *</label>
                  <input
                    type="datetime-local"
                    required
                    value={newEndTime}
                    onChange={(e) => setNewEndTime(e.target.value)}
                    className="form-input"
                  />
                </div>
              </div>

              <label style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.8rem', color: '#cbd5e1', cursor: 'pointer' }}>
                <input
                  type="checkbox"
                  checked={checkConflictOnBook}
                  onChange={(e) => setCheckConflictOnBook(e.target.checked)}
                />
                <span>Check for calendar conflicts with Coordinator Agent before booking</span>
              </label>

              <div className="modal-footer">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="btn-cancel"
                >
                  Cancel
                </button>
                <button type="submit" disabled={actionLoading} className="btn-primary">
                  {actionLoading ? <div className="spinner-small" /> : <CalendarCheck size={16} />}
                  <span>Confirm Slot</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
