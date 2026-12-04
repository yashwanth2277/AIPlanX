import { createContext, type FormEvent } from 'react'
import type {
  CreateDeliverablePayload,
  CreateMilestonePayload,
  Deliverable,
  Employee,
  ManagementReportPayload,
  Milestone,
  MilestonesSummary,
  MonitoringSummary,
  Overview,
  PlanJob,
  ProjectAlert,
  ProjectListItem,
  ScheduledTask,
  SessionSummary,
  TaskRow,
  UpdateDeliverablePayload,
  UpdateMilestonePayload,
} from '../api'

type ChatTurn = { role: 'user' | 'bot'; text: string }

export type WorkspaceContextValue = {
  projectId: number | null
  project: ProjectListItem | null
  sessionName: string
  sessions: SessionSummary[]
  overview: Overview | null
  tasks: TaskRow[]
  employees: Employee[]
  schedule: ScheduledTask[]
  report: ManagementReportPayload | null
  alerts: ProjectAlert[]
  alertSummary: MonitoringSummary | null
  milestones: Milestone[]
  deliverables: Deliverable[]
  milestoneSummary: MilestonesSummary | null
  planDescription: string
  planSessionName: string
  planJob: PlanJob | null
  planning: boolean
  chat: ChatTurn[]
  question: string
  asking: boolean
  assistantOpen: boolean
  selectedTask: TaskRow | null
  progressPercent: number
  taskStatus: string
  actualHours: string
  progressComment: string
  progressBlockers: string
  delayHours: string
  delayReason: string
  delayWeeks: string
  reassignId: string
  reassignReason: string
  setPlanDescription: (value: string) => void
  setPlanSessionName: (value: string) => void
  setQuestion: (value: string) => void
  setAssistantOpen: (open: boolean) => void
  clearChat: () => void
  selectTask: (task: TaskRow) => void
  setProgressPercent: (value: number) => void
  setTaskStatus: (value: string) => void
  setActualHours: (value: string) => void
  setProgressComment: (value: string) => void
  setProgressBlockers: (value: string) => void
  setDelayHours: (value: string) => void
  setDelayReason: (value: string) => void
  setDelayWeeks: (value: string) => void
  setReassignId: (value: string) => void
  setReassignReason: (value: string) => void
  switchSession: (name: string) => void
  reload: () => void
  startPlan: (event: FormEvent) => void
  submitQuestion: (event?: FormEvent) => void
  saveProgress: (event: FormEvent) => void
  saveDelay: (event: FormEvent) => void
  runDelayAnalysis: (event: FormEvent) => void
  saveReassign: (event: FormEvent) => void
  addCollaborator: (employeeId: string, reason?: string) => Promise<void>
  removeCollaborator: (employeeId: string) => Promise<void>
  runMonitoring: () => Promise<void>
  acknowledgeAlert: (alertId: string) => Promise<void>
  createMilestone: (payload: CreateMilestonePayload) => Promise<void>
  updateMilestone: (milestoneId: string, payload: UpdateMilestonePayload) => Promise<void>
  deleteMilestone: (milestoneId: string) => Promise<void>
  createDeliverable: (payload: CreateDeliverablePayload) => Promise<void>
  updateDeliverable: (deliverableId: string, payload: UpdateDeliverablePayload) => Promise<void>
  deleteDeliverable: (deliverableId: string) => Promise<void>
  actionError: string
  setActionError: (val: string) => void
}

export const WorkspaceContext = createContext<WorkspaceContextValue | null>(null)
