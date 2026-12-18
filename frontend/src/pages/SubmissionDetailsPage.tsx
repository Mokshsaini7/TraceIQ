import React, { useState, useEffect } from 'react';
import { useParams, Link } from 'react-router-dom';
import {
  Sparkles,
  ArrowLeft,
  RefreshCw,
  Copy,
  Check,
  Download,
  Share2,
  ExternalLink,
  ShieldCheck,
  Terminal,
  Activity,
  GitBranch,
  Cpu,
  Layers,
  ChevronDown,
  ChevronUp,
  FileCode,
  AlertTriangle,
  CheckCircle2,
  Clock
} from 'lucide-react';
import { IOSBadge } from '../components/ios/IOSBadge';
import { IOSSegmentedControl } from '../components/ios/IOSSegmentedControl';
import { LoadingSkeleton } from '../components/ui/LoadingSkeleton';
import { ToastItem, ToastMessage } from '../components/ui/Toast';
import { AgentWorkflowPanel, AgentKey } from '../components/results/AgentWorkflowPanel';
import { api } from '../services/api';
import { BugSubmission, DiagnosisReport, AgentExecutionLog, UnifiedFindings } from '../types';

export const SubmissionDetailsPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const [submission, setSubmission] = useState<BugSubmission | null>(null);
  const [report, setReport] = useState<DiagnosisReport | null>(null);
  const [findings, setFindings] = useState<UnifiedFindings | null>(null);
  const [logs, setLogs] = useState<AgentExecutionLog[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isReanalyzing, setIsReanalyzing] = useState(false);
  const [copiedPatch, setCopiedPatch] = useState(false);
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [activeTab, setActiveTab] = useState<'diagnosis' | 'duplicates' | 'forensics' | 'agents'>('diagnosis');

  const addToast = (type: 'success' | 'error' | 'info', title: string, message?: string) => {
    setToasts((prev) => [...prev, { id: Math.random().toString(), type, title, message }]);
  };

  const removeToast = (id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  };

  const loadData = async () => {
    if (!id) return;
    setIsLoading(true);
    try {
      const [subData, reportData, logsData, findingsData] = await Promise.all([
        api.getSubmissionById(id),
        api.getDiagnosisReport(id).catch(() => null),
        api.getExecutionLogs(id).catch(() => []),
        api.getUnifiedFindings(id).catch(() => null),
      ]);
      setSubmission(subData);
      setReport(reportData);
      setLogs(logsData);
      setFindings(findingsData);
    } catch (err) {
      console.error('Failed to load submission details:', err);
    } finally {
      setIsLoading(false);
      setIsReanalyzing(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [id]);

  const handleReanalyze = async () => {
    if (!id) return;
    setIsReanalyzing(true);
    try {
      addToast('info', 'Re-evaluating Swarm', 'Running the backend diagnosis pipeline with the current knowledge base...');
      const updatedReport = await api.triggerDiagnosis(id, true);
      setReport(updatedReport);
      const [updatedLogs, updatedFindings] = await Promise.all([
        api.getExecutionLogs(id), api.getUnifiedFindings(id).catch(() => null),
      ]);
      setLogs(updatedLogs);
      setFindings(updatedFindings);
      addToast('success', 'Analysis Completed', 'Diagnosis report refreshed.');
    } catch (err: any) {
      addToast('error', 'Analysis Failed', err.message || 'Failed to complete analysis.');
    } finally {
      setIsReanalyzing(false);
    }
  };

  const handleCopyPatch = (patchText: string) => {
    navigator.clipboard.writeText(patchText);
    setCopiedPatch(true);
    addToast('success', 'Code Patch Copied', 'Diff snippet copied to your clipboard.');
    setTimeout(() => setCopiedPatch(false), 2000);
  };

  const handleExportMarkdown = () => {
    if (!submission || !report) return;
    const list = (items?: string[]) => items?.length ? items.map((item) => `- ${item}`).join('\n') : '- Not provided by the diagnosis.';
    const triageData = findings?.triage_findings || report.triage_result;
    const logData = findings?.log_analysis_findings || report.log_analysis_result;
    const rootData = findings?.root_cause_findings || report.root_cause_result;
    const duplicateData = findings?.duplicate_findings || report.duplicate_detection_result;
    const remediationData = findings?.remediation_findings || report.remediation_result;
    const matches = duplicateData?.ranked_matches || duplicateData?.potential_duplicates || [];
    const fixes = [...(remediationData?.verified_fixes || []), ...(remediationData?.suggested_fixes || [])];
    const md = [
      '# TraceIQ — Unified Defect Diagnosis Report',
      `**Report ID:** ${report.id}`,
      `**Submission ID:** ${submission.id}`,
      `**Submitted:** ${new Date(submission.created_at).toLocaleString()}`,
      `**Updated:** ${new Date(report.updated_at).toLocaleString()}`,
      `**Diagnosis status:** ${findings?.overall_status || report.status}`,
      `**Reporter severity / priority:** ${submission.severity} / ${submission.priority}`,
      `**Agent severity / priority:** ${triageData?.severity || 'Unavailable'} / ${triageData?.priority || 'Unavailable'}`,
      '', '## 1. Executive Summary',
      `**Title:** ${submission.title}`,
      `**Affected component:** ${triageData?.affected_component || 'Unknown'}`,
      `**Language / framework:** ${triageData?.programming_language || submission.programming_language || 'Unknown'} / ${triageData?.framework || submission.framework || 'Not provided'}`,
      `**Main root cause:** ${rootData?.identified_root_cause || 'Not established'}`,
      rootData?.explanation || 'No root-cause explanation was returned.',
      `**Overall evidence coverage:** ${Math.round((findings?.overall_evidence_confidence ?? report.overall_confidence) * 100)}% (not a calibrated probability)`,
      '', '## 2. Triage Findings',
      `**Category:** ${triageData?.category || 'Unavailable'}`,
      `**Confidence:** ${triageData ? Math.round(triageData.confidence_score * 100) + '%' : 'Unavailable'}`,
      `**Reasoning:** ${triageData?.reasoning?.severity_reason || 'Unavailable'}`,
      '**Supporting evidence:**', list(triageData?.reasoning?.evidence),
      '**Missing information:**', list(triageData?.missing_information),
      '', '## 3. Log Analysis Findings',
      `**Exception:** ${logData?.exception_type || 'Not detected'}`,
      `**Message:** ${logData?.error_message || 'Not detected'}`,
      `**Format / frames:** ${logData?.detected_format || 'Unknown'} / ${logData?.frame_count ?? 0}`,
      `**Failure point:** ${logData?.failure_point ? JSON.stringify(logData.failure_point) : 'Not identified'}`,
      '**Technical evidence:**', list(logData?.technical_evidence),
      '**Stack frames:**', ...(logData?.stack_frames || []).map((frame) => `- ${frame.file}${frame.line != null ? `:${frame.line}` : ''}${frame.function ? ` — ${frame.function}` : ''}`),
      '', '## 4. Root Cause Hypotheses',
      `**Identified cause:** ${rootData?.identified_root_cause || 'Not established'}`,
      ...(rootData?.hypotheses || []).map((hypothesis) => `### #${hypothesis.rank} — ${hypothesis.title}\n${hypothesis.explanation}\nEvidence coverage: ${Math.round(hypothesis.confidence * 100)}% (${hypothesis.confidence_level}; not a probability)\nSupporting evidence:\n${list(hypothesis.supporting_evidence)}\nMissing evidence:\n${list(hypothesis.missing_evidence)}`),
      '**Root-cause limitations:**', list(rootData?.limitations),
      '', '## 5. Duplicate Detection',
      `**Classification:** ${duplicateData?.classification || 'Unavailable'}`,
      `**Reason:** ${duplicateData?.classification_reason || 'Not provided'}`,
      `**Highest similarity:** ${duplicateData ? Math.round(duplicateData.highest_similarity * 100) + '%' : 'Unavailable'} (relevance score, not probability)`,
      ...matches.map((match) => `- ${match.defect_id} — ${match.title} (${match.source_repo}; ${Math.round(match.similarity_score * 100)}%; ${match.match_type || 'candidate'})${match.resolution ? `\n  Historical resolution: ${match.resolution}` : ''}${match.source_url ? `\n  Source: ${match.source_url}` : ''}`),
      '', '## 6. Remediation Recommendations',
      ...fixes.map((fix) => `### ${fix.title}\n${fix.description}\n**Verification:** ${fix.verification_status || 'unverified'} — historical suggestions are not independently verified.\n**Validation steps:**\n${list(fix.validation_steps)}\n**Risks / limitations:**\n${list(fix.risk_limitations)}${fix.diff_snippet ? `\n\n\`\`\`diff\n${fix.diff_snippet}\n\`\`\`` : ''}`),
      '**Remediation limitations:**', list(remediationData?.limitations),
      '', '## 7. Consolidated Evidence',
      ...(findings?.evidence || []).map((item) => `- **${item.originating_agent}:** ${item.description}${item.related_hypothesis ? ` (Hypothesis: ${item.related_hypothesis})` : ''}${item.related_recommendation ? ` (Recommendation: ${item.related_recommendation})` : ''}${item.historical_reference ? ` (Historical reference: ${item.historical_reference})` : ''}`),
      '', '## 8. Missing Sections and Limitations',
      '**Missing sections:**', list(findings?.missing_sections),
      '**Known limitations:**', list(findings?.limitations),
      report.error_message ? `**Pipeline error:** ${report.error_message}` : '',
      '', '---', '*Generated from persisted TraceIQ agent outputs. Confidence values represent evidence coverage, not calibrated probabilities. Historical resolutions and AI suggestions are not independently verified fixes.*',
    ].filter(Boolean).join('\n');

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `TraceIQ-Report-${submission.id.substring(0, 8)}.md`;
    a.click();
    URL.revokeObjectURL(url);
    addToast('success', 'Report Exported', 'Unified Markdown diagnosis document downloaded.');
  };

  const handleOpenAgentDetails = (key: AgentKey) => {
    const tabFor: Record<AgentKey, typeof activeTab> = {
      triage: 'diagnosis',
      root_cause: 'diagnosis',
      remediation: 'diagnosis',
      duplicate_detection: 'duplicates',
      log_analysis: 'forensics',
    };
    setActiveTab(tabFor[key]);
    setTimeout(() => document.getElementById(`detail-${key}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
  };

  if (isLoading) {
    return (
      <div className="max-w-6xl mx-auto space-y-6 py-6">
        <LoadingSkeleton rows={10} />
      </div>
    );
  }

  if (!submission) {
    return (
      <div className="max-w-2xl mx-auto my-12 p-8 text-center ios-card">
        <h2 className="text-lg font-bold text-slate-900 dark:text-white">Defect Submission Not Found</h2>
        <p className="text-xs text-slate-500 mt-2 mb-4">The requested ID does not exist or was deleted.</p>
        <Link
          to="/reports"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl bg-blue-500 text-white text-xs font-semibold"
        >
          <ArrowLeft className="w-4 h-4" />
          <span>Back to Bug Reports</span>
        </Link>
      </div>
    );
  }

  const triage = report?.triage_result;
  const logAnalysis = report?.log_analysis_result;
  const rootCause = report?.root_cause_result;
  const duplicate = report?.duplicate_detection_result;
  const remediation = report?.remediation_result;

  return (
    <div className="max-w-6xl mx-auto space-y-6 pb-16">
      {/* Toast notifications */}
      <div className="fixed top-20 right-6 z-50 space-y-2 pointer-events-none">
        {toasts.map((toast) => (
          <div key={toast.id} className="pointer-events-auto">
            <ToastItem toast={toast} onClose={() => removeToast(toast.id)} />
          </div>
        ))}
      </div>

      {/* Top Header & Breadcrumb */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-zinc-400">
            <Link to="/reports" className="hover:text-blue-500 flex items-center gap-1">
              <ArrowLeft className="w-3.5 h-3.5" />
              <span>Bug Reports</span>
            </Link>
            <span>/</span>
            <span className="font-mono text-slate-700 dark:text-zinc-300">{submission.id}</span>
          </div>
          <h1 className="text-xl sm:text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {submission.title}
          </h1>
        </div>

        {/* Action Buttons */}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleExportMarkdown}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-black/5 dark:bg-white/5 hover:bg-black/10 dark:hover:bg-white/10 text-xs font-medium text-slate-700 dark:text-zinc-300 border border-black/5 dark:border-white/5 transition-all"
          >
            <Download className="w-3.5 h-3.5" />
            <span>Export Report</span>
          </button>

          <button
            type="button"
            onClick={handleReanalyze}
            disabled={isReanalyzing}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-[#007AFF] hover:bg-[#0066D6] dark:bg-[#0A84FF] text-white text-xs font-semibold shadow-sm transition-all disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${isReanalyzing ? 'animate-spin' : ''}`} />
            <span>Re-run Agents</span>
          </button>

          <IOSBadge
            variant={
              (triage?.severity || submission.severity) === 'critical' ? 'red' : (triage?.severity || submission.severity) === 'high' ? 'orange' : 'blue'
            }
            size="sm"
          >
            {(triage?.severity || submission.severity).toUpperCase()}
          </IOSBadge>
        </div>
      </div>

      {/* Hero Diagnostic Card */}
      <div className="rounded-3xl p-6 sm:p-8 bg-gradient-to-br from-[#0F172A] via-[#090D16] to-[#030712] text-white shadow-2xl border border-white/10 relative overflow-hidden">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
          <div className="space-y-3">
            <div className="flex items-center gap-2">
              <span className="w-8 h-8 rounded-xl bg-blue-500/20 text-blue-400 flex items-center justify-center">
                <Sparkles className="w-4 h-4" />
              </span>
              <span className="text-xs font-bold uppercase tracking-wider text-blue-400">
                TraceIQ Structured Findings
              </span>
              <span className="text-[11px] text-zinc-400">
                • {report ? new Date(report.updated_at).toLocaleString() : 'Analyzing'}
              </span>
            </div>

            <h2 className="text-lg sm:text-xl font-bold tracking-tight text-white max-w-3xl">
              {rootCause?.identified_root_cause || 'Synthesizing root cause hypotheses across 5 agents...'}
            </h2>

            <p className="text-xs sm:text-sm text-zinc-300 max-w-3xl leading-relaxed">
              {rootCause?.explanation || submission.description}
            </p>
          </div>

          {/* Metric Gauge */}
          <div className="flex-shrink-0 flex items-center gap-4 bg-white/5 p-4 rounded-2xl border border-white/10">
            <div className="text-center">
              <div className="text-2xl font-extrabold text-cyan-400 font-mono">
                {rootCause ? `${Math.round(rootCause.confidence * 100)}%` : '—'}
              </div>
              <div className="text-[10px] text-zinc-400 uppercase font-semibold">Evidence Score</div>
              <div className="text-[9px] text-zinc-500">Not a probability</div>
            </div>
            <div className="w-px h-10 bg-white/10" />
            <div className="text-center">
              <div className="text-2xl font-extrabold text-blue-400 font-mono">
                {duplicate ? `${Math.round(duplicate.highest_similarity * 100)}%` : '—'}
              </div>
              <div className="text-[10px] text-zinc-400 uppercase font-semibold">Top Relevance</div>
            </div>
          </div>
        </div>
      </div>

      {/* Agent workflow: one named box per agent showing how it works and what it found */}
      <AgentWorkflowPanel report={report} findings={findings} logs={logs} onOpenDetails={handleOpenAgentDetails} />

      {/* Unified Phase 4 report status and traceable agent aggregation */}
      {findings && (
        <section className="ios-card p-5 sm:p-6 space-y-4" aria-label="Unified diagnosis report">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">Unified Diagnosis Report</h3>
              <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">Schema v{findings.schema_version} · Report {findings.report_id}</p>
            </div>
            <IOSBadge variant={findings.overall_status === 'completed' ? 'green' : findings.overall_status === 'partial' ? 'orange' : 'gray'} size="sm">
              {findings.overall_status.toUpperCase()}
            </IOSBadge>
          </div>
          <p className="text-sm text-slate-700 dark:text-zinc-300 leading-relaxed">{findings.executive_summary.summary || 'No executive summary was returned.'}</p>
          <div className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-slate-600 dark:text-zinc-300">
            <span>Reporter severity: <strong>{findings.reporter_severity || 'Not provided'}</strong></span>
            <span>Agent severity: <strong>{findings.executive_summary.severity || 'Unavailable'}</strong></span>
            <span>Reporter priority: <strong>{findings.reporter_priority || 'Not provided'}</strong></span>
            <span>Agent priority: <strong>{findings.executive_summary.priority || 'Unavailable'}</strong></span>
          </div>
          {findings.missing_sections.length > 0 && (
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-3">
              <p className="text-xs font-semibold text-amber-700 dark:text-amber-400">Partial report — unavailable agent sections</p>
              <p className="text-xs text-slate-600 dark:text-zinc-300 mt-1">{findings.missing_sections.join(', ')}</p>
            </div>
          )}
          {findings.evidence.length > 0 && (
            <details className="rounded-xl bg-black/5 dark:bg-white/5 p-3">
              <summary className="cursor-pointer text-xs font-semibold text-slate-800 dark:text-zinc-200">Consolidated traceable evidence ({findings.evidence.length})</summary>
              <ul className="mt-3 space-y-2">
                {findings.evidence.map((item, index) => (
                  <li key={`${item.originating_agent}-${index}`} className="text-xs text-slate-600 dark:text-zinc-300">
                    <strong>{item.originating_agent}:</strong> {item.description}
                    {item.historical_reference && <span className="text-blue-600 dark:text-blue-400"> · Reference: {item.historical_reference}</span>}
                  </li>
                ))}
              </ul>
            </details>
          )}
          {findings.limitations.length > 0 && (
            <details className="rounded-xl border border-amber-500/15 bg-amber-500/5 p-3">
              <summary className="cursor-pointer text-xs font-semibold text-amber-700 dark:text-amber-400">Evidence limitations ({findings.limitations.length})</summary>
              <ul className="list-disc pl-4 mt-2 space-y-1 text-xs text-slate-600 dark:text-zinc-300">{findings.limitations.map((item, index) => <li key={index}>{item}</li>)}</ul>
            </details>
          )}
        </section>
      )}

      {/* iOS Segmented View Switcher */}
      <div className="flex justify-center sm:justify-start">
        <IOSSegmentedControl
          value={activeTab}
          onChange={(v) => setActiveTab(v as any)}
          options={[
            { value: 'diagnosis', label: 'Executive Diagnosis', icon: <Sparkles className="w-3.5 h-3.5" /> },
            {
              value: 'duplicates',
              label: 'Historical Duplicates',
              icon: <GitBranch className="w-3.5 h-3.5" />,
              badge: duplicate?.potential_duplicates?.length || 0,
            },
            { value: 'forensics', label: 'Stack Forensics', icon: <Terminal className="w-3.5 h-3.5" /> },
            { value: 'agents', label: 'Agent Execution Trace', icon: <Layers className="w-3.5 h-3.5" /> },
          ]}
        />
      </div>

      {/* Tab 1: Executive Diagnosis */}
      {activeTab === 'diagnosis' && (
        <div className="space-y-6">
          {/* Triage & Metadata Pill Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            <div className="ios-card p-4 space-y-1">
              <span className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400">Category</span>
              <div className="font-semibold text-xs sm:text-sm text-slate-900 dark:text-white">
                {triage?.category || 'Not available'}
              </div>
            </div>

            <div className="ios-card p-4 space-y-1">
              <span className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400">Affected Component</span>
              <div className="font-semibold text-xs sm:text-sm text-slate-900 dark:text-white">
                {triage?.affected_component || 'Not identified'}
              </div>
            </div>

            <div className="ios-card p-4 space-y-1">
              <span className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400">Language</span>
              <div className="font-semibold text-xs sm:text-sm text-slate-900 dark:text-white">
                {triage?.programming_language || submission.programming_language || 'Not identified'}
              </div>
            </div>

            <div className="ios-card p-4 space-y-1">
              <span className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400">Report Completeness</span>
              <div className="font-semibold text-xs sm:text-sm text-emerald-500">
                {triage ? `${Math.round(triage.completeness_score * 100)}% (${triage.completeness_score >= 0.8 ? 'Good' : triage.completeness_score >= 0.5 ? 'Partial' : 'Incomplete'})` : 'Not available'}
              </div>
            </div>
          </div>

          {triage && (
            <div id="detail-triage" className="ios-card p-6 space-y-4 scroll-mt-24">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-sm font-bold text-slate-900 dark:text-white">Triage Agent: First-Level Assessment</h3>
                <div className="flex flex-wrap gap-2 text-[11px] font-semibold">
                  <span className="rounded-lg px-2.5 py-1 bg-amber-500/10 text-amber-600 dark:text-amber-400">Severity: {triage.severity.toUpperCase()}</span>
                  <span className="rounded-lg px-2.5 py-1 bg-blue-500/10 text-blue-600 dark:text-blue-400">Priority: {triage.priority.toUpperCase()}</span>
                  <span className="rounded-lg px-2.5 py-1 bg-cyan-500/10 text-cyan-600 dark:text-cyan-400">Confidence: {Math.round(triage.confidence_score * 100)}%</span>
                </div>
              </div>
              <div className="grid sm:grid-cols-2 gap-4 text-xs">
                <div><p className="font-semibold text-slate-500 dark:text-zinc-400 mb-1">Severity reasoning</p><p className="text-slate-800 dark:text-zinc-200">{triage.reasoning.severity_reason}</p></div>
                <div><p className="font-semibold text-slate-500 dark:text-zinc-400 mb-1">Priority reasoning</p><p className="text-slate-800 dark:text-zinc-200">{triage.reasoning.priority_reason}</p></div>
                <div><p className="font-semibold text-slate-500 dark:text-zinc-400 mb-1">Component reasoning</p><p className="text-slate-800 dark:text-zinc-200">{triage.reasoning.component_reason}</p></div>
                <div><p className="font-semibold text-slate-500 dark:text-zinc-400 mb-1">Evidence</p><ul className="list-disc pl-4 text-slate-800 dark:text-zinc-200">{triage.reasoning.evidence.map((item, index) => <li key={index}>{item}</li>)}</ul></div>
              </div>
              {triage.missing_information.length > 0 && (
                <div className="border-t border-black/5 dark:border-white/5 pt-3">
                  <p className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400 mb-1">Missing information</p>
                  <ul className="list-disc pl-4 text-xs text-slate-700 dark:text-zinc-300">{triage.missing_information.map((item, index) => <li key={index}>{item}</li>)}</ul>
                </div>
              )}
            </div>
          )}

          {/* Remediation & Actionable Patches */}
          <div id="detail-remediation" className="ios-card p-6 space-y-6 scroll-mt-24">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-black/5 dark:border-white/5 pb-4">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <ShieldCheck className="w-5 h-5 text-emerald-500" />
                  <span>Remediation Agent: Grounded Fix Recommendation</span>
                </h3>
                <p className="text-xs text-slate-500 dark:text-zinc-400 mt-0.5">
                  Historical notes are references only; suggested fixes must be reviewed and tested.
                </p>
              </div>

              {remediation?.historical_references?.[0] && (
                <a
                  href={remediation.historical_references[0].url || '#'}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-blue-500/10 hover:bg-blue-500/20 text-blue-600 dark:text-blue-400 text-xs font-medium self-start sm:self-auto"
                >
                  <span>Cited: {remediation.historical_references[0].defect_id}</span>
                  <ExternalLink className="w-3.5 h-3.5" />
                </a>
              )}
            </div>

            {/* Historical fixes that were independently verified (none are claimed by the current pipeline). */}
            {remediation?.verified_fixes?.map((fix, idx) => (
              <div key={idx} className="space-y-3">
                <div className="flex items-center justify-between">
                  <div>
                    <h4 className="font-semibold text-sm text-slate-900 dark:text-white">
                      {fix.title}
                    </h4>
                    <p className="text-xs text-slate-600 dark:text-zinc-300 mt-1">
                      {fix.description}
                    </p>
                  </div>
                  <IOSBadge variant="green" size="sm">
                    Verified Fix
                  </IOSBadge>
                </div>

                {/* Diff Viewer */}
                {fix.diff_snippet && (
                  <div className="relative rounded-2xl bg-[#090D16] border border-white/10 p-4 text-xs font-mono text-zinc-300 overflow-x-auto">
                    <button
                      type="button"
                      onClick={() => handleCopyPatch(fix.diff_snippet!)}
                      className="absolute top-3 right-3 flex items-center gap-1 px-2.5 py-1 rounded-lg bg-white/10 hover:bg-white/20 text-xs text-zinc-200 transition-all"
                    >
                      {copiedPatch ? <Check className="w-3 h-3 text-emerald-400" /> : <Copy className="w-3 h-3" />}
                      <span>{copiedPatch ? 'Copied' : 'Copy Patch'}</span>
                    </button>
                    <pre className="text-[11px] leading-relaxed pt-2">
                      {fix.diff_snippet}
                    </pre>
                  </div>
                )}
              </div>
            ))}

            {/* Evidence-grounded recommendations; optional fields keep legacy reports renderable. */}
            {remediation?.suggested_fixes?.map((fix, idx) => (
              <div key={`suggested-${idx}`} className="rounded-2xl border border-amber-500/20 bg-amber-500/5 p-4 space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h4 className="font-semibold text-sm text-slate-900 dark:text-white">{fix.title}</h4>
                    <p className="text-[11px] text-slate-500 dark:text-zinc-400 mt-1">
                      {(fix.category || 'Recommendation').replace(/_/g, ' ')}
                      {fix.urgency ? ` · ${fix.urgency} urgency` : ''}
                      {fix.related_hypothesis_rank ? ` · Hypothesis #${fix.related_hypothesis_rank}` : ''}
                    </p>
                  </div>
                  <IOSBadge variant="orange" size="sm">
                    {fix.verification_status === 'verified' ? 'Verified' : 'Unverified'}
                  </IOSBadge>
                </div>
                <p className="text-xs text-slate-600 dark:text-zinc-300 leading-relaxed">{fix.description}</p>

                {fix.affected_files && fix.affected_files.length > 0 && (
                  <div>
                    <p className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400 mb-1">Affected files / modules</p>
                    <div className="flex flex-wrap gap-1.5">{fix.affected_files.map((file) => (
                      <span key={file} className="rounded-md bg-black/5 dark:bg-white/10 px-2 py-1 text-[11px] font-mono">{file}</span>
                    ))}</div>
                  </div>
                )}
                {fix.confidence_score !== undefined && (
                  <p className="text-[11px] text-cyan-700 dark:text-cyan-300">
                    Evidence coverage: {Math.round(fix.confidence_score * 100)}% <span className="text-slate-500 dark:text-zinc-400">(not a calibrated probability)</span>
                  </p>
                )}
                {fix.supporting_evidence && fix.supporting_evidence.length > 0 && (
                  <div><p className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400 mb-1">Supporting evidence</p>
                    <ul className="list-disc pl-4 space-y-1 text-xs text-slate-600 dark:text-zinc-300">{fix.supporting_evidence.map((item, i) => <li key={i}>{item}</li>)}</ul>
                  </div>
                )}
                {fix.historical_source_references && fix.historical_source_references.length > 0 && (
                  <p className="text-[11px] text-slate-600 dark:text-zinc-300"><strong>Historical references:</strong> {fix.historical_source_references.join(', ')} — source notes only, not verified fixes.</p>
                )}
                {fix.validation_steps && fix.validation_steps.length > 0 && (
                  <div><p className="text-[11px] font-semibold text-slate-500 dark:text-zinc-400 mb-1">Validation steps</p>
                    <ol className="list-decimal pl-4 space-y-1 text-xs text-slate-600 dark:text-zinc-300">{fix.validation_steps.map((item, i) => <li key={i}>{item}</li>)}</ol>
                  </div>
                )}
                {fix.risk_limitations && fix.risk_limitations.length > 0 && (
                  <div className="rounded-lg border border-amber-500/15 bg-amber-500/5 p-3">
                    <p className="text-[11px] font-semibold text-amber-700 dark:text-amber-400 mb-1">Risks and limitations</p>
                    <ul className="list-disc pl-4 space-y-1 text-xs text-slate-600 dark:text-zinc-300">{fix.risk_limitations.map((item, i) => <li key={i}>{item}</li>)}</ul>
                  </div>
                )}
                {fix.diff_snippet && <pre className="overflow-x-auto rounded-lg bg-[#090D16] p-3 text-[11px] text-zinc-200">{fix.diff_snippet}</pre>}
              </div>
            ))}

            {remediation?.verification_summary && (
              <p className="text-[11px] text-amber-700 dark:text-amber-400">{remediation.verification_summary}</p>
            )}
            {remediation?.limitations && remediation.limitations.length > 0 && (
              <div className="rounded-xl border border-amber-500/15 bg-amber-500/5 p-3">
                <p className="text-[11px] font-semibold text-amber-700 dark:text-amber-400 mb-1">Remediation limitations</p>
                <ul className="list-disc pl-4 space-y-1 text-xs text-slate-600 dark:text-zinc-300">{remediation.limitations.map((item, i) => <li key={i}>{item}</li>)}</ul>
              </div>
            )}

            {/* Rationale */}
            {remediation?.rationale && (
              <div className="p-4 rounded-2xl bg-black/5 dark:bg-white/5 border border-black/5 dark:border-white/5 text-xs text-slate-700 dark:text-zinc-300 leading-relaxed">
                <span className="font-semibold text-slate-900 dark:text-white">Architectural Rationale: </span>
                {remediation.rationale}
              </div>
            )}
          </div>

          {/* Supporting Evidence Breakdown */}
          {rootCause?.supporting_evidence && rootCause.supporting_evidence.length > 0 && (
            <div className="ios-card p-6 space-y-4">
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <CheckCircle2 className="w-4 h-4 text-blue-500" />
                <span>Supporting Technical Evidence</span>
              </h3>
              <div className="space-y-2">
                {rootCause.supporting_evidence.map((ev, i) => (
                  <div
                    key={i}
                    className="p-3 rounded-xl bg-black/5 dark:bg-white/5 border border-black/5 dark:border-white/5 text-xs text-slate-700 dark:text-zinc-300 flex items-start gap-2.5"
                  >
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-500 mt-1.5 flex-shrink-0" />
                    <span>{ev}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {rootCause && (
            <div id="detail-root_cause" className="ios-card p-6 space-y-5 scroll-mt-24">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="text-base font-bold text-slate-900 dark:text-white">Root Cause Agent: Ranked Hypotheses</h3>
                  <p className="text-xs text-slate-500 dark:text-zinc-400 mt-1">Ranked investigation leads; confidence is an evidence-coverage score, not a probability.</p>
                </div>
                {rootCause.retrieval_summary && (
                  <span className="text-[11px] rounded-lg px-2.5 py-1 bg-blue-500/10 text-blue-600 dark:text-blue-400">
                    {rootCause.retrieval_summary.relevant_records} relevant / {rootCause.retrieval_summary.total_records_retrieved} retrieved
                  </span>
                )}
              </div>

              {(rootCause.hypotheses || []).map((hypothesis) => (
                <div key={hypothesis.rank} className="rounded-2xl border border-blue-500/20 bg-blue-500/5 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                      #{hypothesis.rank} · {hypothesis.title}
                    </h4>
                    <span className="text-xs font-semibold text-cyan-600 dark:text-cyan-400">
                      {Math.round(hypothesis.confidence * 100)}% · {hypothesis.confidence_level}
                    </span>
                  </div>
                  <p className="text-xs text-slate-700 dark:text-zinc-300 leading-relaxed">{hypothesis.explanation}</p>
                  <p className="text-xs text-slate-600 dark:text-zinc-400"><strong>Investigation:</strong> {hypothesis.technical_cause}</p>
                  <p className="text-xs text-slate-600 dark:text-zinc-400"><strong>Component:</strong> {hypothesis.affected_component}</p>
                  {hypothesis.supporting_evidence.length > 0 && (
                    <div><p className="text-[11px] font-bold uppercase tracking-wide text-emerald-600 dark:text-emerald-400 mb-1">Submitted bug evidence</p>
                      <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700 dark:text-zinc-300">{hypothesis.supporting_evidence.map((item, i) => <li key={i}>{item}</li>)}</ul>
                    </div>
                  )}
                  {hypothesis.historical_reference_ids.length > 0 && (
                    <p className="text-xs text-slate-600 dark:text-zinc-400"><strong>Historical references:</strong> {hypothesis.historical_reference_ids.join(', ')}</p>
                  )}
                  {hypothesis.agent_reasoning.length > 0 && (
                    <div><p className="text-[11px] font-bold uppercase tracking-wide text-blue-600 dark:text-blue-400 mb-1">Agent reasoning</p>
                      <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700 dark:text-zinc-300">{hypothesis.agent_reasoning.map((item, i) => <li key={i}>{item}</li>)}</ul>
                    </div>
                  )}
                  {hypothesis.missing_evidence.length > 0 && (
                    <div><p className="text-[11px] font-bold uppercase tracking-wide text-amber-600 dark:text-amber-400 mb-1">Missing evidence</p>
                      <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700 dark:text-zinc-300">{hypothesis.missing_evidence.map((item, i) => <li key={i}>{item}</li>)}</ul>
                    </div>
                  )}
                </div>
              ))}

              {rootCause.historical_evidence && rootCause.historical_evidence.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-bold uppercase tracking-wide text-emerald-600 dark:text-emerald-400">Retrieved knowledge-base evidence</h4>
                  {rootCause.historical_evidence.map((item, i) => (
                    <div key={i} className="rounded-xl bg-black/5 dark:bg-white/5 p-3 text-xs text-slate-700 dark:text-zinc-300">{item}</div>
                  ))}
                </div>
              )}
              {rootCause.limitations && rootCause.limitations.length > 0 && (
                <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-3">
                  <h4 className="text-xs font-bold text-amber-700 dark:text-amber-400 mb-1">Limitations</h4>
                  <ul className="list-disc pl-4 space-y-1 text-xs text-slate-700 dark:text-zinc-300">{rootCause.limitations.map((item, i) => <li key={i}>{item}</li>)}</ul>
                </div>
              )}
            </div>
          )}
        </div>
      )}

      {/* Tab 2: Historical Duplicates */}
      {activeTab === 'duplicates' && (
        <div className="space-y-6">
          <div id="detail-duplicate_detection" className="ios-card p-6 space-y-4 scroll-mt-24">
            <div className="border-b border-black/5 dark:border-white/5 pb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <GitBranch className="w-5 h-5 text-purple-500" />
                <span>Duplicate Detection Agent: Candidate Rankings (RRF Hybrid Search)</span>
              </h3>
              <p className="text-xs text-slate-500 dark:text-zinc-400 mt-0.5">
                Matched against the historical records currently loaded in this TraceIQ knowledge base. Scores are relevance indicators, not probabilities.
              </p>
              <div className="mt-3 rounded-xl border border-purple-500/20 bg-purple-500/5 p-4 space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-zinc-400">Detection outcome</span>
                  <IOSBadge variant={duplicate?.classification === 'Duplicate' ? 'purple' : 'gray'} size="sm">
                    {duplicate?.classification || (duplicate?.is_duplicate ? 'Duplicate' : 'Not confirmed')}
                  </IOSBadge>
                </div>
                <p className="text-sm text-slate-700 dark:text-zinc-300">{duplicate?.classification_reason || 'Classification details are unavailable for this older report.'}</p>
                {duplicate?.thresholds && <p className="text-[11px] text-zinc-400">Thresholds — Duplicate: {duplicate.thresholds.duplicate.toFixed(2)} · Related: {duplicate.thresholds.related.toFixed(2)}</p>}
              </div>
            </div>

            {(duplicate?.ranked_matches?.length || duplicate?.potential_duplicates?.length) ? (
              <div className="space-y-3">
                {((duplicate?.ranked_matches?.length ? duplicate.ranked_matches : duplicate?.potential_duplicates) || []).map((dup, i) => (
                  <div
                    key={i}
                    className="p-5 rounded-2xl bg-black/5 dark:bg-white/5 border border-black/5 dark:border-white/5 space-y-3 hover:border-purple-500/30 transition-all"
                  >
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-sm text-purple-600 dark:text-purple-400">
                          {dup.defect_id}
                        </span>
                        <span className="text-xs text-zinc-400">({dup.source_repo})</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <IOSBadge variant={dup.match_type === 'duplicate' ? 'purple' : 'gray'} size="sm">{dup.match_type || 'candidate'}</IOSBadge>
                        <IOSBadge variant="purple" size="sm">{Math.round(dup.similarity_score * 100)}% Similarity</IOSBadge>
                      </div>
                    </div>

                    <h4 className="font-semibold text-sm text-slate-900 dark:text-white">
                      {dup.title}
                    </h4>

                    {dup.match_explanation && <p className="text-xs text-slate-600 dark:text-zinc-300">{dup.match_explanation}</p>}
                    {dup.resolution && <div className="rounded-lg bg-emerald-500/5 p-3 text-xs text-slate-700 dark:text-zinc-300"><strong>Historical resolution:</strong> {dup.resolution}</div>}
                    {dup.source_url && <a href={dup.source_url} target="_blank" rel="noreferrer" className="text-xs text-cyan-600 dark:text-cyan-400 underline">Open source issue</a>}
                    <div className="text-[11px] text-zinc-400 font-mono">Retrieval Mode: {dup.retrieval_method}</div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="py-8 text-center text-xs text-zinc-400">
                {duplicate?.classification === 'Insufficient Evidence' ? 'No historical candidates were available. Add or index historical defects to enable duplicate comparison.' : 'No candidate crossed the configured related threshold. This is a new-issue assessment relative to the currently indexed knowledge base, not proof that no duplicate exists.'} Similarity scores are relevance indicators, not probabilities.
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 3: Stack Forensics */}
      {activeTab === 'forensics' && (
        <div className="space-y-6">
          <div id="detail-log_analysis" className="ios-card p-6 space-y-5 scroll-mt-24">
            <div className="border-b border-black/5 dark:border-white/5 pb-3 flex items-center justify-between">
              <div>
                <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                  <Terminal className="w-5 h-5 text-cyan-500" />
                  <span>Log Analysis Agent: Parsed Stack Frames</span>
                </h3>
                <p className="text-xs text-slate-500 dark:text-zinc-400 mt-0.5">
                  Normalized memory addresses and file references for cross-version tracking.
                </p>
              </div>

              {logAnalysis?.exception_type && (
                <IOSBadge variant="red" size="sm">
                  {logAnalysis.exception_type}
                </IOSBadge>
              )}
            </div>

            {(logAnalysis?.detected_format || logAnalysis?.analysis_summary) && (
              <div className="rounded-xl border border-cyan-500/15 bg-cyan-500/5 p-3 space-y-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] uppercase tracking-wide text-cyan-600 font-semibold">Parser Analysis</span>
                  {logAnalysis.detected_format && <span className="text-[10px] font-mono rounded-md px-2 py-0.5 bg-cyan-500/10 text-cyan-700 dark:text-cyan-300">{logAnalysis.detected_format}</span>}
                  {logAnalysis.frame_count !== undefined && <span className="text-[10px] text-slate-500">{logAnalysis.frame_count} frames</span>}
                </div>
                {logAnalysis.analysis_summary && <p className="text-xs text-slate-700 dark:text-zinc-300">{logAnalysis.analysis_summary}</p>}
              </div>
            )}

            {(logAnalysis?.error_message || logAnalysis?.failure_point || logAnalysis?.confidence_score !== undefined) && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {logAnalysis?.error_message && (
                  <div className="rounded-xl bg-red-500/5 border border-red-500/15 p-3 md:col-span-2">
                    <p className="text-[11px] uppercase tracking-wide text-red-500 font-semibold">Extracted Error Message</p>
                    <p className="text-sm text-slate-800 dark:text-zinc-200 mt-1 font-mono">{logAnalysis.error_message}</p>
                  </div>
                )}
                {logAnalysis?.failure_point && (
                  <div className="rounded-xl bg-black/5 dark:bg-white/5 p-3">
                    <p className="text-[11px] uppercase tracking-wide text-slate-500 font-semibold">Likely Failure Point</p>
                    <p className="text-xs font-mono mt-1 text-slate-800 dark:text-zinc-200">
                      {logAnalysis.failure_point.file || 'Unknown'}{logAnalysis.failure_point.line ? `:${logAnalysis.failure_point.line}` : ''}
                    </p>
                    {(logAnalysis.failure_point.class_name || logAnalysis.failure_point.method) && (
                      <p className="text-xs mt-1 text-slate-500">{[logAnalysis.failure_point.class_name, logAnalysis.failure_point.method].filter(Boolean).join(' · ')}</p>
                    )}
                  </div>
                )}
                {logAnalysis?.confidence_score !== undefined && (
                  <div className="rounded-xl bg-black/5 dark:bg-white/5 p-3">
                    <p className="text-[11px] uppercase tracking-wide text-slate-500 font-semibold">Parsing Confidence</p>
                    <p className="text-lg font-bold text-cyan-600 mt-1">{Math.round(logAnalysis.confidence_score * 100)}%</p>
                    <p className="text-[10px] text-slate-500">Evidence coverage score, not a calibrated probability</p>
                  </div>
                )}
              </div>
            )}

            {/* Frame List */}
            {logAnalysis?.stack_frames && logAnalysis.stack_frames.length > 0 ? (
              <div className="space-y-2">
                {logAnalysis.stack_frames.map((frame, idx) => (
                  <div
                    key={idx}
                    className="p-3 rounded-xl bg-black/5 dark:bg-white/5 border border-black/5 dark:border-white/5 font-mono text-xs flex flex-col sm:flex-row sm:items-center justify-between gap-1 text-slate-800 dark:text-zinc-200"
                  >
                    <div className="flex items-center gap-2">
                      <span className="text-blue-500 font-bold">#{idx}</span>
                      <span className="font-semibold text-slate-900 dark:text-white">{frame.function || 'unknown'}</span>
                    </div>
                    <div className="text-zinc-400 text-[11px]">
                      {frame.file}{frame.line ? `:${frame.line}` : ''}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-4 rounded-2xl bg-[#0B0F19] border border-white/10 font-mono text-xs text-zinc-300">
                <pre>{submission.stack_trace || 'No stack trace provided'}</pre>
              </div>
            )}

            {/* Offending Files */}
            {logAnalysis?.suspect_files && (
              <div className="space-y-2 pt-2">
                <span className="text-xs font-semibold text-slate-700 dark:text-zinc-300">
                  Suspect Offending Source Files:
                </span>
                <div className="flex flex-wrap gap-2">
                  {logAnalysis.suspect_files.map((file, i) => (
                    <span
                      key={i}
                      className="px-2.5 py-1 rounded-lg bg-blue-500/10 text-blue-600 dark:text-blue-400 font-mono text-xs border border-blue-500/20"
                    >
                      {file}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Tab 4: Agent Execution Logs */}
      {activeTab === 'agents' && (
        <div className="space-y-6">
          <div className="ios-card p-6 space-y-4">
            <div className="border-b border-black/5 dark:border-white/5 pb-3">
              <h3 className="text-base font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Layers className="w-5 h-5 text-blue-500" />
                <span>Agent Execution Trace</span>
              </h3>
              <p className="text-xs text-slate-500 dark:text-zinc-400 mt-0.5">
                Deterministic agent execution timeline and latency telemetry.
              </p>
            </div>

            <div className="space-y-3">
              {logs.map((log) => (
                <div
                  key={log.id}
                  className="p-4 rounded-2xl bg-black/5 dark:bg-white/5 border border-black/5 dark:border-white/5 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="w-2 h-2 rounded-full bg-emerald-400" />
                      <span className="font-semibold text-xs sm:text-sm text-slate-900 dark:text-white">
                        {log.agent_name}
                      </span>
                    </div>
                    <span className="text-xs font-mono text-zinc-400">
                      {log.execution_time_ms} ms
                    </span>
                  </div>

                  {log.output_payload && (
                    <div className="p-3 rounded-xl bg-[#090D16] border border-white/10 font-mono text-[11px] text-zinc-300 overflow-x-auto">
                      <pre>{JSON.stringify(log.output_payload, null, 2)}</pre>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
