import React, { useCallback, useEffect, useState } from 'react';
import { Activity, RefreshCw, Filter, AlertTriangle, Layers, Bug, TrendingUp } from 'lucide-react';
import {
  ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid,
  PieChart, Pie, Cell, LineChart, Line, Legend
} from 'recharts';
import { api, DefectAnalytics } from '../services/api';

const COLORS = ['#007AFF', '#30B0C7', '#FF9500', '#AF52DE', '#34C759', '#FF3B30', '#5856D6'];
const card = 'ios-card p-5';
const selectClass = 'w-full rounded-xl border border-black/10 dark:border-white/10 bg-white/70 dark:bg-zinc-900 px-3 py-2 text-sm text-slate-800 dark:text-zinc-100';

const ChartCard: React.FC<{title: string; children: React.ReactNode; note?: string}> = ({ title, children, note }) => (
  <section className={`${card} space-y-4`}>
    <h2 className="font-bold text-sm text-slate-900 dark:text-white">{title}</h2>
    <div className="h-64 w-full">{children}</div>
    {note && <p className="text-[11px] text-zinc-500">{note}</p>}
  </section>
);

export const AnalyticsPage: React.FC = () => {
  const [data, setData] = useState<DefectAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [component, setComponent] = useState('');
  const [severity, setSeverity] = useState('');
  const [priority, setPriority] = useState('');
  const [exceptionType, setExceptionType] = useState('');
  const [category, setCategory] = useState('');
  const [language, setLanguage] = useState('');
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [source, setSource] = useState('all');

  const load = useCallback(async () => {
    setLoading(true); setError('');
    try {
      const result = await api.getDefectAnalytics({
        component: component || undefined, severity: severity || undefined,
        priority: priority || undefined, exception_type: exceptionType || undefined,
        category: category || undefined, language: language || undefined,
        start_date: startDate || undefined, end_date: endDate || undefined, source,
      });
      setData(result);
    } catch (e: any) {
      setError(e?.response?.data?.detail || e?.message || 'Unable to load analytics.');
    } finally { setLoading(false); }
  }, [component, severity, priority, exceptionType, category, language, startDate, endDate, source]);

  useEffect(() => { load(); }, [load]);
  const clearFilters = () => {
    setComponent(''); setSeverity(''); setPriority(''); setExceptionType('');
    setCategory(''); setLanguage(''); setStartDate(''); setEndDate(''); setSource('all');
  };
  const distributions = data?.distributions;
  const bar = (items?: {name: string; count: number}[]) => (items || []).slice(0, 8);

  return (
    <div className="max-w-7xl mx-auto space-y-6 pb-16">
      <header className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2"><Activity className="w-6 h-6 text-blue-500" />
            <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 dark:text-white">Defect Analytics</h1>
          </div>
          <p className="text-sm text-slate-600 dark:text-zinc-400 mt-1">Recurring defect patterns, component hotspots, diagnosis trends and semantic clusters.</p>
        </div>
        <button onClick={load} disabled={loading} className="inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold bg-[#007AFF] text-white disabled:opacity-50">
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} /> Refresh analytics
        </button>
      </header>

      <section className={`${card} space-y-4`}>
        <div className="flex items-center gap-2 font-bold text-sm"><Filter className="w-4 h-4 text-blue-500" /> Analytics filters</div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          <input className={selectClass} placeholder="Component contains…" value={component} onChange={e => setComponent(e.target.value)} />
          <select className={selectClass} value={severity} onChange={e => setSeverity(e.target.value)}>
            <option value="">All severities</option><option value="critical">Critical</option><option value="high">High</option><option value="medium">Medium</option><option value="low">Low</option>
          </select>
          <select className={selectClass} value={priority} onChange={e => setPriority(e.target.value)}>
            <option value="">All priorities</option><option value="p1">P1</option><option value="p2">P2</option><option value="p3">P3</option><option value="p4">P4</option>
          </select>
          <input className={selectClass} placeholder="Exception type contains…" value={exceptionType} onChange={e => setExceptionType(e.target.value)} />
          <input className={selectClass} placeholder="Bug category contains…" value={category} onChange={e => setCategory(e.target.value)} />
          <input className={selectClass} placeholder="Language contains…" value={language} onChange={e => setLanguage(e.target.value)} />
          <label className="text-xs text-zinc-500">From<input type="date" className={selectClass} value={startDate} onChange={e => setStartDate(e.target.value)} /></label>
          <label className="text-xs text-zinc-500">To<input type="date" className={selectClass} value={endDate} onChange={e => setEndDate(e.target.value)} /></label>
          <select className={selectClass} value={source} onChange={e => setSource(e.target.value)}>
            <option value="all">Submitted + historical scope</option><option value="submitted">Submitted bugs only</option><option value="historical">Historical records only</option>
          </select>
          <button onClick={clearFilters} className="rounded-xl border border-black/10 dark:border-white/10 px-3 py-2 text-sm">Clear filters</button>
        </div>
      </section>

      {error && <div className="rounded-xl border border-red-300 bg-red-50 dark:bg-red-950/30 p-4 text-sm text-red-700 dark:text-red-300">{error}</div>}
      {loading && <div className="text-sm text-zinc-500 py-8 text-center">Calculating defect analytics…</div>}
      {!loading && data && <>
        <section className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            { label: 'Submitted bugs', value: data.summary.total_submissions, icon: Bug },
            { label: 'Diagnosed submissions', value: data.summary.diagnosed_submissions, icon: Activity },
            { label: 'Recurring components', value: data.summary.recurring_components, icon: Layers },
            { label: 'Duplicate submissions', value: data.summary.duplicate_submissions, icon: AlertTriangle },
          ].map(item => { const Icon = item.icon; return <div className={card} key={item.label}>
            <Icon className="w-4 h-4 text-blue-500 mb-2" /><div className="text-2xl font-extrabold text-slate-900 dark:text-white">{item.value}</div>
            <div className="text-xs text-zinc-500">{item.label}</div>
          </div>; })}
        </section>

        <section className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <ChartCard title="Severity distribution">
            <ResponsiveContainer><PieChart><Pie data={distributions?.severity || []} dataKey="count" nameKey="name" innerRadius={55} outerRadius={90} label>
              {(distributions?.severity || []).map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie><Tooltip /><Legend /></PieChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Priority distribution">
            <ResponsiveContainer><BarChart data={distributions?.priority || []}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="#007AFF" radius={[6,6,0,0]} /></BarChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Most affected components">
            <ResponsiveContainer><BarChart data={bar(distributions?.components)} layout="vertical" margin={{left: 24}}><CartesianGrid strokeDasharray="3 3" /><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={110} /><Tooltip /><Bar dataKey="count" fill="#30B0C7" radius={[0,6,6,0]} /></BarChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Recurring exception types">
            <ResponsiveContainer><BarChart data={bar(distributions?.exception_types)} layout="vertical" margin={{left: 24}}><CartesianGrid strokeDasharray="3 3" /><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={110} /><Tooltip /><Bar dataKey="count" fill="#AF52DE" radius={[0,6,6,0]} /></BarChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Monthly submitted bug frequency">
            <ResponsiveContainer><LineChart data={data.trends.monthly_frequency}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="month" /><YAxis allowDecimals={false} /><Tooltip /><Line type="monotone" dataKey="count" stroke="#007AFF" strokeWidth={3} /></LineChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Recurring error patterns">
            <ResponsiveContainer><BarChart data={bar(distributions?.error_patterns)} layout="vertical" margin={{left: 24}}><CartesianGrid strokeDasharray="3 3" /><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={140} /><Tooltip /><Bar dataKey="count" fill="#FF9500" /></BarChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Common root causes">
            <ResponsiveContainer><BarChart data={bar(distributions?.root_causes)} layout="vertical" margin={{left: 24}}><CartesianGrid strokeDasharray="3 3" /><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={140} /><Tooltip /><Bar dataKey="count" fill="#34C759" /></BarChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Duplicate classification">
            <ResponsiveContainer><PieChart><Pie data={distributions?.duplicate_status || []} dataKey="count" nameKey="name" outerRadius={90} label>
              {(distributions?.duplicate_status || []).map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie><Tooltip /><Legend /></PieChart></ResponsiveContainer>
          </ChartCard>
          <ChartCard title="Historical resolution statuses referenced by diagnoses">
            <ResponsiveContainer><BarChart data={bar(distributions?.resolution_statuses)}><CartesianGrid strokeDasharray="3 3" /><XAxis dataKey="name" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="count" fill="#34C759" radius={[6,6,0,0]} /></BarChart></ResponsiveContainer>
          </ChartCard>
        </section>

        <section className={`${card} space-y-3`}>
          <div className="flex items-center gap-2"><TrendingUp className="w-4 h-4 text-blue-500" /><h2 className="font-bold text-sm">Component and category trend direction</h2></div>
          <p className="text-[11px] text-zinc-500">Compares the latest month with the immediately preceding month. A direction is shown only when timestamp history supports it.</p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div><h3 className="text-xs font-semibold mb-2">Components</h3>
              {data.trends.component_directions.length ? data.trends.component_directions.slice(0, 8).map(item => <div key={item.component} className="flex justify-between gap-2 text-xs py-2 border-b border-black/5 dark:border-white/5"><span>{item.component}</span><strong className={item.direction === 'increasing' ? 'text-red-500' : item.direction === 'decreasing' ? 'text-emerald-500' : 'text-zinc-500'}>{item.direction.replace(/_/g, ' ')}</strong></div>) : <p className="text-xs text-zinc-500">No component trend history yet.</p>}
            </div>
            <div><h3 className="text-xs font-semibold mb-2">Categories</h3>
              {data.trends.category_directions.length ? data.trends.category_directions.slice(0, 8).map(item => <div key={item.category} className="flex justify-between gap-2 text-xs py-2 border-b border-black/5 dark:border-white/5"><span>{item.category}</span><strong className={item.direction === 'increasing' ? 'text-red-500' : item.direction === 'decreasing' ? 'text-emerald-500' : 'text-zinc-500'}>{item.direction.replace(/_/g, ' ')}</strong></div>) : <p className="text-xs text-zinc-500">No category trend history yet.</p>}
            </div>
          </div>
        </section>

        <section className={`${card} space-y-3`}>
          <div className="flex items-center justify-between gap-3"><h2 className="font-bold text-sm">Semantic bug clusters</h2><span className="text-[11px] text-zinc-500">{data.semantic_clustering_status.replace(/_/g, ' ')}</span></div>
          {data.semantic_clusters.length ? data.semantic_clusters.map(cluster => <div key={cluster.cluster_id} className="rounded-xl border border-black/10 dark:border-white/10 p-3">
            <div className="flex justify-between gap-3"><strong className="text-sm">{cluster.label}</strong><span className="text-xs text-blue-500">{cluster.member_count} related records</span></div>
            <div className="text-[11px] text-zinc-500 mt-1">Cosine similarity threshold: {cluster.similarity_threshold}</div>
            <ul className="mt-2 space-y-1">{cluster.members.map(member => <li key={`${member.source}-${member.id}`} className="text-xs text-zinc-600 dark:text-zinc-300">{member.title} <span className="text-zinc-400">({member.source})</span></li>)}</ul>
          </div>) : <p className="text-sm text-zinc-500">No semantic clusters available. This may mean the real SentenceTransformer model is unavailable, there are too few records, or no group met the similarity threshold. Hash fallback vectors are not reported as semantic results.</p>}
          <p className="text-[11px] text-zinc-500">Historical records in scope: {data.summary.historical_records_in_scope}. Historical source fields not present in the dataset are not inferred.</p>
        </section>

        <section className={`${card} space-y-2`}>
          <h2 className="font-bold text-sm">Recurring remediation patterns</h2>
          {data.recurring_patterns.remediation_patterns.length ? data.recurring_patterns.remediation_patterns.map(item => <div key={item.name} className="flex justify-between text-sm border-b border-black/5 dark:border-white/5 py-2"><span>{item.name}</span><strong>{item.count}</strong></div>) : <p className="text-sm text-zinc-500">No recurring remediation pattern found in the available diagnosis records.</p>}
        </section>
        <section className="text-[11px] text-zinc-500 space-y-1">{data.data_notes.map(note => <p key={note}>• {note}</p>)}</section>
      </>}
    </div>
  );
};
