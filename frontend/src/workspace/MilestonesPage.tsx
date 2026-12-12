import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { CheckCircle2, Flag, PackageCheck, Pencil, Plus, Trash2 } from 'lucide-react'
import type {
  Deliverable,
  DeliverableStatus,
  LinkedTaskPreview,
  Milestone,
  MilestoneStatus,
  TaskRow,
} from '../api'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { EmptyState } from '../components/ui/EmptyState'
import { Input, TextArea } from '../components/ui/Input'
import { ProgressBar } from '../components/ui/ProgressBar'
import { Select } from '../components/ui/Select'
import { StatusBadge } from '../components/ui/StatusBadge'
import { formatWhen } from '../lib/format'
import { workspaceBase } from '../navigation'
import { useWorkspace } from './useWorkspace'

const MILESTONE_STATUS_LABEL: Record<MilestoneStatus, string> = {
  upcoming: 'Upcoming',
  in_progress: 'In progress',
  completed: 'Completed',
}

const DELIVERABLE_STATUS_LABEL: Record<DeliverableStatus, string> = {
  pending: 'Pending',
  in_progress: 'In progress',
  submitted: 'Submitted',
  accepted: 'Accepted',
}

function TaskSelector({
  tasks,
  selectedIds,
  onToggle,
}: {
  tasks: TaskRow[]
  selectedIds: number[]
  onToggle: (taskId: number) => void
}) {
  if (tasks.length === 0) {
    return <p className="ax-hint">No tasks exist in this session yet.</p>
  }
  return (
    <div
      style={{
        display: 'grid',
        gap: 6,
        maxHeight: 170,
        overflowY: 'auto',
        padding: 10,
        borderRadius: 10,
        border: '1px solid var(--ax-line)',
        background: 'var(--ax-surface-soft)',
      }}
    >
      {tasks.map((task) => {
        const checked = selectedIds.includes(task.task_id)
        return (
          <label
            key={task.task_id}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 8,
              cursor: 'pointer',
              fontSize: '0.86rem',
            }}
          >
            <input
              type="checkbox"
              checked={checked}
              onChange={() => onToggle(task.task_id)}
            />
            <span style={{ flex: 1, minWidth: 0 }}>
              <strong>#{task.task_id}</strong> {task.title}
            </span>
            <span className="ax-hint">
              {task.status} · {Math.round(task.progress_percent)}%
            </span>
          </label>
        )
      })}
    </div>
  )
}

function LinkedTaskButtons({
  linkedTasks,
  onOpenTask,
}: {
  linkedTasks: LinkedTaskPreview[]
  onOpenTask: (taskId: number) => void
}) {
  if (linkedTasks.length === 0) return null
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, marginTop: 8 }}>
      {linkedTasks.map((task) => (
        <button
          key={task.task_id}
          type="button"
          className="ax-btn ax-btn-ghost ax-btn-sm"
          onClick={() => onOpenTask(task.task_id)}
          title={`Open task #${task.task_id} in Tasks & Assignments`}
          style={{ border: '1px solid var(--ax-line)' }}
        >
          #{task.task_id} {task.title} ({Math.round(task.progress_percent)}%)
        </button>
      ))}
    </div>
  )
}

export function MilestonesPage() {
  const {
    sessionName,
    overview,
    tasks,
    selectTask,
    milestones,
    deliverables,
    milestoneSummary,
    createMilestone,
    updateMilestone,
    deleteMilestone,
    createDeliverable,
    updateDeliverable,
    deleteDeliverable,
  } = useWorkspace()
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const base = workspaceBase(pathname)
  const studioPath = base ? `${base}/studio` : '/projects'
  const tasksPath = base ? `${base}/tasks` : '/projects'

  // Filters
  const [milestoneFilter, setMilestoneFilter] = useState<'all' | MilestoneStatus>('all')
  const [deliverableFilter, setDeliverableFilter] = useState<'all' | DeliverableStatus>('all')

  // Milestone form state
  const [showMilestoneForm, setShowMilestoneForm] = useState(false)
  const [editingMilestoneId, setEditingMilestoneId] = useState<string | null>(null)
  const [mTitle, setMTitle] = useState('')
  const [mDescription, setMDescription] = useState('')
  const [mTargetWeek, setMTargetWeek] = useState('')
  const [mTargetDate, setMTargetDate] = useState('')
  const [mStatus, setMStatus] = useState<MilestoneStatus>('upcoming')
  const [mLinkedTaskIds, setMLinkedTaskIds] = useState<number[]>([])
  const [savingMilestone, setSavingMilestone] = useState(false)
  const [confirmDeleteMilestoneId, setConfirmDeleteMilestoneId] = useState<string | null>(null)

  // Deliverable form state
  const [showDeliverableForm, setShowDeliverableForm] = useState(false)
  const [editingDeliverableId, setEditingDeliverableId] = useState<string | null>(null)
  const [dTitle, setDTitle] = useState('')
  const [dCategory, setDCategory] = useState('')
  const [dDescription, setDDescription] = useState('')
  const [dMilestoneId, setDMilestoneId] = useState('')
  const [dDueWeek, setDDueWeek] = useState('')
  const [dDueDate, setDDueDate] = useState('')
  const [dStatus, setDStatus] = useState<DeliverableStatus>('pending')
  const [dLinkedTaskIds, setDLinkedTaskIds] = useState<number[]>([])
  const [savingDeliverable, setSavingDeliverable] = useState(false)
  const [confirmDeleteDeliverableId, setConfirmDeleteDeliverableId] = useState<string | null>(null)

  if (!sessionName || !overview) {
    return (
      <EmptyState
        illustration="neural"
        title="No management session"
        message="Generate a project plan first to define milestones and track deliverables."
        action={<Link to={studioPath} className="ax-btn ax-btn-primary">Open AI Planning Studio</Link>}
      />
    )
  }

  function openTaskInWorkspace(taskId: number) {
    const match = tasks.find((t) => t.task_id === taskId)
    if (match) {
      selectTask(match)
    }
    navigate(tasksPath)
  }

  function resetMilestoneForm() {
    setShowMilestoneForm(false)
    setEditingMilestoneId(null)
    setMTitle('')
    setMDescription('')
    setMTargetWeek('')
    setMTargetDate('')
    setMStatus('upcoming')
    setMLinkedTaskIds([])
  }

  function startCreateMilestone() {
    resetMilestoneForm()
    setShowMilestoneForm(true)
  }

  function startEditMilestone(item: Milestone) {
    setEditingMilestoneId(item.milestone_id)
    setMTitle(item.title)
    setMDescription(item.description || '')
    setMTargetWeek(item.target_week != null ? String(item.target_week) : '')
    setMTargetDate(item.target_date ?? '')
    setMStatus(item.status)
    setMLinkedTaskIds(item.linked_task_ids ?? [])
    setShowMilestoneForm(true)
  }

  function toggleMilestoneTask(taskId: number) {
    setMLinkedTaskIds((prev) =>
      prev.includes(taskId) ? prev.filter((id) => id !== taskId) : [...prev, taskId],
    )
  }

  async function handleSaveMilestone(event: FormEvent) {
    event.preventDefault()
    const trimmed = mTitle.trim()
    if (!trimmed) return
    const parsedWeek = mTargetWeek.trim() ? Number(mTargetWeek) : null
    if (parsedWeek != null && (!Number.isInteger(parsedWeek) || parsedWeek < 1)) return

    setSavingMilestone(true)
    try {
      if (editingMilestoneId) {
        await updateMilestone(editingMilestoneId, {
          title: trimmed,
          description: mDescription.trim(),
          target_week: parsedWeek,
          clear_target_week: parsedWeek == null,
          target_date: mTargetDate || null,
          clear_target_date: !mTargetDate,
          linked_task_ids: mLinkedTaskIds,
          ...(mLinkedTaskIds.length === 0 ? { status: mStatus } : {}),
        })
      } else {
        await createMilestone({
          title: trimmed,
          description: mDescription.trim(),
          target_week: parsedWeek,
          target_date: mTargetDate || null,
          linked_task_ids: mLinkedTaskIds,
          ...(mLinkedTaskIds.length === 0 ? { status: mStatus } : {}),
        })
      }
      resetMilestoneForm()
    } catch {
      // Action error banner already populated by WorkspaceProvider
    } finally {
      setSavingMilestone(false)
    }
  }

  function resetDeliverableForm() {
    setShowDeliverableForm(false)
    setEditingDeliverableId(null)
    setDTitle('')
    setDCategory('')
    setDDescription('')
    setDMilestoneId('')
    setDDueWeek('')
    setDDueDate('')
    setDStatus('pending')
    setDLinkedTaskIds([])
  }

  function startCreateDeliverable() {
    resetDeliverableForm()
    setShowDeliverableForm(true)
  }

  function startEditDeliverable(item: Deliverable) {
    setEditingDeliverableId(item.deliverable_id)
    setDTitle(item.title)
    setDCategory(item.category || '')
    setDDescription(item.description || '')
    setDMilestoneId(item.milestone_id ?? '')
    setDDueWeek(item.due_week != null ? String(item.due_week) : '')
    setDDueDate(item.due_date ?? '')
    setDStatus(item.status)
    setDLinkedTaskIds(item.linked_task_ids ?? [])
    setShowDeliverableForm(true)
  }

  function toggleDeliverableTask(taskId: number) {
    setDLinkedTaskIds((prev) =>
      prev.includes(taskId) ? prev.filter((id) => id !== taskId) : [...prev, taskId],
    )
  }

  async function handleSaveDeliverable(event: FormEvent) {
    event.preventDefault()
    const trimmed = dTitle.trim()
    if (!trimmed) return
    const parsedWeek = dDueWeek.trim() ? Number(dDueWeek) : null
    if (parsedWeek != null && (!Number.isInteger(parsedWeek) || parsedWeek < 1)) return

    setSavingDeliverable(true)
    try {
      if (editingDeliverableId) {
        await updateDeliverable(editingDeliverableId, {
          title: trimmed,
          category: dCategory.trim(),
          description: dDescription.trim(),
          milestone_id: dMilestoneId || null,
          clear_milestone: !dMilestoneId,
          linked_task_ids: dLinkedTaskIds,
          due_week: parsedWeek,
          clear_due_week: parsedWeek == null,
          due_date: dDueDate || null,
          clear_due_date: !dDueDate,
          status: dStatus,
        })
      } else {
        await createDeliverable({
          title: trimmed,
          category: dCategory.trim(),
          description: dDescription.trim(),
          milestone_id: dMilestoneId || null,
          linked_task_ids: dLinkedTaskIds,
          due_week: parsedWeek,
          due_date: dDueDate || null,
          status: dStatus,
        })
      }
      resetDeliverableForm()
    } catch {
      // Action error banner already populated by WorkspaceProvider
    } finally {
      setSavingDeliverable(false)
    }
  }

  const mCounts = milestoneSummary?.milestones ?? {
    total: milestones.length,
    upcoming: milestones.filter((m) => m.status === 'upcoming').length,
    in_progress: milestones.filter((m) => m.status === 'in_progress').length,
    completed: milestones.filter((m) => m.status === 'completed').length,
  }
  const dCounts = milestoneSummary?.deliverables ?? {
    total: deliverables.length,
    pending: deliverables.filter((d) => d.status === 'pending').length,
    in_progress: deliverables.filter((d) => d.status === 'in_progress').length,
    submitted: deliverables.filter((d) => d.status === 'submitted').length,
    accepted: deliverables.filter((d) => d.status === 'accepted').length,
  }
  const nextMilestone = milestoneSummary?.next_milestone
    ?? milestones.find((m) => m.status !== 'completed')
    ?? null

  const filteredMilestones = milestoneFilter === 'all'
    ? milestones
    : milestones.filter((item) => item.status === milestoneFilter)

  const filteredDeliverables = deliverableFilter === 'all'
    ? deliverables
    : deliverables.filter((item) => item.status === deliverableFilter)

  return (
    <div className="ax-stack">
      {/* 1. Summary metrics */}
      <div className="ax-metrics">
        <Card>
          <span className="ax-kicker">Milestones</span>
          <div className="ax-metric-value">{mCounts.completed} / {mCounts.total}</div>
          <p className="ax-hint">{mCounts.in_progress} in progress · {mCounts.upcoming} upcoming</p>
        </Card>
        <Card>
          <span className="ax-kicker">Next milestone</span>
          <div className="ax-metric-value" style={{ fontSize: '1.15rem' }}>
            {nextMilestone ? nextMilestone.title : mCounts.total > 0 ? 'All completed' : 'None yet'}
          </div>
          <p className="ax-hint">
            {nextMilestone
              ? [
                  nextMilestone.target_week ? `Week ${nextMilestone.target_week}` : null,
                  nextMilestone.target_date ?? null,
                  `${Math.round(nextMilestone.progress_percent)}%`,
                ].filter(Boolean).join(' · ')
              : 'Define project checkpoints below'}
          </p>
        </Card>
        <Card>
          <span className="ax-kicker">Deliverables accepted</span>
          <div className="ax-metric-value">{dCounts.accepted} / {dCounts.total}</div>
          <p className="ax-hint">{dCounts.submitted} submitted awaiting acceptance</p>
        </Card>
        <Card>
          <span className="ax-kicker">Deliverables active</span>
          <div className="ax-metric-value">{dCounts.in_progress + dCounts.pending}</div>
          <p className="ax-hint">{dCounts.in_progress} in progress · {dCounts.pending} pending</p>
        </Card>
      </div>

      {/* 2. Milestones section */}
      <section className="ax-stack">
        <div className="ax-spread">
          <div>
            <h2>Milestones</h2>
            <p className="ax-hint">
              Checkpoints whose completion syncs with linked tasks, or can be completed manually when unlinked.
            </p>
          </div>
          <div className="ax-actions">
            <Select
              aria-label="Filter milestones"
              value={milestoneFilter}
              onChange={(event) => setMilestoneFilter(event.target.value as 'all' | MilestoneStatus)}
            >
              <option value="all">All ({milestones.length})</option>
              <option value="upcoming">Upcoming ({mCounts.upcoming})</option>
              <option value="in_progress">In progress ({mCounts.in_progress})</option>
              <option value="completed">Completed ({mCounts.completed})</option>
            </Select>
            <Button onClick={startCreateMilestone}>
              <Plus size={15} /> Add milestone
            </Button>
          </div>
        </div>

        {showMilestoneForm && (
          <Card>
            <form className="ax-stack" onSubmit={handleSaveMilestone}>
              <div className="ax-spread">
                <h3>{editingMilestoneId ? `Edit milestone ${editingMilestoneId}` : 'New milestone'}</h3>
                <Button type="button" variant="ghost" size="sm" onClick={resetMilestoneForm}>
                  Cancel
                </Button>
              </div>
              <div className="ax-form-grid">
                <Input
                  label="Title"
                  required
                  value={mTitle}
                  onChange={(e) => setMTitle(e.target.value)}
                  placeholder="e.g. Beta Release"
                />
                <Input
                  label="Target week (optional)"
                  type="number"
                  min={1}
                  value={mTargetWeek}
                  onChange={(e) => setMTargetWeek(e.target.value)}
                  placeholder="e.g. 3"
                />
                <Input
                  label="Target date (optional)"
                  type="date"
                  value={mTargetDate}
                  onChange={(e) => setMTargetDate(e.target.value)}
                />
                <Select
                  label="Status"
                  value={mStatus}
                  disabled={mLinkedTaskIds.length > 0}
                  onChange={(e) => setMStatus(e.target.value as MilestoneStatus)}
                  hint={mLinkedTaskIds.length > 0 ? 'Derived automatically from linked tasks' : undefined}
                >
                  <option value="upcoming">Upcoming</option>
                  <option value="in_progress">In progress</option>
                  <option value="completed">Completed</option>
                </Select>
              </div>
              <TextArea
                label="Description"
                rows={2}
                value={mDescription}
                onChange={(e) => setMDescription(e.target.value)}
                placeholder="Exit criteria or scope for this milestone"
              />
              <div className="ax-field">
                <span>Linked tasks ({mLinkedTaskIds.length} selected)</span>
                <TaskSelector
                  tasks={tasks}
                  selectedIds={mLinkedTaskIds}
                  onToggle={toggleMilestoneTask}
                />
              </div>
              <div className="ax-actions">
                <Button type="submit" disabled={savingMilestone || !mTitle.trim()}>
                  {savingMilestone ? 'Saving...' : editingMilestoneId ? 'Save milestone' : 'Create milestone'}
                </Button>
                <Button type="button" variant="ghost" onClick={resetMilestoneForm}>
                  Cancel
                </Button>
              </div>
            </form>
          </Card>
        )}

        {filteredMilestones.length === 0 ? (
          <EmptyState
            icon={Flag}
            illustration="milestones"
            title={milestones.length === 0 ? 'No milestones defined yet' : 'No milestones match this filter'}
            message={
              milestones.length === 0
                ? 'Add milestones to group linked tasks into measurable project checkpoints.'
                : 'Change the status filter above to see other milestones.'
            }
            action={
              milestones.length === 0
                ? <Button onClick={startCreateMilestone}><Plus size={15} /> Add first milestone</Button>
                : undefined
            }
          />
        ) : (
          <div className="ax-stack">
            {filteredMilestones.map((item) => {
              const targetBits = [
                item.target_week != null ? `Week ${item.target_week}` : null,
                item.target_date ?? null,
                `${item.deliverable_count} deliverable${item.deliverable_count === 1 ? '' : 's'}`,
              ].filter(Boolean)
              const hasLinkedTasks = item.linked_task_ids.length > 0

              return (
                <Card key={item.milestone_id} className="ax-stack" style={{ gap: 12 }}>
                  <div className="ax-spread">
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        <span className="ax-kicker">{item.milestone_id}</span>
                        <StatusBadge label={MILESTONE_STATUS_LABEL[item.status]} />
                        {targetBits.length > 0 && <span className="ax-hint">{targetBits.join(' · ')}</span>}
                      </div>
                      <h3 style={{ marginTop: 4 }}>{item.title}</h3>
                      {item.description && <p className="ax-hint" style={{ marginTop: 4 }}>{item.description}</p>}
                    </div>
                    <div className="ax-actions">
                      {!hasLinkedTasks && item.status !== 'completed' && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => updateMilestone(item.milestone_id, { status: 'completed' })}
                        >
                          <CheckCircle2 size={14} /> Complete
                        </Button>
                      )}
                      <Button size="sm" variant="ghost" onClick={() => startEditMilestone(item)}>
                        <Pencil size={14} /> Edit
                      </Button>
                      {confirmDeleteMilestoneId === item.milestone_id ? (
                        <>
                          <Button
                            size="sm"
                            variant="danger"
                            onClick={async () => {
                              await deleteMilestone(item.milestone_id)
                              setConfirmDeleteMilestoneId(null)
                            }}
                          >
                            Confirm delete
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setConfirmDeleteMilestoneId(null)}>
                            Cancel
                          </Button>
                        </>
                      ) : (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setConfirmDeleteMilestoneId(item.milestone_id)}
                        >
                          <Trash2 size={14} /> Delete
                        </Button>
                      )}
                    </div>
                  </div>

                  <div>
                    <ProgressBar
                      value={item.progress_percent}
                      label={
                        item.total_linked_tasks > 0
                          ? `${item.completed_task_count} of ${item.total_linked_tasks} linked tasks completed`
                          : 'No linked tasks (manual completion)'
                      }
                    />
                    <LinkedTaskButtons linkedTasks={item.linked_tasks} onOpenTask={openTaskInWorkspace} />
                  </div>

                  {item.completed_at && (
                    <p className="ax-hint">Completed {formatWhen(item.completed_at)}</p>
                  )}
                </Card>
              )
            })}
          </div>
        )}
      </section>

      {/* 3. Deliverables section */}
      <section className="ax-stack">
        <div className="ax-spread">
          <div>
            <h2>Deliverables</h2>
            <p className="ax-hint">Concrete outputs expected from the project, with submission and acceptance tracking.</p>
          </div>
          <div className="ax-actions">
            <Select
              aria-label="Filter deliverables"
              value={deliverableFilter}
              onChange={(event) => setDeliverableFilter(event.target.value as 'all' | DeliverableStatus)}
            >
              <option value="all">All ({deliverables.length})</option>
              <option value="pending">Pending ({dCounts.pending})</option>
              <option value="in_progress">In progress ({dCounts.in_progress})</option>
              <option value="submitted">Submitted ({dCounts.submitted})</option>
              <option value="accepted">Accepted ({dCounts.accepted})</option>
            </Select>
            <Button onClick={startCreateDeliverable}>
              <Plus size={15} /> Add deliverable
            </Button>
          </div>
        </div>

        {showDeliverableForm && (
          <Card>
            <form className="ax-stack" onSubmit={handleSaveDeliverable}>
              <div className="ax-spread">
                <h3>{editingDeliverableId ? `Edit deliverable ${editingDeliverableId}` : 'New deliverable'}</h3>
                <Button type="button" variant="ghost" size="sm" onClick={resetDeliverableForm}>
                  Cancel
                </Button>
              </div>
              <div className="ax-form-grid">
                <Input
                  label="Title"
                  required
                  value={dTitle}
                  onChange={(e) => setDTitle(e.target.value)}
                  placeholder="e.g. API Specification Document"
                />
                <Input
                  label="Category (optional)"
                  value={dCategory}
                  onChange={(e) => setDCategory(e.target.value)}
                  placeholder="e.g. Documentation, Release, Report"
                />
                <Select
                  label="Milestone (optional)"
                  value={dMilestoneId}
                  onChange={(e) => setDMilestoneId(e.target.value)}
                >
                  <option value="">None</option>
                  {milestones.map((m) => (
                    <option key={m.milestone_id} value={m.milestone_id}>
                      {m.milestone_id}: {m.title}
                    </option>
                  ))}
                </Select>
                <Select
                  label="Status"
                  value={dStatus}
                  onChange={(e) => setDStatus(e.target.value as DeliverableStatus)}
                >
                  <option value="pending">Pending</option>
                  <option value="in_progress">In progress</option>
                  <option value="submitted">Submitted</option>
                  <option value="accepted">Accepted</option>
                </Select>
                <Input
                  label="Due week (optional)"
                  type="number"
                  min={1}
                  value={dDueWeek}
                  onChange={(e) => setDDueWeek(e.target.value)}
                  placeholder="e.g. 2"
                />
                <Input
                  label="Due date (optional)"
                  type="date"
                  value={dDueDate}
                  onChange={(e) => setDDueDate(e.target.value)}
                />
              </div>
              <TextArea
                label="Description"
                rows={2}
                value={dDescription}
                onChange={(e) => setDDescription(e.target.value)}
                placeholder="Acceptance criteria or expected output summary"
              />
              <div className="ax-field">
                <span>Linked tasks ({dLinkedTaskIds.length} selected)</span>
                <TaskSelector
                  tasks={tasks}
                  selectedIds={dLinkedTaskIds}
                  onToggle={toggleDeliverableTask}
                />
              </div>
              <div className="ax-actions">
                <Button type="submit" disabled={savingDeliverable || !dTitle.trim()}>
                  {savingDeliverable ? 'Saving...' : editingDeliverableId ? 'Save deliverable' : 'Create deliverable'}
                </Button>
                <Button type="button" variant="ghost" onClick={resetDeliverableForm}>
                  Cancel
                </Button>
              </div>
            </form>
          </Card>
        )}

        {filteredDeliverables.length === 0 ? (
          <EmptyState
            icon={PackageCheck}
            illustration="milestones"
            title={deliverables.length === 0 ? 'No deliverables tracked yet' : 'No deliverables match this filter'}
            message={
              deliverables.length === 0
                ? 'Track concrete documents, releases, or handoffs linked to your milestones and tasks.'
                : 'Change the status filter above to view other deliverables.'
            }
            action={
              deliverables.length === 0
                ? <Button onClick={startCreateDeliverable}><Plus size={15} /> Add first deliverable</Button>
                : undefined
            }
          />
        ) : (
          <div className="ax-stack">
            {filteredDeliverables.map((item) => {
              const metaBits = [
                item.category || null,
                item.milestone_title ? `${item.milestone_id}: ${item.milestone_title}` : null,
                item.due_week != null ? `Week ${item.due_week}` : null,
                item.due_date ?? null,
              ].filter(Boolean)

              return (
                <Card key={item.deliverable_id} className="ax-stack" style={{ gap: 10 }}>
                  <div className="ax-spread">
                    <div style={{ minWidth: 0, flex: 1 }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                        <span className="ax-kicker">{item.deliverable_id}</span>
                        <StatusBadge label={DELIVERABLE_STATUS_LABEL[item.status]} />
                        {metaBits.length > 0 && <span className="ax-hint">{metaBits.join(' · ')}</span>}
                      </div>
                      <h3 style={{ marginTop: 4 }}>{item.title}</h3>
                      {item.description && <p className="ax-hint" style={{ marginTop: 4 }}>{item.description}</p>}
                    </div>
                    <div className="ax-actions">
                      <Select
                        aria-label={`Status for ${item.title}`}
                        value={item.status}
                        onChange={(e) =>
                          updateDeliverable(item.deliverable_id, {
                            status: e.target.value as DeliverableStatus,
                          })
                        }
                      >
                        <option value="pending">Pending</option>
                        <option value="in_progress">In progress</option>
                        <option value="submitted">Submitted</option>
                        <option value="accepted">Accepted</option>
                      </Select>
                      <Button size="sm" variant="ghost" onClick={() => startEditDeliverable(item)}>
                        <Pencil size={14} /> Edit
                      </Button>
                      {confirmDeleteDeliverableId === item.deliverable_id ? (
                        <>
                          <Button
                            size="sm"
                            variant="danger"
                            onClick={async () => {
                              await deleteDeliverable(item.deliverable_id)
                              setConfirmDeleteDeliverableId(null)
                            }}
                          >
                            Confirm delete
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => setConfirmDeleteDeliverableId(null)}>
                            Cancel
                          </Button>
                        </>
                      ) : (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => setConfirmDeleteDeliverableId(item.deliverable_id)}
                        >
                          <Trash2 size={14} /> Delete
                        </Button>
                      )}
                    </div>
                  </div>

                  <LinkedTaskButtons linkedTasks={item.linked_tasks} onOpenTask={openTaskInWorkspace} />

                  {(item.submitted_at || item.accepted_at) && (
                    <p className="ax-hint">
                      {item.submitted_at ? `Submitted ${formatWhen(item.submitted_at)}` : ''}
                      {item.submitted_at && item.accepted_at ? ' · ' : ''}
                      {item.accepted_at ? `Accepted ${formatWhen(item.accepted_at)}` : ''}
                    </p>
                  )}
                </Card>
              )
            })}
          </div>
        )}
      </section>
    </div>
  )
}
