import React from 'react';
import {
  ArrowDown,
  ArrowRight,
  CheckCircle2,
  Clock,
  Copy as CopyIcon,
  FileSearch,
  GitBranch,
  Loader2,
  ShieldCheck,
  Stethoscope,
  Target,
  XCircle,
} from 'lucide-react';
import {
  AgentExecutionLog,
  DiagnosisReport,
  UnifiedFindings,
} from '../../types';

type AgentKey = 'triage' | 'log_analysis' | 'root_cause' | 'duplicate_detection' | 'remediation';
type AgentState = 'completed' | 'partial' | 'failed' | 'pending';

interface AgentBoxSpec {
  key: AgentKey;
  step: number;
  name: string; // exact agent name shown to the user
  logName: string; // agent_name written by the backend orchestrator
  tagline: string;
  icon: React.ReactNode;
  accent: string; // tailwind colour family used for the box accent
  receives: string;
  howItWorks: string[];
  handsOff: string;
}

/**
 * Describes what each agent really does in the backend pipeline
 * (backend/bugdiag/agents/orchestrator.py):
 * Triage -> Log Analysis -> Knowledge Retrieval -> Root Cause -> Duplicate Detection -> Remediation.
 */
const AGENTS: AgentBoxSpec[] = [
  {
    key: 'triage',
    step: 1,
    name: 'Triage Agent',
    logName: 'TriageAgent',
    tagline: 'Classifies the bug and decides how urgent it is.',
    icon: <Stethoscope className="w-5 h-5" />,
    accent: 'amber',
    receives: 'Title, description, stack trace, logs, environment and reporter severity.',
    howItWorks: [
      'Detects the programming language and framework from file names, keywords and stack-trace style.',
      'Matches error patterns to a category (NullPointer, Memory, Network, Concurrency, Database, Security…).',
      'Maps the text to the affected component and assigns a severity and priority with written reasons.',
      'Scores report completeness and lists any missing information the reporter should add.',
    ],
    handsOff: 'Category, severity, priority and affected component go to every later agent.',
  },
  {
    key: 'log_analysis',
    step: 2,
    name: 'Log Analysis Agent',
    logName: 'LogAnalysisAgent',
    tagline: 'Reads the stack trace and logs to find where it failed.',
    icon: <FileSearch className="w-5 h-5" />,
    accent: 'cyan',
    receives: 'Stack trace, error logs and uploaded log files.',
    howItWorks: [
      'Detects the log format (Python, Java, Node, C++, Go, Rust, .NET, PHP, Ruby, JSON logs…).',
      'Parses every stack frame into file, line, function and class.',
      'Extracts the exception type and error message.',
      'Picks the most likely failure point and the suspect source files.',
    ],
    handsOff: 'Failure point, frames and technical evidence go to Root Cause, Duplicate and Remediation.',
  },
  {
    key: 'root_cause',
    step: 3,
    name: 'Root Cause Agent',
    logName: 'RootCauseAgent',
    tagline: 'Explains why the bug happens, with ranked hypotheses.',
    icon: <Target className="w-5 h-5" />,
    accent: 'blue',
    receives: 'Triage + Log Analysis output and similar past defects retrieved from the knowledge base.',
    howItWorks: [
      'Combines the category, failure point and retrieved historical defects.',
      'Builds ranked hypotheses, each with an explanation and the component affected.',
      'Keeps facts from the bug report separate from the agent’s reasoning and from history.',
      'Scores evidence coverage (not a probability) and lists what evidence is still missing.',
    ],
    handsOff: 'The identified root cause and ranked hypotheses go to Remediation.',
  },
  {
    key: 'duplicate_detection',
    step: 4,
    name: 'Duplicate Detection Agent',
    logName: 'DuplicateDetectionAgent',
    tagline: 'Checks whether this bug has been reported before.',
    icon: <CopyIcon className="w-5 h-5" />,
    accent: 'purple',
    receives: 'The same hybrid-search (BM25 + vector) candidates retrieved from past defects.',
    howItWorks: [
      'Cleans and ranks the retrieved candidates by similarity score.',
      'Compares each score against the Duplicate and Related thresholds.',
      'Classifies the bug as Duplicate, Related, New or Insufficient Evidence.',
      'Returns the top matches with their source issue and historical resolution.',
    ],
    handsOff: 'Matched past defects and their resolutions go to Remediation as references.',
  },
  {
    key: 'remediation',
    step: 5,
    name: 'Remediation Agent',
    logName: 'RemediationAgent',
    tagline: 'Recommends how to fix and validate the bug.',
    icon: <ShieldCheck className="w-5 h-5" />,
    accent: 'emerald',
    receives: 'Output of all four earlier agents.',
    howItWorks: [
      'Builds targeted fix recommendations tied to each root-cause hypothesis.',
      'Sets urgency from the triage severity and priority.',
      'Cites related historical resolutions as references only — never as verified fixes.',
      'Adds validation steps, risks and limitations so a human can review before applying.',
    ],
    handsOff: 'Final recommendations are merged into the Unified Diagnosis Report.',
  },
];

const ACCENT: Record<string, { ring: string; chip: string; num: string; dot: string }> = {
  amber: { ring: 'border-amber-500/30', chip: 'bg-amber-500/10 text-amber-600 dark:text-amber-400', num: 'bg-amber-500', dot: 'text-amber-500' },
  cyan: { ring: 'border-cyan-500/30', chip: 'bg-cyan-500/10 text-cyan-600 dark:text-cyan-400', num: 'bg-cyan-500', dot: 'text-cyan-500' },
  blue: { ring: 'border-blue-500/30', chip: 'bg-blue-500/10 text-blue-600 dark:text-blue-400', num: 'bg-blue-500', dot: 'text-blue-500' },
  purple: { ring: 'border-purple-500/30', chip: 'bg-purple-500/10 text-purple-600 dark:text-purple-400', num: 'bg-purple-500', dot: 'text-purple-500' },
  emerald: { ring: 'border-emerald-500/30', chip: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400', num: 'bg-emerald-500', dot: 'text-emerald-500' },
};

const pct = (v?: number | null) => (v === undefined || v === null ? '—' : `${Math.round(v * 100)}%`);

/** Builds the "what this agent found on THIS bug" rows from the persisted report. */
function findingsFor(key: AgentKey, report: DiagnosisReport | null, findings: UnifiedFindings | null): Array<[string, string]> {
  const triage = findings?.triage_findings ?? report?.triage_result;
  const log = findings?.log_analysis_findings ?? report?.log_analysis_result;
  const root = findings?.root_cause_findings ?? report?.root_cause_result;
  const dup = findings?.duplicate_findings ?? report?.duplicate_detection_result;
  const rem = findings?.remediation_findings ?? report?.remediation_result;

  switch (key) {
    case 'triage':
      if (!triage) return [];
      return [
        ['Category', triage.category],
        ['Severity / Priority', `${triage.severity.toUpperCase()} / ${triage.priority.toUpperCase()}`],
        ['Component', triage.affected_component || 'Not identified'],
        ['Report completeness', pct(triage.completeness_score)],
      ];
    case 'log_analysis': {
      if (!log) return [];
      const fp = log.failure_point;
      const where = fp?.file ? `${fp.file}${fp.line ? `:${fp.line}` : ''}` : 'Not identified';
      return [
        ['Exception', log.exception_type || 'Not detected'],
        ['Failure point', where],
        ['Format / frames', `${log.detected_format || 'Unknown'} / ${log.frame_count ?? log.stack_frames?.length ?? 0}`],
      ];
    }
    case 'root_cause': {
      if (!root) return [];
      const top = root.hypotheses?.[0];
      return [
        ['Identified cause', root.identified_root_cause],
        ['Top hypothesis', top ? `#${top.rank} ${top.title}` : 'None ranked'],
        ['Evidence coverage', `${pct(root.confidence)} (not a probability)`],
      ];
    }
    case 'duplicate_detection': {
      if (!dup) return [];
      const matches = dup.ranked_matches?.length ? dup.ranked_matches : dup.potential_duplicates;
      return [
        ['Classification', dup.classification || (dup.is_duplicate ? 'Duplicate' : 'Not confirmed')],
        ['Highest similarity', pct(dup.highest_similarity)],
        ['Matches found', String(matches?.length ?? 0)],
      ];
    }
    case 'remediation': {
      if (!rem) return [];
      const count = (rem.verified_fixes?.length ?? 0) + (rem.suggested_fixes?.length ?? 0);
      const first = rem.suggested_fixes?.[0] ?? rem.verified_fixes?.[0];
      return [
        ['Recommendations', String(count)],
        ['Top recommendation', first?.title || 'None'],
        ['Verification', rem.verified_fixes?.length ? 'Includes verified fixes' : 'Unverified — review and test'],
      ];
    }
  }
}

const StatusPill: React.FC<{ state: AgentState }> = ({ state }) => {
  const map: Record<AgentState, { label: string; cls: string; icon: React.ReactNode }> = {
    completed: { label: 'Completed', cls: 'bg-emerald-500/10 text-emerald-600 dark:text-emerald-400', icon: <CheckCircle2 className="w-3.5 h-3.5" /> },
    partial: { label: 'Partial', cls: 'bg-amber-500/10 text-amber-600 dark:text-amber-400', icon: <Clock className="w-3.5 h-3.5" /> },
    failed: { label: 'No output', cls: 'bg-red-500/10 text-red-600 dark:text-red-400', icon: <XCircle className="w-3.5 h-3.5" /> },
    pending: { label: 'Running', cls: 'bg-zinc-500/10 text-zinc-600 dark:text-zinc-300', icon: <Loader2 className="w-3.5 h-3.5 animate-spin" /> },
  };
  const s = map[state];
  return (
    <span className={`inline-flex items-center gap-1 rounded-lg px-2 py-1 text-[11px] font-semibold ${s.cls}`}>
      {s.icon}
      {s.label}
    </span>
  );
};

interface Props {
  report: DiagnosisReport | null;
  findings: UnifiedFindings | null;
  logs: AgentExecutionLog[];
  /** Optional: jump to the tab that shows this agent's full output. */
  onOpenDetails?: (key: AgentKey) => void;
}

export const AgentWorkflowPanel: React.FC<Props> = ({ report, findings, logs, onOpenDetails }) => {
  const stateOf = (key: AgentKey): AgentState => {
    if (findings?.agent_statuses?.[key]) return findings.agent_statuses[key];
    const fieldMap: Record<AgentKey, unknown> = {
      triage: report?.triage_result,
      log_analysis: report?.log_analysis_result,
      root_cause: report?.root_cause_result,
      duplicate_detection: report?.duplicate_detection_result,
      remediation: report?.remediation_result,
    };
    if (fieldMap[key]) return 'completed';
    return report?.status === 'processing' || !report ? 'pending' : 'failed';
  };

  const timeOf = (logName: string): number | null => {
    const entries = logs.filter((l) => l.agent_name === logName && typeof l.execution_time_ms === 'number');
    if (!entries.length) return null;
    return entries[entries.length - 1].execution_time_ms;
  };

  const completed = AGENTS.filter((a) => stateOf(a.key) === 'completed').length;

  return (
    <section className="space-y-4" aria-label="How each agent worked on this bug">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
            <GitBranch className="w-5 h-5 text-blue-500" />
            <span>How the 5 Agents Solved This Bug</span>
          </h3>
          <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">
            Each agent hands its findings to the next. The results below are from this bug’s actual run.
          </p>
        </div>
        <span className="text-[11px] font-semibold rounded-lg px-2.5 py-1 bg-blue-500/10 text-blue-600 dark:text-blue-400">
          {completed} / {AGENTS.length} agents completed
        </span>
      </div>

      {/* Pipeline strip */}
      <ol className="hidden lg:flex items-center gap-1.5 text-[11px] font-semibold text-slate-600 dark:text-zinc-300" aria-label="Pipeline order">
        {AGENTS.map((a, i) => (
          <React.Fragment key={a.key}>
            <li className={`rounded-lg px-2.5 py-1 ${ACCENT[a.accent].chip}`}>{a.step}. {a.name}</li>
            {i < AGENTS.length - 1 && <ArrowRight className="w-3.5 h-3.5 text-zinc-400" />}
          </React.Fragment>
        ))}
      </ol>

      <div className="grid gap-4 md:grid-cols-2">
        {AGENTS.map((agent, idx) => {
          const state = stateOf(agent.key);
          const a = ACCENT[agent.accent];
          const rows = findingsFor(agent.key, report, findings);
          const ms = timeOf(agent.logName);
          return (
            <article
              key={agent.key}
              className={`ios-card p-5 space-y-4 border ${a.ring} ${idx === AGENTS.length - 1 ? 'md:col-span-2' : ''}`}
              aria-labelledby={`agent-${agent.key}`}
            >
              {/* Header */}
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3">
                  <span className={`w-9 h-9 rounded-xl text-white flex items-center justify-center flex-shrink-0 ${a.num}`}>
                    {agent.icon}
                  </span>
                  <div>
                    <p className="text-[10px] font-bold uppercase tracking-wider text-slate-500 dark:text-zinc-400">
                      Step {agent.step} of {AGENTS.length}
                    </p>
                    <h4 id={`agent-${agent.key}`} className="text-sm font-bold text-slate-900 dark:text-white">
                      {agent.name}
                    </h4>
                    <p className="text-xs text-slate-600 dark:text-zinc-300 mt-0.5">{agent.tagline}</p>
                  </div>
                </div>
                <div className="flex flex-col items-end gap-1.5 flex-shrink-0">
                  <StatusPill state={state} />
                  {ms !== null && <span className="text-[11px] font-mono text-zinc-400">{ms} ms</span>}
                </div>
              </div>

              {/* How it works */}
              <div>
                <p className={`text-[11px] font-bold uppercase tracking-wide mb-1.5 ${a.dot}`}>How it works</p>
                <p className="text-[11px] text-slate-500 dark:text-zinc-400 mb-1.5"><strong>Receives:</strong> {agent.receives}</p>
                <ol className="list-decimal pl-4 space-y-1 text-xs text-slate-700 dark:text-zinc-300">
                  {agent.howItWorks.map((s, i) => <li key={i}>{s}</li>)}
                </ol>
              </div>

              {/* Result on this bug */}
              <div className="rounded-xl bg-black/5 dark:bg-white/5 border border-black/5 dark:border-white/5 p-3">
                <p className="text-[11px] font-bold uppercase tracking-wide text-slate-500 dark:text-zinc-400 mb-2">
                  Result for this bug
                </p>
                {rows.length > 0 ? (
                  <dl className="grid grid-cols-[auto,1fr] gap-x-3 gap-y-1.5 text-xs">
                    {rows.map(([label, value]) => (
                      <React.Fragment key={label}>
                        <dt className="text-slate-500 dark:text-zinc-400">{label}</dt>
                        <dd className="font-semibold text-slate-900 dark:text-white break-words">{value}</dd>
                      </React.Fragment>
                    ))}
                  </dl>
                ) : (
                  <p className="text-xs text-slate-500 dark:text-zinc-400">
                    {state === 'pending' ? 'This agent is still running…' : 'This agent did not return a result for this bug.'}
                  </p>
                )}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <span className="text-slate-500 dark:text-zinc-400 flex items-center gap-1">
                  <ArrowDown className="w-3 h-3" /> {agent.handsOff}
                </span>
                {onOpenDetails && rows.length > 0 && (
                  <button
                    type="button"
                    onClick={() => onOpenDetails(agent.key)}
                    className={`rounded-lg px-2.5 py-1 font-semibold ${a.chip} hover:opacity-80 transition-opacity`}
                  >
                    View full output
                  </button>
                )}
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
};

export type { AgentKey };
