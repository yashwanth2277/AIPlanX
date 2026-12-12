import { useEffect, useId, useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Bot, ChevronDown, ChevronRight, Pencil, Trash2, UserPlus } from 'lucide-react'
import { api, type Overview, type TaskActivity, type TaskRow, type TeamMember } from '../api'
import { Banner } from '../components/ui/Banner'
import { StudioNeuralArtwork } from '../components/ui/AmbientArtwork'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { Input, TextArea } from '../components/ui/Input'
import { ProgressBar, ProgressRing } from '../components/ui/ProgressBar'
import { Select } from '../components/ui/Select'
import { StatusBadge } from '../components/ui/StatusBadge'
import { DataTable, Td, Th, Tr } from '../components/ui/Table'
import { useToast } from '../components/ui/useToast'
import { MarkdownRenderer } from '../components/ui/MarkdownRenderer'
import { ChatInput } from '../components/ui/ChatInput'
import { cn } from '../lib/cn'
import { errorMessage, formatWhen } from '../lib/format'
import { workspaceBase } from '../navigation'
import { useTheme } from '../theme/useTheme'
import { AddTeamMemberDialog, DeleteTeamMemberDialog, EditTeamMemberDialog } from './TeamMemberDialogs'
import { useWorkspace } from './useWorkspace'

function useSection(segment: string): string {
  const { pathname } = useLocation()
  const base = workspaceBase(pathname)
  return base ? `${base}/${segment}` : '/projects'
}

function usePlotTheme() {
  const { resolved } = useTheme()
  if (resolved === 'light') {
    return {
      grid: '#E2DDE9',
      tick: '#746D7E',
      planned: '#B84B98',
      actual: '#218B7B',
      tip: '#FFFFFF',
      tipLine: '#E2DDE9',
      tipText: '#241F2D',
    }
  }
  return {
    grid: '#39304B',
    tick: '#B8ADC9',
    planned: '#F06BCB',
    actual: '#42D6BD',
    tip: '#1E192B',
    tipLine: '#39304B',
    tipText: '#FAF7FF',
  }
}

function ProgressChart({ overview }: { overview: Overview }) {
  const plot = usePlotTheme()
  const gradientId = useId().replace(/:/g, '')
  return (
    <div className="ax-chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={overview.chart} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <defs>
            <linearGradient id={`${gradientId}-planned`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={plot.planned} stopOpacity={0.28} />
              <stop offset="100%" stopColor={plot.planned} stopOpacity={0} />
            </linearGradient>
            <linearGradient id={`${gradientId}-actual`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={plot.actual} stopOpacity={0.28} />
              <stop offset="100%" stopColor={plot.actual} stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={plot.grid} strokeDasharray="3 5" vertical={false} />
          <XAxis dataKey="week" axisLine={false} tickLine={false} tick={{ fill: plot.tick, fontSize: 11 }} />
          <YAxis axisLine={false} tickLine={false} tick={{ fill: plot.tick, fontSize: 11 }} tickFormatter={(value) => `${value}%`} />
          <Tooltip contentStyle={{ background: plot.tip, border: `1px solid ${plot.tipLine}`, borderRadius: 10, color: plot.tipText, fontSize: 12 }} />
          <Area type="monotone" dataKey="planned" name="Planned" stroke={plot.planned} strokeWidth={2} fill={`url(#${gradientId}-planned)`} />
          <Area type="monotone" dataKey="actual" name="Actual" stroke={plot.actual} strokeWidth={2.5} fill={`url(#${gradientId}-actual)`} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

function NoSession({ detail }: { detail: string }) {
  const studio = useSection('studio')
  return (
    <EmptyState
      illustration="neural"
      title="No management session"
      message={detail}
      action={<Link to={studio} className="ax-btn ax-btn-primary">Open AI Planning Studio</Link>}
    />
  )
}

export function OverviewPage() {
  const { overview, sessionName, alerts, alertSummary, milestoneSummary, tasks, selectTask } = useWorkspace()
  const navigate = useNavigate()
  const tasksPath = useSection('tasks')
  const milestonesPath = useSection('milestones')
  const timelinePath = useSection('timeline')
  const teamPath = useSection('team')
  const reportsPath = useSection('reports')
  const activityPath = useSection('activity')

  if (!sessionName || !overview) {
    return <NoSession detail="This project is saved, but progress, health, and tasks come from a management session. Generate a plan to open one." />
  }

  const progress = overview.progress
  const scheduleSummary = overview.schedule_summary
  const teamWorkload = overview.team_workload
  const monitoring = alertSummary ?? overview.monitoring
  const mSummary = milestoneSummary ?? overview.milestones_summary
  const activeAlerts = alerts.filter((item) => item.status === 'active')
  const activeCount = monitoring?.active ?? activeAlerts.length
  const acknowledgedCount = monitoring?.acknowledged ?? alerts.filter((item) => item.status === 'acknowledged').length

  function openTaskInWorkspace(taskId: number) {
    const match = tasks.find((t) => t.task_id === taskId)
    if (match) {
      selectTask(match)
    }
    navigate(tasksPath)
  }

  return (
    <div className="ax-stack">
      {/* 1. Project summary & operational progress */}
      <Card>
        <div className="ax-spread">
          <div style={{ minWidth: 0, flex: 1 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
              <StatusBadge label={overview.project.status_label} />
              <span className="ax-hint">Session {overview.session_name}</span>
            </div>
            <h2 style={{ marginTop: 8 }}>{overview.project.name}</h2>
            <p className="ax-clamp-2">{overview.project.summary}</p>
            <div className="ax-status-pills">
              <span className={cn('ax-badge', progress.completed > 0 ? 'ax-badge-success' : 'ax-badge-neutral')}>
                <i />{progress.completed} completed
              </span>
              <span className={cn('ax-badge', progress.in_progress > 0 ? 'ax-badge-accent' : 'ax-badge-neutral')}>
                <i />{progress.in_progress} in progress
              </span>
              <span className={cn('ax-badge', progress.blocked > 0 ? 'ax-badge-warning' : 'ax-badge-neutral')}>
                <i />{progress.blocked} blocked
              </span>
              <span className="ax-badge ax-badge-neutral">
                <i />{progress.pending} pending
              </span>
            </div>
            <p className="ax-meta">
              <span>{progress.total_tasks} total tasks</span>
              <span>{overview.team_size} team members</span>
              <span>
                {progress.actual_hours_spent != null
                  ? `${progress.actual_hours_spent}h spent / ${overview.project.total_estimated_hours}h estimated`
                  : `${overview.project.total_estimated_hours}h estimated`}
              </span>
              <span>
                {overview.completion_week
                  ? `Planned span: Week 1–Week ${overview.completion_week}`
                  : 'No target week'}
              </span>
            </p>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6, flexShrink: 0 }}>
            <ProgressRing value={progress.overall_percent} label="Project progress" />
            <span className="ax-hint">{progress.completed}/{progress.total_tasks} tasks</span>
          </div>
        </div>
      </Card>

      {/* 2. Key metric summary cards */}
      <div className="ax-metrics">
        <Card>
          <span className="ax-kicker">Weighted progress</span>
          <div className="ax-metric-value">{Math.round(progress.overall_percent)}%</div>
          <p className="ax-hint">{progress.completed} of {progress.total_tasks} tasks completed</p>
        </Card>
        <Card>
          <span className="ax-kicker">Execution status</span>
          <div className="ax-metric-value">{progress.in_progress} active</div>
          <p className="ax-hint">{progress.blocked} blocked · {progress.pending} pending</p>
        </Card>
        <Card>
          <span className="ax-kicker">Monitoring alerts</span>
          <div className="ax-metric-value">{activeCount} active</div>
          <p className="ax-hint">
            {acknowledgedCount} acknowledged · <Link to={reportsPath} style={{ color: 'var(--ax-accent)' }}>View alerts</Link>
          </p>
        </Card>
        <Card>
          <span className="ax-kicker">Schedule health</span>
          <div className="ax-metric-value">{overview.health.score}</div>
          <p className="ax-hint">
            {overview.health.label}
            {scheduleSummary ? ` · ${scheduleSummary.delayed_task_count} delayed` : ''}
          </p>
        </Card>
      </div>

      {/* 3. Concise monitoring summary banner (only links to full Alerts UI in Reports) */}
      {(activeCount > 0 || acknowledgedCount > 0) && (
        <Card>
          <div className="ax-spread">
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <StatusBadge label={activeCount > 0 ? `${activeCount} active alert${activeCount === 1 ? '' : 's'}` : `${acknowledgedCount} acknowledged`} />
                {acknowledgedCount > 0 && activeCount > 0 && (
                  <span className="ax-hint">{acknowledgedCount} acknowledged</span>
                )}
              </div>
              <p className="ax-hint" style={{ marginTop: 6 }}>
                {activeAlerts.length > 0
                  ? `${activeAlerts[0].title} — ${activeAlerts[0].description}${activeCount > 1 ? ` (+${activeCount - 1} more)` : ''}`
                  : 'Active alerts have been acknowledged. Review full monitoring details in Reports.'}
              </p>
            </div>
            <Link to={reportsPath} className="ax-btn ax-btn-secondary ax-btn-sm">Review alerts</Link>
          </div>
        </Card>
      )}

      {/* 4. Progress chart & Schedule health */}
      <div className="ax-split">
        <Card>
          <div className="ax-spread">
            <div>
              <h2>Planned vs actual progress</h2>
              <p className="ax-hint">
                Hour-weighted completion across scheduled weeks
                {scheduleSummary ? ` · ${scheduleSummary.scheduled_task_count} scheduled, ${scheduleSummary.unscheduled_task_count} unscheduled` : ''}.
              </p>
            </div>
            <Link to={timelinePath} className="ax-btn ax-btn-ghost ax-btn-sm">Timeline</Link>
          </div>
          {overview.chart.length === 0 ? <p className="ax-hint" style={{ marginTop: 12 }}>No weekly progress series is stored for this session.</p> : <ProgressChart overview={overview} />}
        </Card>

        <Card className="ax-stack">
          <div className="ax-spread">
            <h2>Schedule health</h2>
            <Link to={reportsPath} className="ax-btn ax-btn-ghost ax-btn-sm">Health report</Link>
          </div>
          <ProgressBar value={overview.health.schedule} label="Schedule adherence" />
          <ProgressBar value={overview.health.delivery} label="Weighted delivery" />
          <ProgressBar value={overview.health.resources} label="Assignment coverage" />
          {scheduleSummary && (
            <div className="ax-stack" style={{ gap: 6, paddingTop: 8, borderTop: '1px solid var(--ax-line)' }}>
              <span className="ax-kicker">Upcoming & delayed</span>
              {scheduleSummary.delayed_tasks.length > 0 ? (
                scheduleSummary.delayed_tasks.slice(0, 2).map((d) => (
                  <button
                    key={`delay-${d.task_id}`}
                    type="button"
                    className="ax-row-button"
                    style={{ fontSize: '0.82rem', fontWeight: 500 }}
                    onClick={() => openTaskInWorkspace(d.task_id)}
                  >
                    <strong>{d.title}</strong> · <span className="ax-hint">{d.delay_hours > 0 ? `+${d.delay_hours}h delay` : `${d.actual_hours_spent}/${d.estimated_hours}h`} ({d.due})</span>
                  </button>
                ))
              ) : scheduleSummary.upcoming_tasks.length > 0 ? (
                scheduleSummary.upcoming_tasks.slice(0, 3).map((u) => (
                  <button
                    key={`up-${u.task_id}`}
                    type="button"
                    className="ax-row-button"
                    style={{ fontSize: '0.82rem', fontWeight: 500 }}
                    onClick={() => openTaskInWorkspace(u.task_id)}
                  >
                    <strong>{u.title}</strong> · <span className="ax-hint">W{u.start_week}–W{u.completion_week} · {u.owner}</span>
                  </button>
                ))
              ) : (
                <p className="ax-hint">All scheduled tasks are completed.</p>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* 5. Team workload & Key tasks */}
      <div className="ax-grid-2">
        <Card className="ax-stack">
          <div className="ax-spread">
            <div>
              <h2>Team workload</h2>
              <p className="ax-hint">
                {teamWorkload && teamWorkload.members.length > 0
                  ? `${teamWorkload.members.length} members · ${teamWorkload.overloaded_count} overloaded${teamWorkload.imbalance_detected ? ' · Imbalance detected' : ''}`
                  : 'Scheduled hours vs. available capacity across the project horizon.'}
              </p>
            </div>
            <Link to={teamPath} className="ax-btn ax-btn-ghost ax-btn-sm">Manage team</Link>
          </div>

          {teamWorkload?.imbalance_detected && teamWorkload.imbalance_detail && (
            <p className="ax-hint" style={{ color: 'var(--ax-warning)' }}>
              {teamWorkload.imbalance_detail}
            </p>
          )}

          {!teamWorkload || teamWorkload.members.length === 0 ? (
            <p className="ax-hint">No team workload data available for this session.</p>
          ) : (
            <div>
              {teamWorkload.members.slice(0, 6).map((member) => {
                const util = member.utilization_percent ?? 0
                return (
                  <div key={member.employee_id} className="ax-dash-row">
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                        <strong style={{ fontSize: '0.88rem' }}>{member.employee_name}</strong>
                        {member.overloaded && <StatusBadge label={`Overloaded (W${member.overloaded_weeks.join(', W')})`} />}
                      </div>
                      <p className="ax-hint">
                        {member.role} · {member.assigned_tasks} task{member.assigned_tasks === 1 ? '' : 's'} · {member.scheduled_hours}h / {member.capacity_hours}h capacity
                      </p>
                    </div>
                    <span className="ax-hint" style={{ fontWeight: 700, flexShrink: 0 }}>
                      {member.utilization_percent != null ? `${Math.round(util)}%` : 'Unavailable'}
                    </span>
                  </div>
                )
              })}
            </div>
          )}
        </Card>

        <Card className="ax-stack">
          <div className="ax-spread">
            <div>
              <h2>Key tasks</h2>
              <p className="ax-hint">Blocked, delayed, and priority work. Click any task to open it.</p>
            </div>
            <Link to={tasksPath} className="ax-btn ax-btn-ghost ax-btn-sm">View all tasks</Link>
          </div>
          {overview.priority_tasks.length === 0 ? <p className="ax-hint">No tasks recorded.</p> : (
            <DataTable>
              <thead><tr><Th>Task</Th><Th>Owner</Th><Th>Status</Th><Th>Progress</Th><Th>Due</Th></tr></thead>
              <tbody>
                {overview.priority_tasks.map((task) => (
                  <Tr key={task.task_id} data-clickable onClick={() => openTaskInWorkspace(task.task_id)}>
                    <Td>
                      <strong>{task.title}</strong>
                      <p className="ax-hint">
                        {task.priority} priority
                        {task.delay_hours && task.delay_hours > 0 ? ` · +${task.delay_hours}h delay` : ''}
                      </p>
                    </Td>
                    <Td>{task.owner}</Td>
                    <Td><StatusBadge label={task.status} /></Td>
                    <Td>{Math.round(task.progress)}%</Td>
                    <Td>{task.due}</Td>
                  </Tr>
                ))}
              </tbody>
            </DataTable>
          )}
        </Card>
      </div>

      {/* 6. Recent activity */}
      <Card>
        <div className="ax-spread">
          <h2>Recent activity</h2>
          <Link to={activityPath} className="ax-btn ax-btn-ghost ax-btn-sm">View history</Link>
        </div>
        {overview.activities.length === 0 ? <p className="ax-hint" style={{ marginTop: 8 }}>No activity recorded yet.</p> : (
          <div className="ax-grid-2" style={{ marginTop: 12 }}>
            {overview.activities.map((activity, index) => (
              <div key={`${activity.title}-${index}`} className="ax-dash-row">
                <div>
                  <strong style={{ fontSize: '0.88rem' }}>{activity.title}</strong>
                  <p className="ax-hint">{activity.detail}</p>
                </div>
                <span className="ax-hint" style={{ flexShrink: 0 }}>{activity.time}</span>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* 7. Milestones & deliverables summary */}
      <Card>
        <div className="ax-spread">
          <div>
            <h2>Milestones & deliverables</h2>
            <p className="ax-hint">
              {mSummary && (mSummary.milestones.total > 0 || mSummary.deliverables.total > 0)
                ? `${mSummary.milestones.completed}/${mSummary.milestones.total} milestones completed · ${mSummary.deliverables.accepted}/${mSummary.deliverables.total} deliverables accepted`
                : 'No milestones or deliverables defined yet.'}
              {mSummary?.next_milestone
                ? ` · Next: ${mSummary.next_milestone.title}${mSummary.next_milestone.target_week ? ` (Week ${mSummary.next_milestone.target_week})` : ''}`
                : ''}
            </p>
          </div>
          <Link to={milestonesPath} className="ax-btn ax-btn-ghost ax-btn-sm">Manage milestones</Link>
        </div>
      </Card>
    </div>
  )
}

export function StudioPage() {
  const { planDescription, planSessionName, planJob, planning, setPlanDescription, setPlanSessionName, startPlan } = useWorkspace()
  return (
    <Card className="ax-studio-card">
      <StudioNeuralArtwork />
      <h2>Generate a project plan</h2>
      <p className="ax-hint">This runs the existing planning job, stores the report, and can open a management session. It is separate from naming a project.</p>
      <form className="ax-stack" style={{ marginTop: 14 }} onSubmit={startPlan}>
        <TextArea
          label="Project description"
          value={planDescription}
          minLength={10}
          required
          placeholder="Describe the project, constraints, and desired outcomes."
          onChange={(event) => setPlanDescription(event.target.value)}
        />
        <Input
          label="Session name (optional)"
          value={planSessionName}
          placeholder="campus-platform"
          hint="Leave blank to let the API name the session. Use letters, numbers, underscores, or hyphens."
          onChange={(event) => setPlanSessionName(event.target.value)}
        />
        <div>
          <Button type="submit" disabled={planning}>{planning ? 'Planning…' : 'Start planning job'}</Button>
        </div>
        {planJob && (
          <p className="ax-hint">
            Job {planJob.id.slice(0, 8)} · {planJob.status}
            {planJob.error ? ` · ${planJob.error}` : ''}
            {planJob.session_name ? ` · session ${planJob.session_name}` : ''}
            {planJob.project_id != null ? ` · project ${planJob.project_id}` : ''}
          </p>
        )}
      </form>
    </Card>
  )
}

export function TasksPage() {
  const workspace = useWorkspace()
  const [query, setQuery] = useState('')
  if (!workspace.sessionName) {
    return <NoSession detail="Task updates, delays, and reassignment need the session linked to this project." />
  }
  const needle = query.trim().toLowerCase()
  const tasks = needle
    ? workspace.tasks.filter((task) => `${task.title} ${task.owner} ${task.status_label}`.toLowerCase().includes(needle))
    : workspace.tasks
  return (
    <div className="ax-split">
      <Card>
        <Input label="Search tasks" value={query} placeholder="Title, owner, or status" onChange={(event) => setQuery(event.target.value)} />
        {tasks.length === 0 ? <p className="ax-hint">No tasks match.</p> : (
          <DataTable>
            <thead><tr><Th>Task</Th><Th>Assignee</Th><Th>Status</Th><Th>Progress</Th><Th>Due</Th></tr></thead>
            <tbody>
              {tasks.map((task) => (
                <Tr key={task.task_id} data-clickable selected={workspace.selectedTask?.task_id === task.task_id} onClick={() => workspace.selectTask(task)}>
                  <Td><strong>{task.title}</strong><p className="ax-hint">{task.priority} priority</p></Td>
                  <Td>
                    <div>{task.owner}</div>
                    {task.collaborators && task.collaborators.length > 1 && (
                      <span className="ax-hint" style={{ fontSize: '0.75rem' }}>
                        {task.collaborators.length} collaborators
                      </span>
                    )}
                  </Td>
                  <Td><StatusBadge label={task.status_label} /></Td>
                  <Td>
                    <div>{Math.round(task.progress_percent)}%</div>
                    <span className="ax-hint" style={{ fontSize: '0.75rem' }}>
                      {task.actual_hours_spent ?? 0}/{task.estimated_hours}h
                      {task.blockers && task.blockers.length > 0 ? ` · ${task.blockers.length} blocker${task.blockers.length > 1 ? 's' : ''}` : ''}
                    </span>
                  </Td>
                  <Td>{task.due}</Td>
                </Tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>
      <TaskEditor />
    </div>
  )
}

const SKILL_ALIASES: Record<string, string> = {
  postgres: 'postgresql',
  postgresql: 'postgresql',
  js: 'javascript',
  javascript: 'javascript',
  py: 'python',
  python: 'python',
  'react.js': 'react',
  reactjs: 'react',
  react: 'react',
  'node.js': 'nodejs',
  nodejs: 'nodejs',
}

function normalizeSkill(skill: string): string {
  const s = skill.trim().toLowerCase()
  return SKILL_ALIASES[s] || s
}

function calculateSkillMatch(candidateSkills: string[], requiredSkills: string[]): { qualifies: boolean; percent: number } {
  const req = requiredSkills.map(normalizeSkill).filter(Boolean)
  if (req.length === 0) return { qualifies: true, percent: 100 }
  const cand = new Set(candidateSkills.map(normalizeSkill).filter(Boolean))
  const matched = req.filter((s) => cand.has(s)).length
  const ratio = matched / req.length
  return { qualifies: ratio >= 0.5, percent: Math.round(ratio * 100) }
}

function TaskEditor() {
  const {
    selectedTask, employees, progressPercent, taskStatus, actualHours, progressComment, progressBlockers,
    delayHours, delayReason, delayWeeks, reassignId, reassignReason,
    setProgressPercent, setTaskStatus, setActualHours, setProgressComment, setProgressBlockers,
    setDelayHours, setDelayReason, setDelayWeeks, setReassignId, setReassignReason,
    saveProgress, saveDelay, runDelayAnalysis, saveReassign,
    addCollaborator, removeCollaborator, actionError, setActionError,
  } = useWorkspace()

  const [collabId, setCollabId] = useState('')
  const [collabReason, setCollabReason] = useState('Collaborator added')
  const [addingCollab, setAddingCollab] = useState(false)
  const [removingId, setRemovingId] = useState<string | null>(null)

  if (!selectedTask) return <Card><p className="ax-hint">Select a task to update progress, record a delay, or reassign it.</p></Card>

  const collaborators = selectedTask.collaborators && selectedTask.collaborators.length > 0
    ? selectedTask.collaborators
    : selectedTask.employee_id
      ? [{ employee_id: selectedTask.employee_id, employee_name: selectedTask.owner }]
      : []

  const assignedEmpIds = new Set(
    collaborators.flatMap((c) => [
      c.employee_id,
      c.employee_id.replace(/^TM/, ''),
      c.employee_name.toLowerCase(),
    ])
  )
  const availableForCollab = employees.filter(
    (e) =>
      !assignedEmpIds.has(e.employee_id) &&
      !assignedEmpIds.has(e.employee_id.replace(/^TM/, '')) &&
      !assignedEmpIds.has(e.employee_name.toLowerCase())
  )

  const handleAddCollaborator = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!collabId) return
    setAddingCollab(true)
    try {
      await addCollaborator(collabId, collabReason)
      setCollabId('')
    } catch {
      // Handled in WorkspaceProvider
    } finally {
      setAddingCollab(false)
    }
  }

  return (
    <Card className="ax-stack">
      <div>
        <h2>{selectedTask.title}</h2>
        <p className="ax-hint">{selectedTask.description}</p>
        <p className="ax-hint" style={{ marginTop: 4 }}>
          <strong>Effort:</strong> {selectedTask.actual_hours_spent ?? 0}h spent / {selectedTask.estimated_hours}h estimated
          {selectedTask.updated_at ? ` · Updated ${formatWhen(selectedTask.updated_at)}` : ''}
        </p>
        {selectedTask.required_skills && selectedTask.required_skills.length > 0 && (
          <p className="ax-hint" style={{ marginTop: 4 }}>
            <strong>Required skills:</strong> {selectedTask.required_skills.join(', ')}
          </p>
        )}
        {selectedTask.blockers && selectedTask.blockers.length > 0 && (
          <p className="ax-hint" style={{ marginTop: 4, color: 'var(--ax-danger-text, #f87171)' }}>
            <strong>Active blockers:</strong> {selectedTask.blockers.join(' · ')}
          </p>
        )}
      </div>

      {actionError && (
        <div
          role="alert"
          style={{
            padding: '8px 12px',
            borderRadius: 6,
            background: 'var(--ax-danger-surface, rgba(239, 68, 68, 0.15))',
            color: 'var(--ax-danger-text, #f87171)',
            border: '1px solid var(--ax-danger-border, #dc2626)',
            fontSize: '0.875rem',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <span>{actionError}</span>
          <button
            type="button"
            onClick={() => setActionError('')}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'inherit',
              cursor: 'pointer',
              fontWeight: 'bold',
              padding: '0 4px',
            }}
            title="Dismiss error"
          >
            ✕
          </button>
        </div>
      )}

      <form className="ax-stack" onSubmit={saveProgress}>
        <div className="ax-form-grid">
          <Select
            label="Status"
            value={taskStatus}
            disabled={selectedTask.status === 'completed'}
            onChange={(event) => {
              const nextStatus = event.target.value
              setTaskStatus(nextStatus)
              if (nextStatus === 'pending') {
                setProgressPercent(0)
              } else if (nextStatus === 'completed') {
                setProgressPercent(100)
              } else if (nextStatus === 'in_progress' && (progressPercent <= 0 || progressPercent >= 100)) {
                setProgressPercent(25)
              } else if (nextStatus === 'blocked' && progressPercent >= 100) {
                setProgressPercent(50)
              }
            }}
          >
            <option value="pending">Pending</option>
            <option value="in_progress">In progress</option>
            <option value="blocked">Blocked</option>
            <option value="completed">Completed</option>
          </Select>
          <Input
            label="Progress %"
            type="number"
            min={0}
            max={100}
            step="1"
            disabled={selectedTask.status === 'completed'}
            value={progressPercent}
            onChange={(event) => setProgressPercent(Number(event.target.value))}
          />
          <Input
            label="Hours spent"
            type="number"
            min={0}
            step="0.5"
            disabled={selectedTask.status === 'completed'}
            value={actualHours}
            onChange={(event) => setActualHours(event.target.value)}
          />
        </div>
        <TextArea
          label="Progress notes"
          value={progressComment}
          disabled={selectedTask.status === 'completed'}
          placeholder="Summarize work done or current execution status"
          onChange={(event) => setProgressComment(event.target.value)}
        />
        <TextArea
          label="Blockers"
          value={progressBlockers}
          disabled={selectedTask.status === 'completed'}
          placeholder={taskStatus === 'blocked' ? 'Describe what is blocking this task (one per line)' : 'Optional blockers (one per line)'}
          onChange={(event) => setProgressBlockers(event.target.value)}
        />
        <div>
          <Button type="submit" disabled={selectedTask.status === 'completed'}>
            {selectedTask.status === 'completed' ? 'Completed' : 'Save progress'}
          </Button>
        </div>
      </form>

      <form className="ax-stack" onSubmit={saveDelay}>
        <div className="ax-form-grid">
          <Input label="Delay hours" type="number" min={0.1} step="0.5" value={delayHours} onChange={(event) => setDelayHours(event.target.value)} />
          <Input label="Reason" value={delayReason} required placeholder="Blocked on review" onChange={(event) => setDelayReason(event.target.value)} />
        </div>
        <div><Button type="submit" variant="secondary">Record delay</Button></div>
      </form>

      <form className="ax-stack" onSubmit={runDelayAnalysis}>
        <Input label="Analyze delay (weeks)" type="number" min={1} max={52} value={delayWeeks} onChange={(event) => setDelayWeeks(event.target.value)} />
        <div><Button type="submit" variant="secondary">Analyze schedule impact</Button></div>
      </form>

      {/* Assignees & Collaborators Section */}
      <div className="ax-stack" style={{ gap: 8, paddingTop: 8, borderTop: '1px solid var(--ax-border, #333)' }}>
        <h3 style={{ fontSize: '0.95rem', fontWeight: 600, margin: 0 }}>Assignees & Collaborators</h3>
        {collaborators.length === 0 ? (
          <p className="ax-hint">No team members currently assigned.</p>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
            {collaborators.map((c) => {
              const empInfo = employees.find((e) => e.employee_id === c.employee_id)
              const isProjectTeam = c.employee_id.startsWith('TM')
              return (
                <div
                  key={c.employee_id}
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    padding: '8px 12px',
                    borderRadius: 6,
                    background: 'var(--ax-surface-raised, rgba(255,255,255,0.05))',
                    border: '1px solid var(--ax-border, rgba(255,255,255,0.1))',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <strong>{c.employee_name}</strong>
                    {empInfo && <span className="ax-hint" style={{ fontSize: '0.85rem' }}>{empInfo.role}</span>}
                    <span className={cn('ax-badge', isProjectTeam ? 'ax-badge-accent' : 'ax-badge-neutral')}>
                      <i />
                      {isProjectTeam ? 'Project Team' : 'Planning Roster'}
                    </span>
                  </div>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={removingId === c.employee_id}
                    onClick={async () => {
                      setRemovingId(c.employee_id)
                      try {
                        await removeCollaborator(c.employee_id)
                      } catch {
                        // Handled
                      } finally {
                        setRemovingId(null)
                      }
                    }}
                    title="Remove collaborator"
                  >
                    {removingId === c.employee_id ? 'Removing…' : 'Remove'}
                  </Button>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Add Collaborator Form */}
      <form className="ax-stack" onSubmit={handleAddCollaborator} style={{ gap: 8 }}>
        <Select
          label="Add collaborator"
          value={collabId}
          onChange={(event) => setCollabId(event.target.value)}
          hint={
            selectedTask.required_skills?.length
              ? 'Qualified candidates match ≥ 50% of required skills'
              : undefined
          }
        >
          <option value="">Select team member to collaborate…</option>
          {availableForCollab.map((emp) => {
            const match = calculateSkillMatch(emp.skills, selectedTask.required_skills || [])
            const isProjectTeam = emp.employee_id.startsWith('TM')
            return (
              <option key={emp.employee_id} value={emp.employee_id}>
                {emp.employee_name} · {emp.role} {isProjectTeam ? '★ Project Team' : ''} ({match.percent}% skills{match.qualifies ? ' - Qualified' : ''})
              </option>
            )
          })}
        </Select>
        <Input
          label="Collaboration reason"
          value={collabReason}
          onChange={(event) => setCollabReason(event.target.value)}
          placeholder="Reason for adding collaborator"
        />
        <div>
          <Button type="submit" variant="secondary" disabled={!collabId || addingCollab}>
            {addingCollab ? 'Adding…' : 'Add collaborator'}
          </Button>
        </div>
      </form>

      {/* Reassign Task Form */}
      <form className="ax-stack" onSubmit={saveReassign} style={{ gap: 8, paddingTop: 8, borderTop: '1px solid var(--ax-border, #333)' }}>
        <Select
          label="Reassign primary owner"
          value={reassignId}
          onChange={(event) => setReassignId(event.target.value)}
        >
          {employees.length === 0 && <option value="">No employees available</option>}
          {employees.map((employee) => {
            const match = calculateSkillMatch(employee.skills, selectedTask.required_skills || [])
            const isProjectTeam = employee.employee_id.startsWith('TM')
            const isCurrent = employee.employee_id === selectedTask.employee_id
            return (
              <option key={employee.employee_id} value={employee.employee_id}>
                {employee.employee_name} · {employee.role} {isProjectTeam ? '★ Project Team' : ''} ({match.percent}% skills{match.qualifies ? ' - Qualified' : ''}){isCurrent ? ' [Current Assignee]' : ''}
              </option>
            )
          })}
        </Select>
        <Input
          label="Reassignment reason"
          value={reassignReason}
          required
          onChange={(event) => setReassignReason(event.target.value)}
        />
        <div>
          <Button
            type="submit"
            variant="secondary"
            disabled={!reassignId || reassignId === selectedTask.employee_id}
          >
            Reassign task
          </Button>
        </div>
      </form>
    </Card>
  )
}

export function TeamPage() {
  const { projectId, project, employees, schedule, sessionName, tasks, reload } = useWorkspace()
  const toast = useToast()

  const [teamMembers, setTeamMembers] = useState<TeamMember[]>([])
  const [loadingMembers, setLoadingMembers] = useState(false)
  const [membersError, setMembersError] = useState('')
  const [addDialogOpen, setAddDialogOpen] = useState(false)
  const [editingMember, setEditingMember] = useState<TeamMember | null>(null)
  const [deletingMember, setDeletingMember] = useState<TeamMember | null>(null)
  const [showRoster, setShowRoster] = useState(false)

  useEffect(() => {
    if (projectId == null) return
    let cancelled = false

    async function load() {
      setLoadingMembers(true)
      setMembersError('')
      try {
        const res = await api.listTeamMembers(projectId!)
        if (!cancelled) {
          setTeamMembers(res.members)
        }
      } catch (err) {
        if (!cancelled) {
          setMembersError(errorMessage(err, 'Failed to load project team members'))
        }
      } finally {
        if (!cancelled) {
          setLoadingMembers(false)
        }
      }
    }

    void load()

    return () => {
      cancelled = true
    }
  }, [projectId])

  const displayMembers = projectId == null ? [] : teamMembers

  function handleMemberAdded(newMember: TeamMember) {
    setTeamMembers((prev) => [...prev, newMember])
    reload()
    toast({ title: `${newMember.name} added to project team`, tone: 'success' })
  }

  function handleMemberUpdated(updatedMember: TeamMember) {
    setTeamMembers((prev) =>
      prev.map((m) => (m.id === updatedMember.id ? updatedMember : m))
    )
    reload()
    toast({ title: `${updatedMember.name} updated`, tone: 'success' })
  }

  function handleMemberDeleted(deletedId: number) {
    setTeamMembers((prev) => prev.filter((m) => m.id !== deletedId))
    reload()
    toast({ title: 'Team member removed', tone: 'success' })
  }

  return (
    <div className="ax-stack">
      {/* 1. Project-scoped Team Members (System B) */}
      <Card className="ax-stack">
        <div className="ax-spread">
          <div>
            <span className="ax-kicker">Project Workspace</span>
            <h2 style={{ marginTop: 4 }}>Project Team</h2>
            <p className="ax-hint">
              {project?.name
                ? `Team members allocated to ${project.name}.`
                : 'Team members allocated specifically to this project.'}
            </p>
          </div>
          {projectId != null && (
            <Button onClick={() => setAddDialogOpen(true)}>
              <UserPlus size={16} /> Add Team Member
            </Button>
          )}
        </div>

        {membersError && (
          <Banner onDismiss={() => setMembersError('')}>
            {membersError}
          </Banner>
        )}

        {loadingMembers ? (
          <p className="ax-spinner">
            <span className="ax-spinner-dot" /> Loading project team members…
          </p>
        ) : displayMembers.length === 0 ? (
          <EmptyState
            title="No project team members"
            message={
              projectId != null
                ? 'No team members have been allocated to this project yet. Add employees or interns to begin tracking project staff.'
                : 'Select a project to manage its team members.'
            }
            action={
              projectId != null ? (
                <Button onClick={() => setAddDialogOpen(true)}>
                  <UserPlus size={16} /> Add Team Member
                </Button>
              ) : undefined
            }
          />
        ) : (
          <div className="ax-card-grid" style={{ marginTop: 8 }}>
            {displayMembers.map((member) => {
              const memberTasks = schedule.filter(
                (s) =>
                  s.employee_name.toLowerCase() === member.name.toLowerCase() ||
                  s.employee_id === `TM${member.id}` ||
                  s.employee_id === String(member.id),
              )
              const totalHours = memberTasks.reduce((sum, t) => sum + t.total_estimated_hours, 0)
              return (
                <Card
                  key={member.id}
                  className="ax-stack"
                  style={{ background: 'var(--ax-surface-raised)' }}
                >
                  <div className="ax-spread">
                    <div>
                      <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 600 }}>
                        {member.name}
                      </h3>
                      <p className="ax-hint" style={{ marginTop: 2 }}>
                        {member.role}
                        {member.allocation_days != null
                          ? ` · ${member.allocation_days} days allocated`
                          : ''}
                        {memberTasks.length > 0
                          ? ` · ${memberTasks.length} ${memberTasks.length === 1 ? 'task' : 'tasks'} (${totalHours}h)`
                          : ' · No tasks assigned'}
                      </p>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <span
                        className={cn(
                          'ax-badge',
                          member.member_type === 'intern'
                            ? 'ax-badge-warning'
                            : 'ax-badge-accent',
                        )}
                      >
                        <i />
                        {member.member_type === 'intern' ? 'Intern' : 'Employee'}
                      </span>
                      <button
                        type="button"
                        className="ax-btn ax-btn-ghost ax-btn-sm"
                        title="Edit member"
                        onClick={() => setEditingMember(member)}
                        style={{
                          padding: '4px 6px',
                          display: 'inline-flex',
                          alignItems: 'center',
                        }}
                      >
                        <Pencil size={14} />
                      </button>
                      <button
                        type="button"
                        className="ax-btn ax-btn-ghost ax-btn-sm"
                        title="Remove member"
                        onClick={() => setDeletingMember(member)}
                        style={{
                          color: 'var(--ax-danger)',
                          padding: '4px 6px',
                          display: 'inline-flex',
                          alignItems: 'center',
                        }}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  </div>

                  {memberTasks.length > 0 && (
                    <ProgressBar
                      value={Math.min(100, Math.round((totalHours / (member.weekly_capacity_hours || 40)) * 100))}
                      label="Assigned load"
                    />
                  )}

                  {member.skills && member.skills.length > 0 && (
                    <div
                      style={{
                        display: 'flex',
                        flexWrap: 'wrap',
                        gap: '4px',
                        marginTop: 4,
                      }}
                    >
                      {member.skills.map((skill) => (
                        <span className="ax-skill" key={skill} style={{ margin: 0 }}>
                          {skill}
                        </span>
                      ))}
                    </div>
                  )}
                </Card>
              )
            })}
          </div>
        )}
      </Card>

      {/* 2. Planning Roster Section (System A - Global) */}
      <Card className="ax-stack">
        <div className="ax-spread">
          <div>
            <span className="ax-kicker">AI Scheduling</span>
            <h2 style={{ marginTop: 4 }}>Planning Roster</h2>
            <p className="ax-hint">
              Global employee pool used by AI planning and work scheduler ({employees.length} available).
            </p>
          </div>
          <Button variant="ghost" onClick={() => setShowRoster((v) => !v)}>
            {showRoster ? (
              <>
                <ChevronDown size={16} /> Hide roster
              </>
            ) : (
              <>
                <ChevronRight size={16} /> Show roster
              </>
            )}
          </Button>
        </div>

        {showRoster && (
          <div style={{ marginTop: 8 }}>
            {employees.length === 0 ? (
              <EmptyState
                title="No employees returned"
                message="The scheduler roster from /api/employees is empty."
              />
            ) : (
              <div className="ax-card-grid">
                {employees.map((employee) => (
                  <Card
                    key={employee.employee_id}
                    className="ax-stack"
                    style={{ background: 'var(--ax-surface-raised)' }}
                  >
                    <div>
                      <h3 style={{ margin: 0, fontSize: '1rem', fontWeight: 600 }}>
                        {employee.employee_name}
                      </h3>
                      <p className="ax-hint">
                        {employee.role} · {employee.experience} years ·{' '}
                        {employee.weekly_capacity_hours}h / week
                      </p>
                    </div>
                    <ProgressBar
                      value={employee.current_workload_percent}
                      label="Workload"
                    />
                    <div>
                      {employee.skills.map((skill) => (
                        <span className="ax-skill" key={skill}>
                          {skill}
                        </span>
                      ))}
                    </div>
                  </Card>
                ))}
              </div>
            )}
          </div>
        )}
      </Card>

      {/* 3. Work schedule (Session-based) */}
      <Card>
        <h2>Work schedule</h2>
        <p className="ax-hint">
          {sessionName
            ? `Allocated weeks for session ${sessionName}.`
            : 'A session is required before this project has a schedule.'}
        </p>
        {schedule.length === 0 ? (
          <p className="ax-hint">No scheduled tasks were returned.</p>
        ) : (
          <DataTable>
            <thead>
              <tr>
                <Th>Task</Th>
                <Th>Owner</Th>
                <Th>Hours</Th>
                <Th>Weeks</Th>
              </tr>
            </thead>
            <tbody>
              {schedule.map((item) => (
                <Tr key={`${item.task_id}-${item.employee_id}`}>
                  <Td>{item.task_title}</Td>
                  <Td>{item.employee_name}</Td>
                  <Td>{item.total_estimated_hours}</Td>
                  <Td>
                    W{item.start_week}–W{item.completion_week}
                  </Td>
                </Tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>

      {/* Dialogs */}
      {projectId != null && (
        <AddTeamMemberDialog
          open={addDialogOpen}
          projectId={projectId}
          tasks={tasks}
          sessionName={sessionName}
          onClose={() => setAddDialogOpen(false)}
          onAdded={handleMemberAdded}
        />
      )}

      {projectId != null && editingMember != null && (
        <EditTeamMemberDialog
          member={editingMember}
          projectId={projectId}
          tasks={tasks}
          sessionName={sessionName}
          onClose={() => setEditingMember(null)}
          onUpdated={handleMemberUpdated}
        />
      )}

      {projectId != null && deletingMember != null && (
        <DeleteTeamMemberDialog
          member={deletingMember}
          projectId={projectId}
          onClose={() => setDeletingMember(null)}
          onDeleted={handleMemberDeleted}
        />
      )}
    </div>
  )
}

export function TimelinePage() {
  const { overview, schedule, sessionName, employees } = useWorkspace()
  if (!sessionName || !overview) {
    return <NoSession detail="Planned and actual progress is stored on the management session, not on the project id alone." />
  }
  return (
    <div className="ax-stack">
      <Card>
        <h2>Progress</h2>
        <ProgressBar value={overview.progress.overall_percent} label="Overall" />
        {overview.chart.length === 0 ? <p className="ax-hint">No weekly series is stored.</p> : <ProgressChart overview={overview} />}
      </Card>
      <Card>
        <h2>Scheduled weeks</h2>
        {schedule.length === 0 ? <p className="ax-hint">No scheduled tasks were returned for this session.</p> : (
          <DataTable>
            <thead><tr><Th>Task</Th><Th>Owner</Th><Th>Start</Th><Th>Completion</Th><Th>Weekly hours</Th></tr></thead>
            <tbody>
              {schedule.map((item) => (
                <Tr key={`${item.task_id}-${item.employee_id}`}>
                  <Td>{item.task_title}</Td>
                  <Td>{item.employee_name}</Td>
                  <Td>Week {item.start_week}</Td>
                  <Td>Week {item.completion_week}</Td>
                  <Td>{item.weekly_allocations.map((slot) => `W${slot.week}: ${slot.allocated_hours}h`).join(', ') || '—'}</Td>
                </Tr>
              ))}
            </tbody>
          </DataTable>
        )}
      </Card>
      <Card>
        <h2>Team allocations & commitments</h2>
        <p className="ax-hint">Task assignments and planned commitments across project members.</p>
        {employees.length === 0 ? (
          <p className="ax-hint">No team members available for this project.</p>
        ) : (
          <DataTable>
            <thead><tr><Th>Member</Th><Th>Role</Th><Th>Team</Th><Th>Tasks</Th><Th>Total hours</Th><Th>Weeks</Th></tr></thead>
            <tbody>
              {employees.map((emp) => {
                const empTasks = schedule.filter(
                  (s) =>
                    s.employee_id === emp.employee_id ||
                    s.employee_name.toLowerCase() === emp.employee_name.toLowerCase(),
                )
                const hours = empTasks.reduce((acc, t) => acc + t.total_estimated_hours, 0)
                const startWeeks = empTasks.map((t) => t.start_week)
                const endWeeks = empTasks.map((t) => t.completion_week)
                const weekRange = empTasks.length > 0
                  ? `W${Math.min(...startWeeks)}–W${Math.max(...endWeeks)}`
                  : '—'
                const isProjectTeam = emp.employee_id.startsWith('TM')
                return (
                  <Tr key={emp.employee_id}>
                    <Td><strong>{emp.employee_name}</strong></Td>
                    <Td>{emp.role}</Td>
                    <Td>
                      <span className={cn('ax-badge', isProjectTeam ? 'ax-badge-accent' : 'ax-badge-neutral')}>
                        <i />
                        {isProjectTeam ? 'Project Team' : 'Planning Roster'}
                      </span>
                    </Td>
                    <Td>{empTasks.length > 0 ? `${empTasks.length} assigned` : 'Unassigned'}</Td>
                    <Td>{hours > 0 ? `${hours}h` : '0h'}</Td>
                    <Td>{weekRange}</Td>
                  </Tr>
                )
              })}
            </tbody>
          </DataTable>
        )}
      </Card>
    </div>
  )
}

export function ReportsPage() {
  const { report, sessionName, employees, schedule, alerts, alertSummary, runMonitoring, acknowledgeAlert } = useWorkspace()
  const [alertFilter, setAlertFilter] = useState<'active' | 'acknowledged' | 'resolved' | 'all'>('active')
  const [checkingAlerts, setCheckingAlerts] = useState(false)
  const [ackingId, setAckingId] = useState<string | null>(null)
  if (!sessionName) return <NoSession detail="Reports are generated from the management session." />
  if (!report) return <EmptyState illustration="reports" title="No report" message="This session did not return a management report." />
  const management = report.management_report
  const insights = report.insights
  const risks = report.planning_report?.risk_analysis?.risks ?? []
  const filteredAlerts = alertFilter === 'all' ? alerts : alerts.filter((a) => a.status === alertFilter)

  async function handleRunMonitoring() {
    setCheckingAlerts(true)
    try {
      await runMonitoring()
    } finally {
      setCheckingAlerts(false)
    }
  }

  async function handleAcknowledge(alertId: string) {
    setAckingId(alertId)
    try {
      await acknowledgeAlert(alertId)
    } finally {
      setAckingId(null)
    }
  }

  return (
    <div className="ax-stack">
      <Card className="ax-stack">
        <div className="ax-spread">
          <div>
            <h2>Monitoring & early warnings</h2>
            <p className="ax-hint">
              {alertSummary
                ? `${alertSummary.active} active · ${alertSummary.acknowledged} acknowledged · ${alertSummary.resolved} resolved`
                : 'Deterministic alerts derived from task progress, dependencies, schedule, and team capacity.'}
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            {(['active', 'acknowledged', 'resolved', 'all'] as const).map((tab) => (
              <Button
                key={tab}
                type="button"
                variant={alertFilter === tab ? 'primary' : 'ghost'}
                size="sm"
                onClick={() => setAlertFilter(tab)}
              >
                {tab.charAt(0).toUpperCase() + tab.slice(1)}
              </Button>
            ))}
            <Button type="button" variant="secondary" size="sm" onClick={handleRunMonitoring} disabled={checkingAlerts}>
              {checkingAlerts ? 'Checking…' : 'Run monitoring check'}
            </Button>
          </div>
        </div>
        {filteredAlerts.length === 0 ? (
          <p className="ax-hint">No {alertFilter === 'all' ? '' : `${alertFilter} `}alerts detected.</p>
        ) : (
          <div className="ax-stack" style={{ gap: 10 }}>
            {filteredAlerts.map((alert) => (
              <div
                key={alert.alert_id}
                style={{
                  padding: '10px 12px',
                  borderRadius: 8,
                  border: '1px solid var(--ax-border, rgba(160,182,230,0.22))',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'flex-start',
                  gap: 12,
                }}
              >
                <div style={{ flex: 1 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <StatusBadge label={alert.severity.toUpperCase()} />
                    <StatusBadge label={alert.status} />
                    <strong>{alert.title}</strong>
                  </div>
                  <p className="ax-hint" style={{ marginTop: 4 }}>{alert.description}</p>
                  <p className="ax-hint" style={{ marginTop: 4, fontSize: '0.78rem' }}>
                    {alert.task_id != null ? `Task T${alert.task_id}${alert.task_title ? ` (${alert.task_title})` : ''}` : 'Project-wide'}
                    {alert.employee_name ? ` · Member: ${alert.employee_name}` : ''}
                    {` · Detected ${formatWhen(alert.detected_at)}`}
                    {alert.acknowledged_at ? ` · Acknowledged ${formatWhen(alert.acknowledged_at)}` : ''}
                    {alert.resolved_at ? ` · Resolved ${formatWhen(alert.resolved_at)}` : ''}
                  </p>
                </div>
                {alert.status === 'active' && (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    disabled={ackingId === alert.alert_id}
                    onClick={() => handleAcknowledge(alert.alert_id)}
                  >
                    {ackingId === alert.alert_id ? 'Saving…' : 'Acknowledge'}
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
      <div className="ax-card-grid">
      <Card className="ax-stack">
        <h2>{management.project_name}</h2>
        <p className="ax-hint">
          {Math.round(management.progress.overall_progress_percent ?? 0)}% weighted progress · {management.progress.completed_tasks} completed · {management.progress.in_progress_tasks} in progress · {management.progress.blocked_tasks} blocked · {management.progress.pending_tasks} pending
        </p>
        <ul className="ax-list">
          {management.recommendations.length === 0 && <li>No recommendations returned.</li>}
          {management.recommendations.map((item) => <li key={item}>{item}</li>)}
        </ul>
      </Card>
      <Card className="ax-stack">
        <h2>Delays</h2>
        <p className="ax-hint">Revised completion week {management.revised_completion_week ?? 'unchanged'}</p>
        <ul className="ax-list">
          {management.task_delays.length === 0 && <li>No delays recorded.</li>}
          {management.task_delays.map((item) => (
            <li key={`${item.task_id}-${item.reason}`}>{item.task_title}: {item.delay_hours}h · {item.reason}</li>
          ))}
        </ul>
      </Card>
      <Card className="ax-stack">
        <h2>Team allocation</h2>
        <p className="ax-hint">{employees.length} team members available on this project</p>
        <ul className="ax-list">
          {employees.map((emp) => {
            const empTasks = schedule.filter(
              (s) =>
                s.employee_id === emp.employee_id ||
                s.employee_name.toLowerCase() === emp.employee_name.toLowerCase(),
            )
            const hours = empTasks.reduce((acc, t) => acc + t.total_estimated_hours, 0)
            const isProjectTeam = emp.employee_id.startsWith('TM')
            return (
              <li key={emp.employee_id}>
                <strong>{emp.employee_name}</strong> ({emp.role} · {isProjectTeam ? 'Project Team' : 'Planning Roster'}):{' '}
                {empTasks.length > 0 ? `${empTasks.length} tasks (${hours}h)` : 'Available (unassigned)'}
              </li>
            )
          })}
        </ul>
      </Card>
      <Card className="ax-stack">
        <h2>AI insights</h2>
        {insights?.unavailable ? (
          <p className="ax-hint">{insights.reason || 'Insights are unavailable.'}</p>
        ) : (
          <>
            <p className="ax-hint">{insights?.executive_summary || 'No executive summary returned.'}</p>
            <ul className="ax-list">
              {(insights?.recovery_recommendations ?? []).map((item) => <li key={item}>{item}</li>)}
              {(insights?.identified_risks ?? []).map((item) => <li key={item}>{item}</li>)}
            </ul>
          </>
        )}
      </Card>
      <Card className="ax-stack">
        <h2>Planning risks</h2>
        <p className="ax-hint">{report.planning_report?.risk_analysis?.overall_risk_level || 'No risk level returned'}</p>
        <ul className="ax-list">
          {risks.length === 0 && <li>No planning risks returned.</li>}
          {risks.map((risk) => <li key={risk.title}>{risk.severity}: {risk.title} — {risk.mitigation}</li>)}
        </ul>
      </Card>
    </div>
    </div>
  )
}

const prompts = ['Summarize project status', 'Which tasks need attention?', 'Suggest next priorities']

export function AssistantPage() {
  const { sessionName, chat, question, asking, setQuestion, submitQuestion, clearChat } = useWorkspace()
  if (!sessionName) return <NoSession detail="The assistant answers from a live session and does not change saved project state." />
  return (
    <Card className="ax-stack">
      <div className="flex items-center justify-between">
        <div>
          <strong className="text-base font-semibold text-[var(--ax-ink)]">AI Project Assistant</strong>
          <p className="ax-hint">Answers use session {sessionName} and do not change saved project state.</p>
        </div>
        {chat.length > 0 && (
          <Button variant="ghost" onClick={clearChat} className="text-xs text-[var(--ax-muted)] hover:text-[var(--ax-danger)]">
            Clear conversation
          </Button>
        )}
      </div>

      {chat.length === 0 ? (
        <div className="ax-assistant-empty-state my-4">
          <p className="text-xs text-[var(--ax-muted)] mb-2.5">Suggested questions to get started:</p>
          <div className="flex flex-wrap gap-2">
            {prompts.map((text) => (
              <button
                key={text}
                type="button"
                className="ax-suggest-btn"
                onClick={() => setQuestion(text)}
              >
                <span>{text}</span>
              </button>
            ))}
          </div>
        </div>
      ) : (
        <div className="ax-chat-messages-container my-2" style={{ maxHeight: '520px' }}>
          {chat.map((turn, index) => (
            <div
              key={`${turn.role}-${index}`}
              className={turn.role === 'user' ? 'ax-message-row-user' : 'ax-message-row-bot'}
            >
              {turn.role === 'bot' && (
                <div className="ax-message-avatar">
                  <Bot size={15} />
                </div>
              )}
              <div className={turn.role === 'user' ? 'ax-message-bubble-user' : 'ax-message-bubble-bot'}>
                {turn.role === 'bot' ? (
                  <MarkdownRenderer content={turn.text} />
                ) : (
                  <div className="whitespace-pre-wrap text-xs leading-relaxed">{turn.text}</div>
                )}
              </div>
            </div>
          ))}
          {asking && (
            <div className="ax-message-row-bot">
              <div className="ax-message-avatar animate-pulse">
                <Bot size={15} />
              </div>
              <div className="ax-message-bubble-bot flex items-center gap-2 py-3 px-4">
                <span className="ax-thinking-dot" />
                <span className="text-xs text-[var(--ax-muted)] italic">Thinking with live project context…</span>
              </div>
            </div>
          )}
        </div>
      )}

      {chat.length > 0 && (
        <div className="ax-quick-prompts-bar">
          {prompts.map((text) => (
            <button
              key={text}
              type="button"
              className="ax-quick-chip"
              onClick={() => setQuestion(text)}
              disabled={asking}
            >
              {text}
            </button>
          ))}
        </div>
      )}

      <ChatInput
        value={question}
        onChange={setQuestion}
        onSubmit={submitQuestion}
        disabled={!sessionName}
        loading={asking}
        placeholder="Ask about this session…"
      />
    </Card>
  )
}

export function ActivityPage() {
  const { sessionName, tasks } = useWorkspace()
  const [rows, setRows] = useState<{ task: TaskRow; activities: TaskActivity[]; error: string }[]>([])
  const [loading, setLoading] = useState(false)
  const [failed, setFailed] = useState('')

  useEffect(() => {
    if (!sessionName) return
    let cancelled = false
    async function load() {
      setLoading(true)
      setFailed('')
      try {
        const next = await Promise.all(tasks.map(async (task) => {
          try {
            const payload = await api.taskActivity(sessionName, task.task_id)
            return { task, activities: payload.activities, error: '' }
          } catch (err) {
            return { task, activities: [], error: errorMessage(err, 'Could not load activity') }
          }
        }))
        if (!cancelled) setRows(next)
      } catch (err) {
        if (!cancelled) setFailed(errorMessage(err, 'Could not load activity'))
      } finally {
        if (!cancelled) setLoading(false)
      }
    }
    void load()
    return () => {
      cancelled = true
    }
  }, [sessionName, tasks])

  if (!sessionName) return <NoSession detail="Activity history is the task updates recorded on the management session." />
  if (loading) return <p className="ax-spinner"><span className="ax-spinner-dot" /> Loading activity</p>
  if (failed) return <EmptyState illustration="reports" title="Activity unavailable" message={failed} />
  const recorded = rows.filter((row) => row.activities.length > 0 || row.error)
  if (recorded.length === 0) return <EmptyState illustration="reports" title="No activity yet" message="No task updates have been recorded for this session." />
  return (
    <div className="ax-stack">
      {recorded.map((row) => (
        <Card key={row.task.task_id} className="ax-stack">
          <h2>{row.task.title}</h2>
          {row.error && <p className="ax-hint">{row.error}</p>}
          {row.activities.map((activity, index) => (
            <div key={`${activity.recorded_at}-${index}`}>
              <strong>{activity.updated_by}</strong>
              <p className="ax-hint">{formatWhen(activity.recorded_at)} · {activity.status} · {activity.progress_percent}%</p>
              {activity.comment && <p>{activity.comment}</p>}
              {activity.completed_work && <p className="ax-hint">Done: {activity.completed_work}</p>}
              {activity.remaining_work && <p className="ax-hint">Remaining: {activity.remaining_work}</p>}
              {activity.blockers.length > 0 && <p className="ax-hint">Blockers: {activity.blockers.join(', ')}</p>}
            </div>
          ))}
        </Card>
      ))}
    </div>
  )
}
