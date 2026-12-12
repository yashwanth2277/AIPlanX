import { useId, useMemo, useState, type ReactNode } from 'react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import {
  Activity,
  AlertTriangle,
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Layers,
  ShieldAlert,
  TrendingUp,
  Users,
} from 'lucide-react'
import { Link } from 'react-router-dom'
import type {
  ManagementReportPayload,
  Overview,
  ProjectAlert,
  TaskRow,
} from '../api'
import type { BadgeTone } from '../components/ui/badgeTone'
import { cn } from '../lib/cn'
import { useTheme } from '../theme/useTheme'

function Badge({ tone, children }: { tone: BadgeTone; children: ReactNode }) {
  return (
    <span className={cn('ax-badge', `ax-badge-${tone}`)}>
      <i />
      {children}
    </span>
  )
}

type TaskNavigator = (taskId: number) => void
type TaskStatusKey = 'completed' | 'in_progress' | 'pending' | 'blocked'

interface PlotPalette {
  grid: string
  axis: string
  ink: string
  muted: string
  surface: string
  raised: string
  border: string
  violet: string
  lavender: string
  blue: string
  magenta: string
  teal: string
  mint: string
  gold: string
  coral: string
}

function usePlotTheme(): PlotPalette {
  const { resolved } = useTheme()
  return useMemo(() => {
    if (resolved === 'light') {
      return {
        grid: '#E2DDE9',
        axis: '#746D7E',
        ink: '#241F2D',
        muted: '#746D7E',
        surface: '#FFFFFF',
        raised: '#F0EDF5',
        border: '#E2DDE9',
        violet: '#7048C8',
        lavender: '#5C38B0',
        blue: '#3479C8',
        magenta: '#B84B98',
        teal: '#218B7B',
        mint: '#287C55',
        gold: '#98702D',
        coral: '#CB5752',
      }
    }
    return {
      grid: '#39304B',
      axis: '#B8ADC9',
      ink: '#FAF7FF',
      muted: '#B8ADC9',
      surface: '#1E192B',
      raised: '#29213A',
      border: '#39304B',
      violet: '#A77BFF',
      lavender: '#CBB0FF',
      blue: '#55A5FF',
      magenta: '#F06BCB',
      teal: '#42D6BD',
      mint: '#78E3A0',
      gold: '#F2C36F',
      coral: '#FF827F',
    }
  }, [resolved])
}

function round1(value: number): number {
  return Math.round(value * 10) / 10
}

function clampPercent(value: number): number {
  if (!Number.isFinite(value)) return 0
  return Math.max(0, Math.min(100, value))
}

function normalizeTaskStatus(raw: string): TaskStatusKey {
  const lower = raw.toLowerCase()
  if (lower === 'completed') return 'completed'
  if (lower === 'in_progress' || lower === 'in progress') return 'in_progress'
  if (lower === 'blocked') return 'blocked'
  return 'pending'
}

function statusLabel(status: TaskStatusKey): string {
  switch (status) {
    case 'completed':
      return 'Completed'
    case 'in_progress':
      return 'In Progress'
    case 'blocked':
      return 'Blocked'
    default:
      return 'Pending'
  }
}

function statusTone(status: TaskStatusKey): BadgeTone {
  switch (status) {
    case 'completed':
      return 'success'
    case 'in_progress':
      return 'accent'
    case 'blocked':
      return 'danger'
    default:
      return 'neutral'
  }
}

function ChartTooltipBox({
  title,
  subtitle,
  rows,
}: {
  title: string
  subtitle?: string
  rows: { label: string; value: string; color?: string }[]
}) {
  return (
    <div className="ax-chart-tooltip">
      <div className="ax-chart-tooltip-head">
        <strong>{title}</strong>
        {subtitle && <span>{subtitle}</span>}
      </div>
      <div className="ax-chart-tooltip-rows">
        {rows.map((row) => (
          <div key={row.label} className="ax-chart-tooltip-row">
            <span className="ax-chart-tooltip-key">
              {row.color && <i className="ax-chart-dot" style={{ background: row.color }} />}
              {row.label}
            </span>
            <strong>{row.value}</strong>
          </div>
        ))}
      </div>
    </div>
  )
}

/* ============================================================================
 * GRAPH 1: PROJECT PROGRESS — Fluid Gradient Progress Landscape
 * ==========================================================================*/

export function ProjectProgressGraph({
  overview,
  tasks,
}: {
  overview: Overview
  tasks: TaskRow[]
}) {
  const uid = useId().replace(/:/g, '')
  const palette = usePlotTheme()
  const [hoveredSegment, setHoveredSegment] = useState<'completed' | 'active' | 'remaining' | null>(null)

  const breakdown = useMemo(() => {
    const totalHours = tasks.reduce((acc, t) => acc + Math.max(0, Number(t.estimated_hours) || 0), 0)
    const completedHours = tasks
      .filter((t) => normalizeTaskStatus(t.status) === 'completed')
      .reduce((acc, t) => acc + Math.max(0, Number(t.estimated_hours) || 0), 0)
    const activeWeightedHours = tasks
      .filter((t) => normalizeTaskStatus(t.status) !== 'completed')
      .reduce(
        (acc, t) => acc + Math.max(0, Number(t.estimated_hours) || 0) * (clampPercent(t.progress_percent) / 100),
        0,
      )
    const loggedHours =
      typeof overview.progress.actual_hours_spent === 'number'
        ? overview.progress.actual_hours_spent
        : tasks.reduce((acc, t) => acc + Math.max(0, Number(t.actual_hours_spent) || 0), 0)

    const overall = round1(clampPercent(overview.progress.overall_percent))
    if (totalHours <= 0) {
      return {
        totalHours: 0,
        completedHours: 0,
        activeWeightedHours: 0,
        remainingHours: 0,
        loggedHours: round1(loggedHours),
        completedShare: overall,
        activeShare: 0,
        remainingShare: round1(100 - overall),
        overall,
      }
    }

    const completedShare = clampPercent((completedHours / totalHours) * 100)
    const rawActiveShare = clampPercent((activeWeightedHours / totalHours) * 100)
    const activeShare = Math.min(rawActiveShare, Math.max(0, 100 - completedShare))
    const remainingShare = Math.max(0, 100 - completedShare - activeShare)
    const remainingHours = Math.max(0, totalHours - completedHours - activeWeightedHours)

    return {
      totalHours: round1(totalHours),
      completedHours: round1(completedHours),
      activeWeightedHours: round1(activeWeightedHours),
      remainingHours: round1(remainingHours),
      loggedHours: round1(loggedHours),
      completedShare: round1(completedShare),
      activeShare: round1(activeShare),
      remainingShare: round1(remainingShare),
      overall,
    }
  }, [overview.progress, tasks])

  const fillWidth = breakdown.overall

  const segmentDetails = {
    completed: {
      title: 'Completed effort',
      detail: `${overview.progress.completed} completed tasks · ${breakdown.completedHours}h of ${breakdown.totalHours}h`,
      pct: `${breakdown.completedShare}%`,
    },
    active: {
      title: 'Partial in-progress credit',
      detail: `Weighted from ${overview.progress.in_progress + overview.progress.blocked} unfinished tasks with progress`,
      pct: `${breakdown.activeShare}%`,
    },
    remaining: {
      title: 'Remaining scope',
      detail: `${breakdown.remainingHours}h unweighted remaining across incomplete tasks`,
      pct: `${breakdown.remainingShare}%`,
    },
  }

  const activeCallout = hoveredSegment ? segmentDetails[hoveredSegment] : null

  return (
    <section className="ax-card ax-card-pad ax-progress-hero" aria-label="Project progress landscape">
      <div className="ax-progress-hero-bg" aria-hidden="true">
        <svg viewBox="0 0 900 180" preserveAspectRatio="none" className="ax-progress-landscape-svg">
          <defs>
            <linearGradient id={`pp-wave-a-${uid}`} x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor={palette.mint} stopOpacity="0.34" />
              <stop offset="50%" stopColor={palette.teal} stopOpacity="0.24" />
              <stop offset="100%" stopColor={palette.violet} stopOpacity="0.3" />
            </linearGradient>
            <linearGradient id={`pp-wave-b-${uid}`} x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor={palette.blue} stopOpacity="0.18" />
              <stop offset="65%" stopColor={palette.magenta} stopOpacity="0.14" />
              <stop offset="100%" stopColor={palette.teal} stopOpacity="0.18" />
            </linearGradient>
          </defs>
          <path
            d="M0,126 C150,74 285,156 460,108 C635,60 760,132 900,82 L900,180 L0,180 Z"
            fill={`url(#pp-wave-b-${uid})`}
          />
          <path
            d="M0,140 C190,98 310,162 510,118 C690,78 785,144 900,106 L900,180 L0,180 Z"
            fill={`url(#pp-wave-a-${uid})`}
          />
        </svg>
      </div>

      <div className="ax-progress-hero-content">
        <div className="ax-analytics-head">
          <div>
            <span className="ax-eyebrow">Effort-weighted completion</span>
            <div className="ax-progress-hero-title">
              <h2>Project Progress</h2>
              <span className="ax-progress-big-pct">{breakdown.overall}%</span>
            </div>
          </div>
          <div className="ax-progress-chip-row">
            <span className="ax-metric-pill">
              <CheckCircle2 size={13} />
              {overview.progress.completed}/{overview.progress.total_tasks} tasks done
            </span>
            <span className="ax-metric-pill">
              <Clock size={13} />
              {breakdown.loggedHours}h logged / {breakdown.totalHours}h est.
            </span>
          </div>
        </div>

        <div
          className="ax-landscape-track"
          role="img"
          aria-label={`Overall weighted project completion is ${breakdown.overall}%: ${breakdown.completedShare}% from completed tasks, ${breakdown.activeShare}% from active progress, ${breakdown.remainingShare}% remaining`}
        >
          <div
            className="ax-landscape-fill"
            style={{ width: `${Math.max(fillWidth, 0)}%` }}
          >
            <div
              className={`ax-landscape-seg ax-landscape-seg-completed${hoveredSegment === 'completed' ? ' is-active' : ''}`}
              style={{
                width: fillWidth > 0 ? `${(breakdown.completedShare / fillWidth) * 100}%` : '0%',
              }}
              onMouseEnter={() => setHoveredSegment('completed')}
              onMouseLeave={() => setHoveredSegment(null)}
            />
            <div
              className={`ax-landscape-seg ax-landscape-seg-active${hoveredSegment === 'active' ? ' is-active' : ''}`}
              style={{
                width: fillWidth > 0 ? `${(breakdown.activeShare / fillWidth) * 100}%` : '0%',
              }}
              onMouseEnter={() => setHoveredSegment('active')}
              onMouseLeave={() => setHoveredSegment(null)}
            />
          </div>
          <button
            type="button"
            className={`ax-landscape-remaining-hit${hoveredSegment === 'remaining' ? ' is-active' : ''}`}
            onMouseEnter={() => setHoveredSegment('remaining')}
            onMouseLeave={() => setHoveredSegment(null)}
            onFocus={() => setHoveredSegment('remaining')}
            onBlur={() => setHoveredSegment(null)}
            aria-label={`Remaining scope ${breakdown.remainingShare}% (${breakdown.remainingHours} hours)`}
          />
          <div
            className="ax-landscape-marker"
            style={{ left: `clamp(12px, ${fillWidth}%, calc(100% - 12px))` }}
            aria-hidden="true"
          />
        </div>

        <div className="ax-progress-hero-foot">
          <div className="ax-legend-row">
            <button
              type="button"
              className={`ax-legend-pill${hoveredSegment === 'completed' ? ' is-selected' : ''}`}
              onMouseEnter={() => setHoveredSegment('completed')}
              onMouseLeave={() => setHoveredSegment(null)}
              onClick={() => setHoveredSegment((cur) => (cur === 'completed' ? null : 'completed'))}
            >
              <i className="ax-chart-dot" style={{ background: palette.mint }} />
              Completed: {breakdown.completedShare}% ({breakdown.completedHours}h)
            </button>
            <button
              type="button"
              className={`ax-legend-pill${hoveredSegment === 'active' ? ' is-selected' : ''}`}
              onMouseEnter={() => setHoveredSegment('active')}
              onMouseLeave={() => setHoveredSegment(null)}
              onClick={() => setHoveredSegment((cur) => (cur === 'active' ? null : 'active'))}
            >
              <i className="ax-chart-dot" style={{ background: palette.blue }} />
              In-progress credit: {breakdown.activeShare}% ({breakdown.activeWeightedHours}h)
            </button>
            <button
              type="button"
              className={`ax-legend-pill${hoveredSegment === 'remaining' ? ' is-selected' : ''}`}
              onMouseEnter={() => setHoveredSegment('remaining')}
              onMouseLeave={() => setHoveredSegment(null)}
              onClick={() => setHoveredSegment((cur) => (cur === 'remaining' ? null : 'remaining'))}
            >
              <i className="ax-chart-dot" style={{ background: palette.grid }} />
              Remaining: {breakdown.remainingShare}% ({breakdown.remainingHours}h)
            </button>
          </div>

          <div className="ax-progress-callout" role="status" aria-live="polite">
            {activeCallout ? (
              <>
                <strong>{activeCallout.title} ({activeCallout.pct}):</strong>{' '}
                <span>{activeCallout.detail}</span>
              </>
            ) : (
              <span>Hover or select a segment to inspect hours completed vs remaining scope.</span>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}

/* ============================================================================
 * GRAPH 2: ACTUAL VS PLANNED PROGRESS — Flowing Comparison Curves
 * ==========================================================================*/

export function ActualVsPlannedGraph({
  overview,
  timelineLink,
}: {
  overview: Overview
  timelineLink?: string
}) {
  const uid = useId().replace(/:/g, '')
  const palette = usePlotTheme()
  const [showPlanned, setShowPlanned] = useState(true)
  const [showActual, setShowActual] = useState(true)

  const series = useMemo(() => {
    return overview.chart.map((point) => ({
      ...point,
      gap: round1(point.actual - point.planned),
    }))
  }, [overview.chart])

  const summary = useMemo(() => {
    if (series.length === 0) {
      return null
    }
    const latest = series[series.length - 1]
    const gap = round1(latest.actual - latest.planned)
    const status = gap > 2 ? 'ahead' : gap < -2 ? 'behind' : 'on-track'
    const explanation =
      status === 'ahead'
        ? `Actual execution leads planned completion by +${gap} pts as of ${latest.week}.`
        : status === 'behind'
          ? `Actual execution trails the ${latest.week} baseline by ${Math.abs(gap)} pts.`
          : `Execution tracks closely within ±2 pts of plan at ${latest.week}.`
    return { latest, gap, status, explanation }
  }, [series])

  function toggleSeries(target: 'planned' | 'actual') {
    if (target === 'planned') {
      if (showPlanned && !showActual) return
      setShowPlanned((v) => !v)
    } else {
      if (showActual && !showPlanned) return
      setShowActual((v) => !v)
    }
  }

  return (
    <section className="ax-card ax-card-pad ax-analytics-card">
      <div className="ax-analytics-head">
        <div>
          <span className="ax-eyebrow">Cumulative trajectory</span>
          <h2>Actual vs Planned Progress</h2>
        </div>
        <div className="ax-progress-chip-row">
          {summary && (
            <Badge
              tone={
                summary.status === 'ahead'
                  ? 'success'
                  : summary.status === 'behind'
                    ? 'danger'
                    : 'accent'
              }
            >
              {summary.gap >= 0 ? `+${summary.gap}` : summary.gap} pts ({summary.latest.week})
            </Badge>
          )}
          {timelineLink && (
            <Link to={timelineLink} className="ax-btn ax-btn-ghost ax-btn-sm">
              Timeline
            </Link>
          )}
        </div>
      </div>

      <div className="ax-legend-row" style={{ marginTop: 10 }}>
        <button
          type="button"
          className={`ax-legend-pill${showPlanned ? ' is-selected' : ' is-muted'}`}
          onClick={() => toggleSeries('planned')}
          aria-pressed={showPlanned}
        >
          <i className="ax-chart-dot" style={{ background: palette.magenta }} />
          Planned curve
        </button>
        <button
          type="button"
          className={`ax-legend-pill${showActual ? ' is-selected' : ' is-muted'}`}
          onClick={() => toggleSeries('actual')}
          aria-pressed={showActual}
        >
          <i className="ax-chart-dot" style={{ background: palette.teal }} />
          Actual curve
        </button>
        <span className="ax-hint" style={{ marginLeft: 'auto', fontSize: '0.76rem' }}>
          Click legend to compare
        </span>
      </div>

      {series.length === 0 ? (
        <p className="ax-hint" style={{ marginTop: 18 }}>
          No scheduled weekly progress series is stored for this session yet.
        </p>
      ) : (
        <div className="ax-chart ax-chart-tall">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={series} margin={{ top: 14, right: 12, left: -18, bottom: 2 }}>
              <defs>
                <linearGradient id={`ap-plan-${uid}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={palette.magenta} stopOpacity={0.34} />
                  <stop offset="100%" stopColor={palette.magenta} stopOpacity={0.02} />
                </linearGradient>
                <linearGradient id={`ap-act-${uid}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={palette.teal} stopOpacity={0.42} />
                  <stop offset="100%" stopColor={palette.teal} stopOpacity={0.03} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 4" stroke={palette.grid} vertical={false} />
              <XAxis
                dataKey="week"
                stroke={palette.axis}
                fontSize={12}
                tickLine={false}
                axisLine={{ stroke: palette.grid }}
              />
              <YAxis
                domain={[0, 100]}
                stroke={palette.axis}
                fontSize={12}
                tickLine={false}
                axisLine={false}
                unit="%"
              />
              <Tooltip
                cursor={{ stroke: palette.violet, strokeOpacity: 0.45, strokeDasharray: '4 4' }}
                content={({ active, payload, label }) => {
                  if (!active || !payload?.length) return null
                  const datum = payload[0]?.payload as { week: string; planned: number; actual: number; gap: number }
                  const gapPrefix = datum.gap > 0 ? '+' : ''
                  const varianceLabel =
                    datum.gap > 0
                      ? `${gapPrefix}${datum.gap} pts ahead`
                      : datum.gap < 0
                        ? `${datum.gap} pts behind`
                        : 'On baseline'
                  return (
                    <ChartTooltipBox
                      title={String(label ?? datum.week)}
                      subtitle={varianceLabel}
                      rows={[
                        { label: 'Planned', value: `${datum.planned}%`, color: palette.magenta },
                        { label: 'Actual', value: `${datum.actual}%`, color: palette.teal },
                        {
                          label: 'Variance',
                          value: `${gapPrefix}${datum.gap}%`,
                          color: datum.gap >= 0 ? palette.mint : palette.coral,
                        },
                      ]}
                    />
                  )
                }}
              />
              {showPlanned && (
                <Area
                  type="monotone"
                  dataKey="planned"
                  name="Planned"
                  stroke={palette.magenta}
                  strokeWidth={2.5}
                  strokeDasharray="6 4"
                  fill={`url(#ap-plan-${uid})`}
                  activeDot={{ r: 5, fill: palette.magenta, stroke: palette.surface, strokeWidth: 2 }}
                />
              )}
              {showActual && (
                <Area
                  type="monotone"
                  dataKey="actual"
                  name="Actual"
                  stroke={palette.teal}
                  strokeWidth={3}
                  fill={`url(#ap-act-${uid})`}
                  activeDot={{ r: 6, fill: palette.teal, stroke: palette.surface, strokeWidth: 2 }}
                />
              )}
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      {summary && (
        <p className="ax-chart-footnote">
          <TrendingUp size={14} />
          <span>{summary.explanation}</span>
        </p>
      )}
    </section>
  )
}

/* ============================================================================
 * GRAPH 3: SCHEDULE HEALTH — Animated Radial Multi-Ring Gauge
 * ==========================================================================*/

type HealthFactorKey = 'schedule' | 'delivery' | 'resources'

export function ScheduleHealthGauge({
  overview,
  reportsLink,
  onOpenTask,
}: {
  overview: Overview
  reportsLink: string
  onOpenTask: TaskNavigator
}) {
  const uid = useId().replace(/:/g, '')
  const palette = usePlotTheme()
  const [activeFactor, setActiveFactor] = useState<HealthFactorKey>('schedule')

  const score = clampPercent(Math.round(overview.health.score))
  const statusToneKey = score >= 75 ? 'success' : score >= 45 ? 'warning' : 'danger'
  const arcColor =
    statusToneKey === 'success'
      ? palette.mint
      : statusToneKey === 'warning'
        ? palette.gold
        : palette.coral
  const arcEndColor =
    statusToneKey === 'success'
      ? palette.teal
      : statusToneKey === 'warning'
        ? palette.violet
        : palette.magenta

  const radius = 82
  const circumference = 2 * Math.PI * radius
  const sweepFraction = 240 / 360
  const trackLength = circumference * sweepFraction
  const progressLength = trackLength * (score / 100)

  const sched = overview.schedule_summary
  const team = overview.team_workload

  const factors: {
    key: HealthFactorKey
    label: string
    value: number
    color: string
    detail: string
  }[] = [
    {
      key: 'schedule',
      label: 'Schedule',
      value: clampPercent(overview.health.schedule),
      color: palette.teal,
      detail: sched
        ? `${sched.delayed_task_count} delayed task(s) · ${round1(sched.total_delay_hours)}h logged delay`
        : 'Schedule adherence index across active assignments.',
    },
    {
      key: 'delivery',
      label: 'Delivery',
      value: clampPercent(overview.health.delivery),
      color: palette.blue,
      detail: `${overview.progress.blocked} blocked · ${overview.progress.at_risk} at-risk task(s)`,
    },
    {
      key: 'resources',
      label: 'Resources',
      value: clampPercent(overview.health.resources),
      color: palette.violet,
      detail: team
        ? `${team.overloaded_count} overloaded · ${team.imbalance_detected ? 'imbalance flagged' : 'capacity balanced'}`
        : 'Assignment coverage across operational tasks.',
    },
  ]

  const currentFactor = factors.find((f) => f.key === activeFactor) ?? factors[0]
  const delayedFirst = sched?.delayed_tasks[0] ?? null
  const upcomingFirst = sched?.upcoming_tasks[0] ?? null

  return (
    <section className="ax-card ax-card-pad ax-analytics-card">
      <div className="ax-analytics-head">
        <div>
          <span className="ax-eyebrow">Composite health index</span>
          <h2>Schedule Health</h2>
        </div>
        <div className="ax-progress-chip-row">
          <Badge tone={statusToneKey}>{overview.health.label}</Badge>
          <Link to={reportsLink} className="ax-btn ax-btn-ghost ax-btn-sm">
            Health report
          </Link>
        </div>
      </div>

      <div className="ax-gauge-wrap">
        <svg
          viewBox="0 0 220 164"
          className="ax-gauge-svg"
          role="img"
          aria-label={`Schedule health score is ${score}% (${overview.health.label})`}
        >
          <defs>
            <linearGradient id={`sh-arc-${uid}`} x1="0%" y1="100%" x2="100%" y2="0%">
              <stop offset="0%" stopColor={arcColor} />
              <stop offset="100%" stopColor={arcEndColor} />
            </linearGradient>
          </defs>
          <g transform="rotate(150 110 106)">
            <circle
              cx="110"
              cy="106"
              r={radius}
              fill="none"
              stroke={palette.grid}
              strokeWidth="14"
              strokeLinecap="round"
              strokeDasharray={`${trackLength} ${circumference}`}
            />
            <circle
              cx="110"
              cy="106"
              r={radius}
              fill="none"
              stroke={`url(#sh-arc-${uid})`}
              strokeWidth="14"
              strokeLinecap="round"
              strokeDasharray={`${progressLength} ${circumference}`}
              className="ax-gauge-arc"
            />
            <circle
              cx="110"
              cy="106"
              r={radius - 17}
              fill="none"
              stroke={palette.border}
              strokeWidth="1.5"
              strokeDasharray="2 7"
              opacity={0.7}
            />
          </g>
          <text
            x="110"
            y="102"
            textAnchor="middle"
            fill={palette.ink}
            fontSize="32"
            fontWeight="780"
          >
            {score}%
          </text>
          <text
            x="110"
            y="124"
            textAnchor="middle"
            fill={palette.muted}
            fontSize="11.5"
            fontWeight="600"
          >
            {sched?.completion_week
              ? `Horizon · Week ${sched.completion_week}`
              : sched
                ? `${sched.scheduled_task_count} scheduled`
                : 'Live health'}
          </text>
        </svg>

        <div className="ax-gauge-factors">
          {factors.map((factor) => {
            const isSelected = factor.key === activeFactor
            return (
              <button
                key={factor.key}
                type="button"
                className={`ax-factor-btn${isSelected ? ' is-selected' : ''}`}
                onClick={() => setActiveFactor(factor.key)}
                onMouseEnter={() => setActiveFactor(factor.key)}
              >
                <div className="ax-factor-top">
                  <span>{factor.label}</span>
                  <strong>{Math.round(factor.value)}%</strong>
                </div>
                <div className="ax-factor-track" aria-hidden="true">
                  <div
                    className="ax-factor-fill"
                    style={{ width: `${factor.value}%`, background: factor.color }}
                  />
                </div>
              </button>
            )
          })}
        </div>
      </div>

      <div className="ax-gauge-detail" role="status">
        <strong>{currentFactor.label}:</strong> <span>{currentFactor.detail}</span>
      </div>

      {delayedFirst ? (
        <button
          type="button"
          className="ax-inline-task-link"
          onClick={() => onOpenTask(delayedFirst.task_id)}
        >
          <span className="ax-truncate">
            Delayed: {delayedFirst.title} (+{delayedFirst.delay_hours}h · {delayedFirst.due})
          </span>
          <ArrowUpRight size={14} />
        </button>
      ) : upcomingFirst ? (
        <button
          type="button"
          className="ax-inline-task-link"
          onClick={() => onOpenTask(upcomingFirst.task_id)}
        >
          <span className="ax-truncate">
            Upcoming: {upcomingFirst.title} (W{upcomingFirst.start_week}–W{upcomingFirst.completion_week})
          </span>
          <ArrowUpRight size={14} />
        </button>
      ) : null}
    </section>
  )
}

/* ============================================================================
 * GRAPH 4: TASK STATUS DISTRIBUTION — Interactive Layered Donut
 * ==========================================================================*/

export function TaskStatusDonutGraph({
  tasks,
  onOpenTask,
}: {
  tasks: TaskRow[]
  onOpenTask: TaskNavigator
}) {
  const uid = useId().replace(/:/g, '')
  const palette = usePlotTheme()
  const [selectedStatus, setSelectedStatus] = useState<TaskStatusKey | null>(null)

  const distribution = useMemo(() => {
    const total = tasks.length
    const buckets: {
      status: TaskStatusKey
      label: string
      color: string
      colorEnd: string
      count: number
      hours: number
      pct: number
    }[] = [
      {
        status: 'completed',
        label: 'Completed',
        color: palette.mint,
        colorEnd: palette.teal,
        count: 0,
        hours: 0,
        pct: 0,
      },
      {
        status: 'in_progress',
        label: 'In Progress',
        color: palette.blue,
        colorEnd: palette.violet,
        count: 0,
        hours: 0,
        pct: 0,
      },
      {
        status: 'pending',
        label: 'Pending',
        color: palette.violet,
        colorEnd: palette.lavender,
        count: 0,
        hours: 0,
        pct: 0,
      },
      {
        status: 'blocked',
        label: 'Blocked',
        color: palette.coral,
        colorEnd: palette.magenta,
        count: 0,
        hours: 0,
        pct: 0,
      },
    ]

    for (const task of tasks) {
      const normalized = normalizeTaskStatus(task.status)
      const target = buckets.find((b) => b.status === normalized) ?? buckets[2]
      target.count += 1
      target.hours = round1(target.hours + Math.max(0, Number(task.estimated_hours) || 0))
    }
    for (const bucket of buckets) {
      bucket.pct = total > 0 ? Math.round((bucket.count / total) * 100) : 0
    }
    return buckets
  }, [palette, tasks])

  const nonEmptySlices = useMemo(
    () => distribution.filter((item) => item.count > 0),
    [distribution],
  )

  const filteredTasks = useMemo(() => {
    if (!selectedStatus) return []
    return tasks.filter((t) => normalizeTaskStatus(t.status) === selectedStatus)
  }, [selectedStatus, tasks])

  const activeSlice = selectedStatus
    ? distribution.find((d) => d.status === selectedStatus) ?? null
    : null

  return (
    <section className="ax-card ax-card-pad ax-analytics-card">
      <div className="ax-analytics-head">
        <div>
          <span className="ax-eyebrow">Execution breakdown</span>
          <h2>Task Status Distribution</h2>
        </div>
        <span className="ax-metric-pill">
          <Layers size={13} />
          {tasks.length} total tasks
        </span>
      </div>

      {tasks.length === 0 ? (
        <p className="ax-hint" style={{ marginTop: 18 }}>
          No operational tasks exist in this session yet.
        </p>
      ) : (
        <div className="ax-donut-layout">
          <div className="ax-donut-chart-box">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <defs>
                  {distribution.map((item) => (
                    <linearGradient
                      key={item.status}
                      id={`tsd-${item.status}-${uid}`}
                      x1="0"
                      y1="0"
                      x2="1"
                      y2="1"
                    >
                      <stop offset="0%" stopColor={item.color} />
                      <stop offset="100%" stopColor={item.colorEnd} />
                    </linearGradient>
                  ))}
                </defs>
                <Pie
                  data={nonEmptySlices}
                  dataKey="count"
                  nameKey="label"
                  cx="50%"
                  cy="50%"
                  innerRadius={56}
                  outerRadius={82}
                  paddingAngle={nonEmptySlices.length > 1 ? 3 : 0}
                  cornerRadius={6}
                  stroke="none"
                  onClick={(entry) => {
                    const clicked = (entry as { status?: TaskStatusKey })?.status
                    if (!clicked) return
                    setSelectedStatus((cur) => (cur === clicked ? null : clicked))
                  }}
                >
                  {nonEmptySlices.map((entry) => {
                    const dimmed = selectedStatus !== null && selectedStatus !== entry.status
                    return (
                      <Cell
                        key={entry.status}
                        fill={`url(#tsd-${entry.status}-${uid})`}
                        opacity={dimmed ? 0.35 : 1}
                        style={{ cursor: 'pointer' }}
                      />
                    )
                  })}
                </Pie>
                <Tooltip
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null
                    const datum = payload[0]?.payload as (typeof distribution)[number]
                    return (
                      <ChartTooltipBox
                        title={datum.label}
                        subtitle={`${datum.pct}% of project`}
                        rows={[
                          { label: 'Tasks', value: String(datum.count), color: datum.color },
                          { label: 'Effort', value: `${datum.hours}h`, color: datum.colorEnd },
                        ]}
                      />
                    )
                  }}
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="ax-donut-center" aria-hidden="true">
              <strong>{activeSlice ? activeSlice.count : tasks.length}</strong>
              <span>{activeSlice ? activeSlice.label : 'Tasks'}</span>
            </div>
          </div>

          <div className="ax-donut-legend">
            {distribution.map((item) => {
              const isSelected = selectedStatus === item.status
              return (
                <button
                  key={item.status}
                  type="button"
                  className={`ax-donut-legend-item${isSelected ? ' is-selected' : ''}`}
                  onClick={() =>
                    setSelectedStatus((cur) => (cur === item.status ? null : item.status))
                  }
                  disabled={item.count === 0}
                >
                  <span className="ax-donut-legend-left">
                    <i className="ax-chart-dot" style={{ background: item.color }} />
                    <span>{item.label}</span>
                  </span>
                  <span className="ax-donut-legend-right">
                    <strong>{item.count}</strong>
                    <small>{item.pct}%</small>
                  </span>
                </button>
              )
            })}
          </div>
        </div>
      )}

      {selectedStatus && (
        <div className="ax-drilldown-box">
          <div className="ax-drilldown-head">
            <strong>
              {statusLabel(selectedStatus)} tasks ({filteredTasks.length})
            </strong>
            <button
              type="button"
              className="ax-link-btn"
              onClick={() => setSelectedStatus(null)}
            >
              Clear filter
            </button>
          </div>
          {filteredTasks.length === 0 ? (
            <p className="ax-hint">No tasks currently in this status.</p>
          ) : (
            <div className="ax-drilldown-list">
              {filteredTasks.slice(0, 5).map((task) => (
                <button
                  key={task.task_id}
                  type="button"
                  className="ax-drilldown-row"
                  onClick={() => onOpenTask(task.task_id)}
                >
                  <span className="ax-truncate">
                    <strong>T{task.task_id}</strong> · {task.title}
                  </span>
                  <span className="ax-drilldown-meta">
                    {Math.round(task.progress_percent)}% · {task.owner || 'Unassigned'}
                  </span>
                </button>
              ))}
              {filteredTasks.length > 5 && (
                <p className="ax-hint">
                  Showing first 5 of {filteredTasks.length} matching tasks.
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}

/* ============================================================================
 * GRAPH 5: TEAM WORKLOAD DISTRIBUTION — Spectrum Capacity Bars & Drilldown
 * ==========================================================================*/

type WorkloadSort = 'utilization' | 'tasks' | 'name'
type WorkloadFilter = 'all' | 'overloaded' | 'available' | 'project'

export function TeamWorkloadGraph({
  overview,
  tasks,
  teamLink,
  onOpenTask,
}: {
  overview: Overview
  tasks: TaskRow[]
  teamLink: string
  onOpenTask: TaskNavigator
}) {
  const uid = useId().replace(/:/g, '')
  const palette = usePlotTheme()
  const [sortBy, setSortBy] = useState<WorkloadSort>('utilization')
  const [filterBy, setFilterBy] = useState<WorkloadFilter>('all')
  const [selectedOwner, setSelectedOwner] = useState<string | null>(null)

  const teamMembers = useMemo(
    () => overview.team_workload?.members ?? [],
    [overview.team_workload],
  )
  const overloadedCount = overview.team_workload?.overloaded_count ?? 0
  const imbalanceDetail = overview.team_workload?.imbalance_detail ?? null

  const unassigned = useMemo(() => {
    const list = tasks.filter((t) => !t.employee_id)
    const hours = round1(list.reduce((acc, t) => acc + Math.max(0, Number(t.estimated_hours) || 0), 0))
    return { list, count: list.length, hours }
  }, [tasks])

  const memberRows = useMemo(() => {
    const enriched = teamMembers.map((member) => {
      const assignedList = tasks.filter((t) => t.employee_id === member.employee_id)
      const completedCount = assignedList.filter(
        (t) => normalizeTaskStatus(t.status) === 'completed',
      ).length
      const util =
        typeof member.utilization_percent === 'number'
          ? round1(member.utilization_percent)
          : member.capacity_hours > 0
            ? round1((member.scheduled_hours / member.capacity_hours) * 100)
            : 0
      return {
        ...member,
        utilization: util,
        completedCount,
        activeCount: Math.max(0, assignedList.length - completedCount),
        shortName:
          member.employee_name.length > 15
            ? `${member.employee_name.slice(0, 14)}…`
            : member.employee_name,
      }
    })

    const filtered = enriched.filter((m) => {
      if (filterBy === 'overloaded') return m.overloaded || m.utilization > 100
      if (filterBy === 'available') return m.utilization < 75
      if (filterBy === 'project') return m.is_project_member
      return true
    })

    return [...filtered].sort((a, b) => {
      if (sortBy === 'tasks') return b.assigned_tasks - a.assigned_tasks || b.utilization - a.utilization
      if (sortBy === 'name') return a.employee_name.localeCompare(b.employee_name)
      return b.utilization - a.utilization || b.scheduled_hours - a.scheduled_hours
    })
  }, [filterBy, sortBy, tasks, teamMembers])

  const maxUtil = useMemo(() => {
    const maxMember = memberRows.reduce((max, r) => Math.max(max, r.utilization), 0)
    return Math.max(120, Math.ceil(maxMember / 20) * 20)
  }, [memberRows])

  const drilldownTasks = useMemo(() => {
    if (!selectedOwner) return []
    if (selectedOwner === '__unassigned__') return unassigned.list
    return tasks.filter((t) => t.employee_id === selectedOwner)
  }, [selectedOwner, tasks, unassigned.list])

  const selectedMemberName = useMemo(() => {
    if (!selectedOwner) return ''
    if (selectedOwner === '__unassigned__') return 'Unassigned queue'
    return (
      teamMembers.find((m) => m.employee_id === selectedOwner)?.employee_name ??
      selectedOwner
    )
  }, [selectedOwner, teamMembers])

  return (
    <section className="ax-card ax-card-pad ax-analytics-card">
      <div className="ax-analytics-head">
        <div>
          <span className="ax-eyebrow">Capacity & load balance</span>
          <h2>Team Workload Distribution</h2>
        </div>
        <div className="ax-progress-chip-row">
          {overloadedCount > 0 && (
            <Badge tone="danger">{overloadedCount} overloaded</Badge>
          )}
          {unassigned.count > 0 && (
            <button
              type="button"
              className={`ax-legend-pill${selectedOwner === '__unassigned__' ? ' is-selected' : ''}`}
              onClick={() =>
                setSelectedOwner((cur) => (cur === '__unassigned__' ? null : '__unassigned__'))
              }
            >
              <Users size={12} />
              {unassigned.count} unassigned ({unassigned.hours}h)
            </button>
          )}
          <Link to={teamLink} className="ax-btn ax-btn-ghost ax-btn-sm">
            Manage team
          </Link>
        </div>
      </div>

      <div className="ax-analytics-controls">
        <div className="ax-pill-group" role="group" aria-label="Filter team members">
          {(
            [
              ['all', 'All'],
              ['project', 'Project team'],
              ['overloaded', 'Overloaded'],
              ['available', '<75% load'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`ax-legend-pill${filterBy === key ? ' is-selected' : ''}`}
              onClick={() => setFilterBy(key)}
            >
              {label}
            </button>
          ))}
        </div>
        <select
          className="ax-compact-select"
          aria-label="Sort team workload"
          value={sortBy}
          onChange={(e) => setSortBy(e.target.value as WorkloadSort)}
        >
          <option value="utilization">Sort: Utilization</option>
          <option value="tasks">Sort: Assigned tasks</option>
          <option value="name">Sort: Name</option>
        </select>
      </div>

      {memberRows.length === 0 ? (
        <p className="ax-hint" style={{ marginTop: 18 }}>
          {teamMembers.length === 0
            ? 'No team workload allocations are available for this session.'
            : 'No team members match the current filter.'}
        </p>
      ) : (
        <div
          className="ax-chart"
          style={{ height: Math.max(210, Math.min(340, memberRows.length * 46 + 34)) }}
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart
              data={memberRows}
              layout="vertical"
              margin={{ top: 8, right: 20, left: 6, bottom: 2 }}
            >
              <defs>
                <linearGradient id={`tw-over-${uid}`} x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor={palette.magenta} />
                  <stop offset="100%" stopColor={palette.coral} />
                </linearGradient>
                <linearGradient id={`tw-high-${uid}`} x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor={palette.violet} />
                  <stop offset="100%" stopColor={palette.gold} />
                </linearGradient>
                <linearGradient id={`tw-ok-${uid}`} x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor={palette.blue} />
                  <stop offset="100%" stopColor={palette.violet} />
                </linearGradient>
                <linearGradient id={`tw-low-${uid}`} x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor={palette.teal} />
                  <stop offset="100%" stopColor={palette.mint} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 4" stroke={palette.grid} horizontal={false} />
              <XAxis
                type="number"
                domain={[0, maxUtil]}
                stroke={palette.axis}
                fontSize={11.5}
                unit="%"
                axisLine={{ stroke: palette.grid }}
                tickLine={false}
              />
              <YAxis
                type="category"
                dataKey="shortName"
                width={106}
                stroke={palette.axis}
                fontSize={12}
                axisLine={false}
                tickLine={false}
              />
              <ReferenceLine
                x={100}
                stroke={palette.coral}
                strokeDasharray="4 4"
                strokeWidth={1.5}
              />
              <Tooltip
                cursor={{ fill: palette.raised, fillOpacity: 0.45 }}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null
                  const datum = payload[0]?.payload as (typeof memberRows)[number]
                  return (
                    <ChartTooltipBox
                      title={datum.employee_name}
                      subtitle={datum.role || 'Team member'}
                      rows={[
                        {
                          label: 'Utilization',
                          value: `${datum.utilization}%`,
                          color: datum.overloaded ? palette.coral : palette.violet,
                        },
                        {
                          label: 'Scheduled / Capacity',
                          value: `${datum.scheduled_hours}h / ${datum.capacity_hours}h`,
                          color: palette.blue,
                        },
                        {
                          label: 'Tasks (Done / Active)',
                          value: `${datum.completedCount} / ${datum.activeCount}`,
                          color: palette.teal,
                        },
                        ...(datum.overloaded_weeks.length > 0
                          ? [
                              {
                                label: 'Overloaded weeks',
                                value: datum.overloaded_weeks.map((w) => `W${w}`).join(', '),
                                color: palette.coral,
                              },
                            ]
                          : []),
                      ]}
                    />
                  )
                }}
              />
              <Bar
                dataKey="utilization"
                radius={[0, 8, 8, 0]}
                barSize={20}
                onClick={(entry) => {
                  const eid = (entry as { employee_id?: string })?.employee_id
                  if (!eid) return
                  setSelectedOwner((cur) => (cur === eid ? null : eid))
                }}
              >
                {memberRows.map((entry) => {
                  const grad =
                    entry.overloaded || entry.utilization > 100
                      ? `url(#tw-over-${uid})`
                      : entry.utilization >= 85
                        ? `url(#tw-high-${uid})`
                        : entry.utilization >= 50
                          ? `url(#tw-ok-${uid})`
                          : `url(#tw-low-${uid})`
                  const dimmed = selectedOwner !== null && selectedOwner !== entry.employee_id
                  return (
                    <Cell
                      key={entry.employee_id}
                      fill={grad}
                      opacity={dimmed ? 0.42 : 1}
                      style={{ cursor: 'pointer' }}
                    />
                  )
                })}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {imbalanceDetail && (
        <p className="ax-chart-footnote">
          <AlertTriangle size={14} />
          <span>{imbalanceDetail}</span>
        </p>
      )}

      {selectedOwner && (
        <div className="ax-drilldown-box">
          <div className="ax-drilldown-head">
            <strong>
              {selectedMemberName} ({drilldownTasks.length} tasks)
            </strong>
            <button
              type="button"
              className="ax-link-btn"
              onClick={() => setSelectedOwner(null)}
            >
              Close
            </button>
          </div>
          {drilldownTasks.length === 0 ? (
            <p className="ax-hint">No tasks currently assigned.</p>
          ) : (
            <div className="ax-drilldown-list">
              {drilldownTasks.slice(0, 5).map((task) => {
                const st = normalizeTaskStatus(task.status)
                return (
                  <button
                    key={task.task_id}
                    type="button"
                    className="ax-drilldown-row"
                    onClick={() => onOpenTask(task.task_id)}
                  >
                    <span className="ax-truncate">
                      <strong>T{task.task_id}</strong> · {task.title}
                    </span>
                    <Badge tone={statusTone(st)}>{statusLabel(st)}</Badge>
                  </button>
                )
              })}
            </div>
          )}
        </div>
      )}
    </section>
  )
}

/* ============================================================================
 * GRAPH 6: PROJECT RISK PROFILE & ALERT PULSE — Real Alerts + Plan Risks
 * ==========================================================================*/

type RiskSourceFilter = 'all' | 'alerts' | 'plan'
type RiskSeverity = 'critical' | 'high' | 'medium' | 'low'

interface UnifiedRiskItem {
  id: string
  source: 'alert' | 'plan'
  severity: RiskSeverity
  title: string
  detail: string
  taskId: number | null
  meta: string
}

function normalizeSeverity(raw: string): RiskSeverity {
  const lower = raw.toLowerCase()
  if (lower.includes('crit')) return 'critical'
  if (lower.includes('high')) return 'high'
  if (lower.includes('low')) return 'low'
  return 'medium'
}

export function ProjectRiskGraph({
  alerts,
  report,
  reportsLink,
  onOpenTask,
}: {
  alerts: ProjectAlert[]
  report: ManagementReportPayload | null
  reportsLink: string
  onOpenTask: TaskNavigator
}) {
  const uid = useId().replace(/:/g, '')
  const palette = usePlotTheme()
  const [sourceFilter, setSourceFilter] = useState<RiskSourceFilter>('all')
  const [includeResolved, setIncludeResolved] = useState(false)
  const [selectedSeverity, setSelectedSeverity] = useState<RiskSeverity | null>(null)

  const planRisks = useMemo(
    () => report?.planning_report?.risk_analysis?.risks ?? [],
    [report],
  )

  const unifiedItems = useMemo(() => {
    const items: UnifiedRiskItem[] = []
    if (sourceFilter === 'all' || sourceFilter === 'alerts') {
      for (const alert of alerts) {
        if (!includeResolved && alert.status === 'resolved') continue
        items.push({
          id: `alert-${alert.alert_id}`,
          source: 'alert',
          severity: normalizeSeverity(alert.severity),
          title: alert.title,
          detail: alert.description,
          taskId: alert.task_id,
          meta: `${alert.status} · ${alert.occurrence_count}x${alert.task_id != null ? ` · T${alert.task_id}` : ''}`,
        })
      }
    }
    if (sourceFilter === 'all' || sourceFilter === 'plan') {
      planRisks.forEach((risk, idx) => {
        items.push({
          id: `plan-${idx}-${risk.title}`,
          source: 'plan',
          severity: normalizeSeverity(risk.severity),
          title: risk.title,
          detail: risk.mitigation,
          taskId: null,
          meta: 'Plan register',
        })
      })
    }
    return items
  }, [alerts, includeResolved, planRisks, sourceFilter])

  const severityBuckets = useMemo(() => {
    const order: {
      severity: RiskSeverity
      label: string
      color: string
      liveAlerts: number
      planRisks: number
      total: number
    }[] = [
      { severity: 'critical', label: 'Critical', color: palette.coral, liveAlerts: 0, planRisks: 0, total: 0 },
      { severity: 'high', label: 'High', color: palette.magenta, liveAlerts: 0, planRisks: 0, total: 0 },
      { severity: 'medium', label: 'Medium', color: palette.gold, liveAlerts: 0, planRisks: 0, total: 0 },
      { severity: 'low', label: 'Low', color: palette.teal, liveAlerts: 0, planRisks: 0, total: 0 },
    ]
    for (const item of unifiedItems) {
      const target = order.find((b) => b.severity === item.severity) ?? order[2]
      if (item.source === 'alert') target.liveAlerts += 1
      else target.planRisks += 1
      target.total += 1
    }
    return order
  }, [palette, unifiedItems])

  const matchingRisks = useMemo(() => {
    if (!selectedSeverity) return []
    return unifiedItems.filter((item) => item.severity === selectedSeverity)
  }, [selectedSeverity, unifiedItems])

  const resolvedAlertCount = useMemo(
    () => alerts.filter((a) => a.status === 'resolved').length,
    [alerts],
  )

  return (
    <section className="ax-card ax-card-pad ax-analytics-card">
      <div className="ax-analytics-head">
        <div>
          <span className="ax-eyebrow">Live alerts & plan risk register</span>
          <h2>Risk Severity & Alert Pulse</h2>
        </div>
        <Link className="ax-link-btn" to={reportsLink}>
          Open alerts
        </Link>
      </div>

      <div className="ax-analytics-controls">
        <div className="ax-pill-group" role="group" aria-label="Risk data source">
          {(
            [
              ['all', 'Combined'],
              ['alerts', 'Monitoring'],
              ['plan', 'Plan risks'],
            ] as const
          ).map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`ax-legend-pill${sourceFilter === key ? ' is-selected' : ''}`}
              onClick={() => setSourceFilter(key)}
            >
              {label}
            </button>
          ))}
        </div>
        {resolvedAlertCount > 0 && sourceFilter !== 'plan' && (
          <button
            type="button"
            className={`ax-legend-pill${includeResolved ? ' is-selected' : ''}`}
            onClick={() => setIncludeResolved((v) => !v)}
          >
            Include resolved ({resolvedAlertCount})
          </button>
        )}
      </div>

      {unifiedItems.length === 0 ? (
        <div className="ax-chart-empty-inline">
          <ShieldAlert size={20} />
          <div>
            <strong>Zero active risks in this view</strong>
            <p className="ax-hint">
              No active monitoring alerts or plan risks match your filter. Historical daily risk snapshots are not persisted.
            </p>
          </div>
        </div>
      ) : (
        <div className="ax-chart" style={{ height: 224 }}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={severityBuckets} margin={{ top: 12, right: 12, left: -20, bottom: 2 }}>
              <defs>
                <linearGradient id={`rk-alert-${uid}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={palette.coral} />
                  <stop offset="100%" stopColor={palette.magenta} />
                </linearGradient>
                <linearGradient id={`rk-plan-${uid}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={palette.gold} />
                  <stop offset="100%" stopColor={palette.violet} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 4" stroke={palette.grid} vertical={false} />
              <XAxis
                dataKey="label"
                stroke={palette.axis}
                fontSize={12}
                tickLine={false}
                axisLine={{ stroke: palette.grid }}
              />
              <YAxis
                allowDecimals={false}
                stroke={palette.axis}
                fontSize={12}
                tickLine={false}
                axisLine={false}
              />
              <Tooltip
                cursor={{ fill: palette.raised, fillOpacity: 0.45 }}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null
                  const datum = payload[0]?.payload as (typeof severityBuckets)[number]
                  return (
                    <ChartTooltipBox
                      title={`${datum.label} severity`}
                      subtitle={`${datum.total} item(s) — click bar to inspect`}
                      rows={[
                        { label: 'Monitoring alerts', value: String(datum.liveAlerts), color: palette.coral },
                        { label: 'Plan register risks', value: String(datum.planRisks), color: palette.gold },
                      ]}
                    />
                  )
                }}
              />
              <Bar
                dataKey="liveAlerts"
                stackId="risks"
                name="Monitoring alerts"
                fill={`url(#rk-alert-${uid})`}
                radius={[4, 4, 0, 0]}
                barSize={32}
                style={{ cursor: 'pointer' }}
                onClick={(entry) => {
                  const sev = (entry as { severity?: RiskSeverity })?.severity
                  if (!sev) return
                  setSelectedSeverity((cur) => (cur === sev ? null : sev))
                }}
              />
              <Bar
                dataKey="planRisks"
                stackId="risks"
                name="Plan register"
                fill={`url(#rk-plan-${uid})`}
                radius={[8, 8, 0, 0]}
                barSize={32}
                style={{ cursor: 'pointer' }}
                onClick={(entry) => {
                  const sev = (entry as { severity?: RiskSeverity })?.severity
                  if (!sev) return
                  setSelectedSeverity((cur) => (cur === sev ? null : sev))
                }}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <p className="ax-chart-footnote">
        <ShieldAlert size={14} />
        <span>
          Displays current monitoring alerts and AI plan risks (historical daily risk scores are not persisted).
        </span>
      </p>

      {selectedSeverity && (
        <div className="ax-drilldown-box">
          <div className="ax-drilldown-head">
            <strong>
              {selectedSeverity.toUpperCase()} severity ({matchingRisks.length})
            </strong>
            <button
              type="button"
              className="ax-link-btn"
              onClick={() => setSelectedSeverity(null)}
            >
              Close
            </button>
          </div>
          {matchingRisks.length === 0 ? (
            <p className="ax-hint">No items at this severity level.</p>
          ) : (
            <div className="ax-drilldown-list">
              {matchingRisks.slice(0, 5).map((item) =>
                item.taskId !== null ? (
                  <button
                    key={item.id}
                    type="button"
                    className="ax-drilldown-row"
                    onClick={() => onOpenTask(item.taskId!)}
                  >
                    <span className="ax-truncate">{item.title}</span>
                    <span className="ax-drilldown-meta">{item.meta}</span>
                  </button>
                ) : (
                  <div key={item.id} className="ax-drilldown-row is-static">
                    <span className="ax-truncate">{item.title}</span>
                    <span className="ax-drilldown-meta">{item.meta}</span>
                  </div>
                ),
              )}
            </div>
          )}
        </div>
      )}
    </section>
  )
}

/* ============================================================================
 * GRAPH 7: TASK COMPLETION VELOCITY — Recorded Completion Dates & Week Lens
 * ==========================================================================*/

type VelocityRange = '7d' | '14d' | '30d' | 'all'
type VelocityLens = 'dates' | 'weeks'

function parseIsoDay(isoString: string | null | undefined): string | null {
  if (!isoString) return null
  const ms = Date.parse(isoString)
  if (!Number.isFinite(ms)) return null
  return new Date(ms).toISOString().slice(0, 10)
}

export function CompletionVelocityGraph({ tasks }: { tasks: TaskRow[] }) {
  const uid = useId().replace(/:/g, '')
  const palette = usePlotTheme()
  const [range, setRange] = useState<VelocityRange>('30d')
  const [lens, setLens] = useState<VelocityLens>('dates')

  const completedWithDates = useMemo(() => {
    return tasks
      .filter((t) => normalizeTaskStatus(t.status) === 'completed')
      .map((t) => ({
        task: t,
        day: parseIsoDay(t.updated_at),
      }))
      .filter((item): item is { task: TaskRow; day: string } => item.day !== null)
      .sort((a, b) => a.day.localeCompare(b.day))
  }, [tasks])

  const dateSeries = useMemo(() => {
    if (completedWithDates.length === 0) return []
    const latestMs = Date.parse(`${completedWithDates[completedWithDates.length - 1].day}T00:00:00Z`)
    const cutoffDays = range === '7d' ? 7 : range === '14d' ? 14 : range === '30d' ? 30 : null
    const cutoffMs = cutoffDays ? latestMs - (cutoffDays - 1) * 86400000 : null

    const grouped = new Map<string, { day: string; tasksCompleted: number; hoursCompleted: number }>()
    for (const { task, day } of completedWithDates) {
      const dayMs = Date.parse(`${day}T00:00:00Z`)
      if (cutoffMs !== null && dayMs < cutoffMs) continue
      const cur = grouped.get(day) ?? { day, tasksCompleted: 0, hoursCompleted: 0 }
      cur.tasksCompleted += 1
      cur.hoursCompleted = round1(cur.hoursCompleted + Math.max(0, Number(task.estimated_hours) || 0))
      grouped.set(day, cur)
    }
    return Array.from(grouped.values()).sort((a, b) => a.day.localeCompare(b.day))
  }, [completedWithDates, range])

  const weekSeries = useMemo(() => {
    const byWeek = new Map<
      number,
      { week: string; weekNum: number; plannedHours: number; completedHours: number; completedTasks: number }
    >()
    for (const task of tasks) {
      if (typeof task.completion_week !== 'number' || !Number.isFinite(task.completion_week)) continue
      const w = Math.max(1, Math.round(task.completion_week))
      const cur = byWeek.get(w) ?? {
        week: `W${w}`,
        weekNum: w,
        plannedHours: 0,
        completedHours: 0,
        completedTasks: 0,
      }
      const est = Math.max(0, Number(task.estimated_hours) || 0)
      cur.plannedHours = round1(cur.plannedHours + est)
      if (normalizeTaskStatus(task.status) === 'completed') {
        cur.completedHours = round1(cur.completedHours + est)
        cur.completedTasks += 1
      }
      byWeek.set(w, cur)
    }
    return Array.from(byWeek.values()).sort((a, b) => a.weekNum - b.weekNum)
  }, [tasks])

  const totals = useMemo(() => {
    const completedTasks =
      lens === 'dates'
        ? dateSeries.reduce((sum, row) => sum + row.tasksCompleted, 0)
        : weekSeries.reduce((sum, row) => sum + row.completedTasks, 0)
    const completedHours = round1(
      lens === 'dates'
        ? dateSeries.reduce((sum, row) => sum + row.hoursCompleted, 0)
        : weekSeries.reduce((sum, row) => sum + row.completedHours, 0),
    )
    const buckets = lens === 'dates' ? dateSeries.length : weekSeries.length
    const avgHours = buckets > 0 ? round1(completedHours / buckets) : 0
    return { completedTasks, completedHours, buckets, avgHours }
  }, [dateSeries, lens, weekSeries])

  const singleDateOnly = lens === 'dates' && dateSeries.length === 1

  return (
    <section className="ax-card ax-card-pad ax-analytics-card">
      <div className="ax-analytics-head">
        <div>
          <span className="ax-eyebrow">Throughput & delivery rate</span>
          <h2>Task Completion Velocity</h2>
        </div>
        <div className="ax-pill-group" role="group" aria-label="Velocity lens">
          <button
            type="button"
            className={`ax-legend-pill${lens === 'dates' ? ' is-selected' : ''}`}
            onClick={() => setLens('dates')}
          >
            By Date
          </button>
          <button
            type="button"
            className={`ax-legend-pill${lens === 'weeks' ? ' is-selected' : ''}`}
            onClick={() => setLens('weeks')}
          >
            By Schedule Week
          </button>
        </div>
      </div>

      <div className="ax-analytics-controls">
        {lens === 'dates' ? (
          <div className="ax-pill-group" role="group" aria-label="Completion date range">
            {(
              [
                ['7d', '7D'],
                ['14d', '14D'],
                ['30d', '30D'],
                ['all', 'All'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                className={`ax-legend-pill${range === key ? ' is-selected' : ''}`}
                onClick={() => setRange(key)}
              >
                {label}
              </button>
            ))}
          </div>
        ) : (
          <span className="ax-hint" style={{ fontSize: '0.78rem' }}>
            Planned vs completed hours grouped by task target week
          </span>
        )}
        <span className="ax-metric-pill" style={{ marginLeft: 'auto' }}>
          <Activity size={13} />
          {totals.completedTasks} done · {totals.completedHours}h ({totals.avgHours}h avg)
        </span>
      </div>

      {lens === 'dates' && dateSeries.length === 0 ? (
        <div className="ax-chart-empty-inline">
          <Activity size={20} />
          <div>
            <strong>No dated completions recorded yet</strong>
            <p className="ax-hint">
              Completion timestamps appear once tasks are marked Completed, or switch to{' '}
              <button type="button" className="ax-link-btn" onClick={() => setLens('weeks')}>
                By Schedule Week
              </button>{' '}
              to inspect planned horizon capacity.
            </p>
          </div>
        </div>
      ) : lens === 'weeks' && weekSeries.length === 0 ? (
        <div className="ax-chart-empty-inline">
          <Activity size={20} />
          <div>
            <strong>No scheduled completion weeks stored</strong>
            <p className="ax-hint">Tasks do not currently carry scheduled target weeks.</p>
          </div>
        </div>
      ) : (
        <div className="ax-chart" style={{ height: 224 }}>
          <ResponsiveContainer width="100%" height="100%">
            {lens === 'dates' ? (
              <AreaChart data={dateSeries} margin={{ top: 12, right: 12, left: -18, bottom: 2 }}>
                <defs>
                  <linearGradient id={`cv-date-h-${uid}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={palette.blue} stopOpacity={0.44} />
                    <stop offset="100%" stopColor={palette.blue} stopOpacity={0.03} />
                  </linearGradient>
                  <linearGradient id={`cv-date-t-${uid}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={palette.mint} stopOpacity={0.34} />
                    <stop offset="100%" stopColor={palette.mint} stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 4" stroke={palette.grid} vertical={false} />
                <XAxis
                  dataKey="day"
                  stroke={palette.axis}
                  fontSize={11.5}
                  tickLine={false}
                  axisLine={{ stroke: palette.grid }}
                />
                <YAxis
                  stroke={palette.axis}
                  fontSize={11.5}
                  tickLine={false}
                  axisLine={false}
                />
                <Tooltip
                  cursor={{ stroke: palette.blue, strokeOpacity: 0.45, strokeDasharray: '4 4' }}
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null
                    const datum = payload[0]?.payload as (typeof dateSeries)[number]
                    return (
                      <ChartTooltipBox
                        title={datum.day}
                        subtitle="Recorded completion date"
                        rows={[
                          { label: 'Completed effort', value: `${datum.hoursCompleted}h`, color: palette.blue },
                          { label: 'Tasks completed', value: String(datum.tasksCompleted), color: palette.mint },
                        ]}
                      />
                    )
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="hoursCompleted"
                  name="Completed hours"
                  stroke={palette.blue}
                  strokeWidth={2.5}
                  fill={`url(#cv-date-h-${uid})`}
                  activeDot={{ r: 5, fill: palette.blue, stroke: palette.surface, strokeWidth: 2 }}
                />
                <Area
                  type="monotone"
                  dataKey="tasksCompleted"
                  name="Completed tasks"
                  stroke={palette.mint}
                  strokeWidth={2}
                  fill={`url(#cv-date-t-${uid})`}
                  activeDot={{ r: 5, fill: palette.mint, stroke: palette.surface, strokeWidth: 2 }}
                />
              </AreaChart>
            ) : (
              <AreaChart data={weekSeries} margin={{ top: 12, right: 12, left: -18, bottom: 2 }}>
                <defs>
                  <linearGradient id={`cv-wk-p-${uid}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={palette.violet} stopOpacity={0.3} />
                    <stop offset="100%" stopColor={palette.violet} stopOpacity={0.02} />
                  </linearGradient>
                  <linearGradient id={`cv-wk-c-${uid}`} x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor={palette.teal} stopOpacity={0.42} />
                    <stop offset="100%" stopColor={palette.teal} stopOpacity={0.03} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 4" stroke={palette.grid} vertical={false} />
                <XAxis
                  dataKey="week"
                  stroke={palette.axis}
                  fontSize={11.5}
                  tickLine={false}
                  axisLine={{ stroke: palette.grid }}
                />
                <YAxis
                  stroke={palette.axis}
                  fontSize={11.5}
                  tickLine={false}
                  axisLine={false}
                  unit="h"
                />
                <Tooltip
                  cursor={{ stroke: palette.teal, strokeOpacity: 0.45, strokeDasharray: '4 4' }}
                  content={({ active, payload }) => {
                    if (!active || !payload?.length) return null
                    const datum = payload[0]?.payload as (typeof weekSeries)[number]
                    return (
                      <ChartTooltipBox
                        title={`Target ${datum.week}`}
                        subtitle={`${datum.completedTasks} completed task(s)`}
                        rows={[
                          { label: 'Scheduled effort', value: `${datum.plannedHours}h`, color: palette.violet },
                          { label: 'Completed effort', value: `${datum.completedHours}h`, color: palette.teal },
                        ]}
                      />
                    )
                  }}
                />
                <Area
                  type="monotone"
                  dataKey="plannedHours"
                  name="Planned hours"
                  stroke={palette.violet}
                  strokeWidth={2}
                  strokeDasharray="5 4"
                  fill={`url(#cv-wk-p-${uid})`}
                />
                <Area
                  type="monotone"
                  dataKey="completedHours"
                  name="Completed hours"
                  stroke={palette.teal}
                  strokeWidth={2.5}
                  fill={`url(#cv-wk-c-${uid})`}
                />
              </AreaChart>
            )}
          </ResponsiveContainer>
        </div>
      )}

      <p className="ax-chart-footnote">
        <Activity size={14} />
        <span>
          {singleDateOnly
            ? 'All completed tasks currently share a single completion date; switch to By Schedule Week for multi-week cadence.'
            : lens === 'dates'
              ? 'Aggregated from real task completion timestamps (updated_at) without synthetic history.'
              : 'Compares scheduled target-week effort against completed task effort.'}
        </span>
      </p>
    </section>
  )
}
