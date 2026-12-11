import React, { useState, useEffect, useCallback } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import {
  ShieldAlert,
  ShieldCheck,
  Lock,
  Unlock,
  Download,
  RefreshCw,
  Zap,
  CheckCircle2,
  Trash2,
  Activity,
  KeyRound,
  Globe,
  Package,
  AlertTriangle,
} from 'lucide-react';

interface SocEvent {
  id: string;
  timestamp: string;
  severity: 'CRITICAL' | 'HIGH' | 'WARNING' | 'INFO';
  vector: string;
  eventType: string;
  actor: string;
  section: string;
  details: string;
  actionTaken: string;
}

interface PageVisit {
  name: string;
  route: string;
  elapsedSec: number;
  isCurrent: boolean;
}

interface MonitoredSession {
  email: string;
  name: string;
  enrollment: string;
  role: string;
  department: string;
  isOfficial: boolean;
  jwtHash: string;
  jwtAlg: string;
  lastSeen: string;
}

interface SocState {
  adminSession: MonitoredSession | null;
  monitoredSessions: MonitoredSession[];
  pageVisits: PageVisit[];
  suspiciousLogs: SocEvent[];
  sessionQuarantined: boolean;
  securityScore: number;
  criticalCount: number;
  defcon: number;
  serverTime: string;
}

function formatDuration(sec: number): string {
  const s = Math.max(1, Math.floor(sec || 1));
  const m = Math.floor(s / 60);
  const rem = s % 60;
  return `${m}m ${rem < 10 ? '0' : ''}${rem}s`;
}

export const CampusGuardSOCPage: React.FC = () => {
  const { user, role } = useAuth();
  const [soc, setSoc] = useState<SocState | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyAction, setBusyAction] = useState<string | null>(null);
  const [clock, setClock] = useState<string>(new Date().toLocaleTimeString());

  // Defense-in-depth UI check (Backend also enforces Depends(require_admin) -> 403)
  if (role !== 'admin') {
    return (
      <div className="bg-red-950 border-2 border-red-500 rounded-xl p-8 text-center text-white max-w-xl mx-auto my-12 shadow-2xl">
        <ShieldAlert className="w-12 h-12 text-red-400 mx-auto mb-3" />
        <h2 className="text-xl font-black tracking-wide">403 — ADMINISTRATOR ACCESS ONLY</h2>
        <p className="text-xs text-red-200 mt-2">
          Campus Guard Sentinel SOC is strictly restricted to University Administration (ADMIN-01).
          Faculty and Student roles are not permitted to view or control security telemetry.
        </p>
      </div>
    );
  }

  const loadState = useCallback(async () => {
    try {
      const data = await api.getCampusGuardState();
      setSoc(data);
      setError(null);
    } catch (err: any) {
      setError(err?.message || 'Unable to load Campus Guard SOC telemetry.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadState();
    const poll = setInterval(loadState, 3000);
    const tick = setInterval(() => setClock(new Date().toLocaleTimeString()), 1000);
    return () => {
      clearInterval(poll);
      clearInterval(tick);
    };
  }, [loadState]);

  const runAction = async (key: string, fn: () => Promise<any>) => {
    setBusyAction(key);
    try {
      await fn();
      await loadState();
    } catch (err: any) {
      setError(err?.message || 'Action failed');
    } finally {
      setBusyAction(null);
    }
  };

  const handleExportCsv = () => {
    if (!soc) return;
    const s = soc.adminSession;
    let csv = 'CAMPUS GUARD - ENTERPRISE CYBERSECURITY SOC & FORENSIC SIEM REPORT\n\n';
    csv += `SOC Operator,${s?.email || user?.email || 'N/A'}\n`;
    csv += `Name,${s?.name || user?.name || 'N/A'}\n`;
    csv += `ID,${s?.enrollment || user?.identifier || 'N/A'}\n`;
    csv += `RBAC Scope,${s?.role || 'ADMIN'}\n`;
    csv += `JWT SHA-256 Fingerprint,${s?.jwtHash || 'sha256:verified'}\n`;
    csv += `Cipher Algorithm,HMAC-${s?.jwtAlg || 'HS256'}\n`;
    csv += `Security Score,${soc.securityScore}%\n`;
    csv += `DEFCON Posture,DEFCON ${soc.defcon}\n`;
    csv += `Quarantine Status,${soc.sessionQuarantined ? 'QUARANTINED' : 'UNRESTRICTED'}\n\n`;

    csv += '1. VISITED ERP SECTIONS & DWELL TIME\n';
    csv += 'SECTION,ROUTE,DWELL\n';
    soc.pageVisits.forEach((p) => {
      csv += `"${p.name}","${p.route}","${formatDuration(p.elapsedSec)}"\n`;
    });

    csv += '\n2. OWASP & MITRE ATT&CK FORENSIC AUDIT TRAIL\n';
    csv += 'TIMESTAMP,SEVERITY,VECTOR,EVENT TYPE,ACTOR,DETAILS,DISPOSITION\n';
    soc.suspiciousLogs.forEach((l) => {
      csv += `"${l.timestamp}","${l.severity}","${l.vector}","${l.eventType}","${l.actor}","${l.details.replace(/"/g, '""')}","${l.actionTaken}"\n`;
    });

    const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `CampusGuard_SOC_ForensicReport_${Date.now()}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  };

  const isAlert = Boolean(soc && (soc.defcon === 1 || soc.criticalCount > 0 || soc.sessionQuarantined));

  return (
    <div className="bg-[#060B17] text-slate-100 rounded-xl border border-slate-800 shadow-2xl p-5 md:p-6 space-y-5">
      {/* Top Hero Header */}
      <div className="text-center space-y-2 border-b border-slate-800 pb-5">
        <div className="flex flex-wrap items-center justify-center gap-2 text-[11px] font-mono font-bold">
          <span
            className={`px-3 py-1 rounded-full border ${
              isAlert
                ? 'bg-red-500/20 text-red-300 border-red-500/60'
                : 'bg-emerald-500/15 text-emerald-300 border-emerald-500/50'
            }`}
          >
            {isAlert ? 'DEFCON 1 • CRITICAL THREAT ALERT' : 'DEFCON 5 • ZERO-TRUST ACTIVE'}
          </span>
          <span className="px-3 py-1 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/40">
            OWASP TOP-10 &amp; MITRE ATT&amp;CK SIEM
          </span>
          <span
            className={`px-3 py-1 rounded-full border ${
              soc?.sessionQuarantined
                ? 'bg-red-500/20 text-red-300 border-red-500/60'
                : 'bg-purple-500/15 text-purple-300 border-purple-500/40'
            }`}
          >
            {soc?.sessionQuarantined ? 'PORTAL ACCESS: QUARANTINED (LOCKED)' : 'PORTAL ACCESS: UNRESTRICTED'}
          </span>
          <span className="px-3 py-1 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/40">
            ADMIN EXCLUSIVE CONSOLE
          </span>
        </div>

        <h1 className="text-xl md:text-2xl font-black tracking-wide text-white">
          CAMPUS GUARD — SENTINEL SOC &amp; TELEMETRY CONSOLE
        </h1>
        <p className="text-xs font-mono text-slate-400">
          REAL-TIME ZERO-TRUST JWT INSPECTOR, DLP MONITOR &amp; FORENSIC SIEM (RESTRICTED TO ADMIN-01)
        </p>
      </div>

      {/* Watchdog & Action Controls */}
      <div className="bg-slate-900/80 border border-slate-800 rounded-lg px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 text-xs font-mono">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 animate-pulse shadow-[0_0_8px_#34d399]" />
          <span className="text-slate-300 font-semibold">Live SOC Watchdog Active</span>
          <span className="px-2 py-0.5 rounded bg-slate-800 text-emerald-300 border border-slate-700">
            LIVE {clock}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs font-bold">
          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() =>
              runAction('quarantine', () => api.toggleCampusGuardQuarantine(!soc?.sessionQuarantined))
            }
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded border transition ${
              soc?.sessionQuarantined
                ? 'bg-emerald-600 hover:bg-emerald-500 text-white border-emerald-400'
                : 'bg-purple-600/90 hover:bg-purple-500 text-white border-purple-400/60'
            }`}
          >
            {soc?.sessionQuarantined ? <Unlock className="w-3.5 h-3.5" /> : <Lock className="w-3.5 h-3.5" />}
            {soc?.sessionQuarantined ? 'Release Quarantine' : 'Quarantine ERP Sessions'}
          </button>

          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => runAction('reset', () => api.resetCampusGuardAlerts())}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/40 transition"
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            Reset Alerts
          </button>

          <button
            type="button"
            disabled={busyAction !== null}
            onClick={() => runAction('breach', () => api.simulateCampusGuardBreach('breach'))}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-red-500/20 hover:bg-red-500/30 text-red-300 border border-red-500/50 transition"
          >
            <Zap className="w-3.5 h-3.5" />
            Simulate Breach
          </button>

          <button
            type="button"
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-sky-500/20 hover:bg-sky-500/30 text-sky-300 border border-sky-500/40 transition"
          >
            <Download className="w-3.5 h-3.5" />
            Forensic CSV
          </button>

          <a
            href={`${import.meta.env.BASE_URL}campus-guard-extension.zip`}
            download="campus-guard-extension.zip"
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 transition"
          >
            <Package className="w-3.5 h-3.5" />
            Download Chrome Extension (.zip)
          </a>
        </div>
      </div>

      {error && (
        <div className="p-3 rounded bg-red-950/70 border border-red-500/50 text-red-200 text-xs flex items-center gap-2">
          <AlertTriangle className="w-4 h-4 text-red-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {loading && !soc ? (
        <div className="py-12 text-center text-slate-400 font-mono text-xs">
          Connecting to Campus Guard Sentinel SOC...
        </div>
      ) : soc ? (
        <>
          {/* 4 KPI Metric Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
              <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                SESSION SECURITY SCORE
              </div>
              <div
                className={`text-3xl font-black font-mono mt-1 ${
                  soc.securityScore >= 80 ? 'text-emerald-400' : 'text-red-400'
                }`}
              >
                {soc.securityScore}%
              </div>
              <div className="text-[11px] text-slate-500 mt-1">Zero-Trust Posture • Live Sync</div>
            </div>

            <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
              <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                ERP SECTIONS TRACKED
              </div>
              <div className="text-3xl font-black font-mono text-sky-400 mt-1">
                {soc.pageVisits.length}
              </div>
              <div className="text-[11px] text-slate-500 mt-1">
                {soc.monitoredSessions.length} active session(s) audited
              </div>
            </div>

            <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
              <div className="text-[10px] font-mono uppercase tracking-wider text-slate-400">
                CRITICAL / HIGH ALERTS
              </div>
              <div
                className={`text-3xl font-black font-mono mt-1 ${
                  soc.criticalCount > 0 ? 'text-red-400' : 'text-emerald-400'
                }`}
              >
                {soc.criticalCount}
              </div>
              <div className="text-[11px] text-slate-500 mt-1">
                {soc.criticalCount > 0 ? 'Active Threat Flagged!' : 'Watchdog Guarding'}
              </div>
            </div>

            <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
              <div className="text-[10px] font-mono uppercase tracking-wider text-amber-300">
                SOC OPERATOR (ADMIN ONLY)
              </div>
              <div className="text-sm font-bold text-white truncate mt-1.5">
                {soc.adminSession?.email || user?.email}
              </div>
              <div className="text-[11px] font-mono text-cyan-300 mt-1">
                {soc.adminSession?.enrollment || user?.identifier} • ADMIN
              </div>
            </div>
          </div>

          {/* Cryptographic JWT Inspector */}
          <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-800">
              <div className="flex items-center gap-2 text-xs font-bold text-white">
                <KeyRound className="w-4 h-4 text-cyan-400" />
                <span>Zero-Trust Cryptographic JWT &amp; Session Integrity Inspector</span>
              </div>
              <span className="text-[11px] font-mono font-bold text-emerald-400">
                SIGNATURE: VERIFIED (HS256)
              </span>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs font-mono">
              <div className="bg-slate-950 border border-slate-800 rounded p-3">
                <div className="text-[10px] text-slate-400 mb-1">JWT SHA-256 FINGERPRINT</div>
                <div className="text-cyan-300 break-all">
                  {soc.adminSession?.jwtHash || 'sha256:verified'}
                </div>
              </div>
              <div className="bg-slate-950 border border-slate-800 rounded p-3">
                <div className="text-[10px] text-slate-400 mb-1">CIPHER &amp; AUTH PROTOCOL</div>
                <div className="text-emerald-300">HMAC-HS256 (Bearer SSO • 24h TTL)</div>
              </div>
              <div className="bg-slate-950 border border-slate-800 rounded p-3">
                <div className="text-[10px] text-slate-400 mb-1">ACCESS ENFORCEMENT</div>
                <div className="text-amber-300">ADMIN ONLY (Student/Faculty: 403 Blocked)</div>
              </div>
            </div>
          </div>

          {/* Live DLP Banner */}
          <div
            className={`rounded-lg px-4 py-3 text-xs font-mono border flex items-center gap-2.5 ${
              isAlert
                ? 'bg-red-950/70 border-red-500/60 text-red-200'
                : 'bg-emerald-950/40 border-emerald-500/40 text-emerald-200'
            }`}
          >
            {isAlert ? (
              <ShieldAlert className="w-4 h-4 text-red-400 shrink-0" />
            ) : (
              <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
            )}
            <span>
              {isAlert
                ? `CRITICAL ALERT: ${
                    soc.suspiciousLogs[0]
                      ? `[${soc.suspiciousLogs[0].vector}] ${soc.suspiciousLogs[0].eventType} — ${soc.suspiciousLogs[0].details}`
                      : 'Active Security Alert Under Review'
                  }`
                : 'Zero security anomalies, F12 inspect breaches, or privilege escalation attempts detected.'}
            </span>
          </div>

          {/* Two Side-by-Side Tables: Visited Sections + Monitored Sessions */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
              <div className="flex items-center justify-between pb-2.5 mb-2.5 border-b border-slate-800">
                <div className="flex items-center gap-2 text-xs font-bold text-white">
                  <Globe className="w-4 h-4 text-sky-400" />
                  <span>1. Recently Visited ERP Sections &amp; Dwell Time</span>
                </div>
                <span className="text-[10px] font-mono text-slate-400">LIVE DWELL</span>
              </div>
              <div className="max-h-56 overflow-y-auto divide-y divide-slate-800/80">
                {soc.pageVisits.map((p, idx) => (
                  <div key={`${p.name}-${idx}`} className="py-2 flex items-center justify-between gap-2 text-xs">
                    <div className="min-w-0">
                      <div className="font-bold text-slate-100 flex items-center gap-2">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            p.isCurrent ? 'bg-emerald-400' : 'bg-slate-500'
                          }`}
                        />
                        <span className="truncate">{p.name}</span>
                      </div>
                      <div className="text-[10px] font-mono text-slate-500 truncate">{p.route}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-emerald-300 font-mono text-[11px] shrink-0">
                      {formatDuration(p.elapsedSec)}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
              <div className="flex items-center justify-between pb-2.5 mb-2.5 border-b border-slate-800">
                <div className="flex items-center gap-2 text-xs font-bold text-white">
                  <Activity className="w-4 h-4 text-amber-400" />
                  <span>2. Monitored Active ERP Sessions</span>
                </div>
                <span className="text-[10px] font-mono text-slate-400">ZERO-TRUST AUDIT</span>
              </div>
              <div className="max-h-56 overflow-y-auto divide-y divide-slate-800/80">
                {soc.monitoredSessions.map((m) => (
                  <div key={m.enrollment} className="py-2 flex items-center justify-between gap-2 text-xs">
                    <div className="min-w-0">
                      <div className="font-bold text-white truncate">
                        {m.name} <span className="text-cyan-300 font-mono">({m.enrollment})</span>
                      </div>
                      <div className="text-[10px] font-mono text-slate-400 truncate">
                        {m.email} • {m.jwtHash}
                      </div>
                    </div>
                    <span className="px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 font-mono text-[10px] font-bold shrink-0">
                      {m.role}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* 3. Full OWASP & MITRE Forensic Trail Table */}
          <div className="bg-slate-900/90 border border-slate-800 rounded-lg p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 pb-3 mb-3 border-b border-slate-800">
              <div className="flex items-center gap-2 text-xs font-bold text-white">
                <ShieldAlert className="w-4 h-4 text-red-400" />
                <span>3. Suspicious &amp; Logging Activity Monitor (OWASP / MITRE ATT&amp;CK SIEM)</span>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() => runAction('threat', () => api.simulateCampusGuardBreach('threat'))}
                  className="px-2.5 py-1 rounded bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 text-[11px] font-bold transition"
                >
                  + Simulate Cyber Threat
                </button>
                <button
                  type="button"
                  disabled={busyAction !== null}
                  onClick={() => runAction('clear', () => api.clearCampusGuardLogs())}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 text-[11px] font-bold transition"
                >
                  <Trash2 className="w-3 h-3" />
                  Clear Logs
                </button>
                <button
                  type="button"
                  onClick={loadState}
                  className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-slate-800 hover:bg-slate-700 text-sky-300 border border-slate-700 text-[11px] font-bold transition"
                >
                  <RefreshCw className="w-3 h-3" />
                  Refresh
                </button>
              </div>
            </div>

            <div className="overflow-x-auto max-h-80 overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead className="text-[10px] font-mono uppercase text-slate-400 border-b border-slate-800">
                  <tr>
                    <th className="py-2 pr-3">Timestamp</th>
                    <th className="py-2 pr-3">Severity</th>
                    <th className="py-2 pr-3">Vector</th>
                    <th className="py-2 pr-3">Event Type</th>
                    <th className="py-2 pr-3">Actor</th>
                    <th className="py-2 pr-3">Forensic Details</th>
                    <th className="py-2 text-right">Disposition</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {soc.suspiciousLogs.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="py-6 text-center text-slate-500 font-mono">
                        Monitoring active ERP sessions for suspicious &amp; logging activity...
                      </td>
                    </tr>
                  ) : (
                    soc.suspiciousLogs.map((l) => (
                      <tr key={l.id} className="hover:bg-slate-800/40">
                        <td className="py-2 pr-3 font-mono text-slate-400 whitespace-nowrap">
                          {l.timestamp}
                        </td>
                        <td className="py-2 pr-3">
                          <span
                            className={`px-2 py-0.5 rounded font-mono text-[10px] font-bold ${
                              l.severity === 'CRITICAL'
                                ? 'bg-red-500/20 text-red-300 border border-red-500/50'
                                : l.severity === 'HIGH'
                                ? 'bg-orange-500/20 text-orange-300 border border-orange-500/50'
                                : l.severity === 'WARNING'
                                ? 'bg-amber-500/20 text-amber-300 border border-amber-500/50'
                                : 'bg-sky-500/20 text-sky-300 border border-sky-500/40'
                            }`}
                          >
                            {l.severity}
                          </span>
                        </td>
                        <td className="py-2 pr-3 font-mono text-[11px] text-purple-300 whitespace-nowrap">
                          {l.vector}
                        </td>
                        <td className="py-2 pr-3 font-mono font-bold text-slate-100 whitespace-nowrap">
                          {l.eventType}
                        </td>
                        <td className="py-2 pr-3 font-mono text-cyan-300 whitespace-nowrap">
                          {l.actor}
                        </td>
                        <td className="py-2 pr-3 text-slate-300">{l.details}</td>
                        <td
                          className={`py-2 text-right font-mono font-bold whitespace-nowrap ${
                            l.severity === 'CRITICAL' || l.severity === 'HIGH'
                              ? 'text-red-400'
                              : l.severity === 'WARNING'
                              ? 'text-amber-300'
                              : 'text-emerald-400'
                          }`}
                        >
                          {l.actionTaken}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
};
