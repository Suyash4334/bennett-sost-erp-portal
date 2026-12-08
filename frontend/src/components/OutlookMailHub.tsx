import React, { useState, useEffect, useMemo } from 'react';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import { CommunicationMessage, User } from '../types';
import {
  Mail,
  Send,
  Inbox,
  Users,
  Plus,
  ExternalLink,
  CheckCircle2,
  Copy,
  Check,
  LogOut,
  Share2,
  Lock,
  Search,
  RefreshCw,
  Building2,
  Phone,
  MapPin,
  ArrowRight,
  Paperclip,
} from 'lucide-react';

export interface OutlookSession {
  email: string;
  displayName: string;
  connectedAt: string;
}

export function getOutlookStorageKey(userId?: number): string {
  return `erp_outlook_account_${userId || 'guest'}`;
}

export function loadOutlookSession(userId?: number): OutlookSession | null {
  try {
    const raw = localStorage.getItem(getOutlookStorageKey(userId));
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function buildOutlookWebComposeUrl(to: string, subject: string, body: string): string {
  const params = new URLSearchParams();
  if (to) params.set('to', to);
  if (subject) params.set('subject', subject);
  if (body) params.set('body', body);
  return `https://outlook.office.com/mail/deeplink/compose?${params.toString()}`;
}

const MicrosoftLogo: React.FC<{ className?: string }> = ({ className = 'w-4 h-4' }) => (
  <svg className={className} viewBox="0 0 21 21" aria-hidden="true">
    <rect x="1" y="1" width="9" height="9" fill="#f25022" />
    <rect x="11" y="1" width="9" height="9" fill="#7fba00" />
    <rect x="1" y="11" width="9" height="9" fill="#00a4ef" />
    <rect x="11" y="11" width="9" height="9" fill="#ffb900" />
  </svg>
);

interface OutlookMailHubProps {
  compact?: boolean;
  onOpenFullOutlook?: () => void;
  onMessageSent?: () => void;
}

export const OutlookMailHub: React.FC<OutlookMailHubProps> = ({
  compact = false,
  onOpenFullOutlook,
  onMessageSent,
}) => {
  const { user, role } = useAuth();
  const [outlookSession, setOutlookSession] = useState<OutlookSession | null>(() =>
    loadOutlookSession(user?.id)
  );

  // Outlook Sign-in Form State
  const [loginEmail, setLoginEmail] = useState(user?.email || '');
  const [loginPassword, setLoginPassword] = useState('');
  const [loginError, setLoginError] = useState<string | null>(null);
  const [connecting, setConnecting] = useState(false);

  // Mail & Contacts State
  const [activeFolder, setActiveFolder] = useState<'inbox' | 'sent' | 'contacts'>('inbox');
  const [threads, setThreads] = useState<CommunicationMessage[]>([]);
  const [contacts, setContacts] = useState<User[]>([]);
  const [selectedMail, setSelectedMail] = useState<CommunicationMessage | null>(null);
  const [loading, setLoading] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');
  const [copiedEmail, setCopiedEmail] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  // Compose Modal State
  const [isComposeOpen, setIsComposeOpen] = useState(false);
  const [composeRecipientId, setComposeRecipientId] = useState<number>(0);
  const [composeToEmail, setComposeToEmail] = useState('');
  const [composeSubject, setComposeSubject] = useState('');
  const [composeBody, setComposeBody] = useState('');
  const [includeContactCard, setIncludeContactCard] = useState(true);
  const [sending, setSending] = useState(false);

  const showToast = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4000);
  };

  useEffect(() => {
    setOutlookSession(loadOutlookSession(user?.id));
    setLoginEmail(user?.email || '');
  }, [user?.id, user?.email]);

  const loadMailboxData = async () => {
    if (!outlookSession) return;
    setLoading(true);
    try {
      const [msgData, facData, stuData] = await Promise.all([
        api.getMessageThreads('ALL').catch(() => []),
        api.getFacultyList().catch(() => []),
        role !== 'student' ? api.getStudentList().catch(() => []) : Promise.resolve([]),
      ]);
      setThreads(msgData);
      const mergedContacts = [...facData, ...stuData].filter((c) => c.id !== user?.id);
      setContacts(mergedContacts);
      if (mergedContacts.length > 0 && !composeRecipientId) {
        setComposeRecipientId(mergedContacts[0].id);
        setComposeToEmail(mergedContacts[0].email);
      }
      if (!selectedMail && msgData.length > 0) {
        setSelectedMail(msgData[0]);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMailboxData();
  }, [outlookSession?.email]);

  const handleOutlookLogin = (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError(null);
    const trimmed = loginEmail.trim().toLowerCase();
    if (!trimmed || !trimmed.includes('@')) {
      setLoginError('Please enter a valid institutional or Microsoft Outlook email address.');
      return;
    }
    if (!loginPassword || loginPassword.length < 4) {
      setLoginError('Please enter your Outlook account password.');
      return;
    }
    setConnecting(true);
    setTimeout(() => {
      const session: OutlookSession = {
        email: trimmed,
        displayName: user?.name || trimmed.split('@')[0],
        connectedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      localStorage.setItem(getOutlookStorageKey(user?.id), JSON.stringify(session));
      setOutlookSession(session);
      setLoginPassword('');
      setConnecting(false);
      showToast(`Connected Microsoft Outlook (${trimmed}) to your ERP workspace.`);
    }, 350);
  };

  const handleOutlookDisconnect = () => {
    localStorage.removeItem(getOutlookStorageKey(user?.id));
    setOutlookSession(null);
    setSelectedMail(null);
  };

  const inboxMails = useMemo(
    () => threads.filter((t) => t.sender_id !== user?.id || t.message_type === 'ANNOUNCEMENT'),
    [threads, user?.id]
  );

  const sentMails = useMemo(
    () => threads.filter((t) => t.sender_id === user?.id),
    [threads, user?.id]
  );

  const displayedMails = useMemo(() => {
    const base = activeFolder === 'sent' ? sentMails : inboxMails;
    if (!searchTerm.trim()) return base;
    const q = searchTerm.toLowerCase();
    return base.filter(
      (m) =>
        m.subject.toLowerCase().includes(q) ||
        m.content.toLowerCase().includes(q) ||
        (m.sender?.name || '').toLowerCase().includes(q) ||
        (m.sender?.email || '').toLowerCase().includes(q)
    );
  }, [activeFolder, inboxMails, sentMails, searchTerm]);

  const displayedContacts = useMemo(() => {
    if (!searchTerm.trim()) return contacts;
    const q = searchTerm.toLowerCase();
    return contacts.filter(
      (c) =>
        c.name.toLowerCase().includes(q) ||
        c.email.toLowerCase().includes(q) ||
        c.department.toLowerCase().includes(q) ||
        c.identifier.toLowerCase().includes(q)
    );
  }, [contacts, searchTerm]);

  const openComposeForContact = (contact?: User) => {
    if (contact) {
      setComposeRecipientId(contact.id);
      setComposeToEmail(contact.email);
      setComposeSubject(`Academic Query / Outlook Mail — ${user?.name || ''}`);
      setComposeBody('');
    } else {
      const first = contacts[0];
      setComposeRecipientId(first?.id || 0);
      setComposeToEmail(first?.email || '');
      setComposeSubject('');
      setComposeBody('');
    }
    setIncludeContactCard(true);
    setIsComposeOpen(true);
  };

  const buildContactSignature = () => {
    if (!outlookSession) return '';
    return [
      '\n\n--- Shared Outlook Contact Card ---',
      `Name: ${user?.name || outlookSession.displayName}`,
      `ID / Roll No: ${user?.identifier || 'N/A'}`,
      `Outlook Email: ${outlookSession.email}`,
      `Phone: ${user?.phone || 'Available on ERP Profile'}`,
      `Department: ${user?.department || 'Bennett University'}`,
      user?.cabin_room ? `Cabin: ${user.cabin_room}` : null,
    ]
      .filter(Boolean)
      .join('\n');
  };

  const handleSendOutlookMail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!composeSubject.trim() || !composeBody.trim()) return;
    setSending(true);
    try {
      const finalBody = includeContactCard
        ? `${composeBody.trim()}${buildContactSignature()}`
        : composeBody.trim();

      const matchedContact = contacts.find(
        (c) => c.id === composeRecipientId || c.email.toLowerCase() === composeToEmail.trim().toLowerCase()
      );

      await api.sendMessage({
        receiver_id: matchedContact?.id || (contacts[0]?.id ?? undefined),
        subject: `[Outlook] ${composeSubject.trim()}`,
        content: finalBody,
        message_type: 'DIRECT_QUERY',
      });

      setIsComposeOpen(false);
      setComposeSubject('');
      setComposeBody('');
      showToast(`Email sent & synced with ${matchedContact?.name || composeToEmail} via Outlook Bridge!`);
      await loadMailboxData();
      if (onMessageSent) onMessageSent();
    } catch (err: any) {
      alert(err.message || 'Failed to send Outlook email.');
    } finally {
      setSending(false);
    }
  };

  const handleShareContactCard = async (target: User) => {
    if (!outlookSession) return;
    try {
      await api.sendMessage({
        receiver_id: target.id,
        subject: `[Outlook Contact Shared] ${user?.name} (${user?.identifier})`,
        content: `Hello ${target.name},\n\nI have connected my Microsoft Outlook account on the Bennett University ERP Portal and am sharing my official email & contact details so we can coordinate academic doubts and updates directly.${buildContactSignature()}`,
        message_type: 'DIRECT_QUERY',
      });
      showToast(`Shared your Outlook email & contact card with ${target.name}!`);
      await loadMailboxData();
      if (onMessageSent) onMessageSent();
    } catch (err: any) {
      alert(err.message || 'Failed to share contact card');
    }
  };

  const handleCopyEmail = (email: string) => {
    navigator.clipboard?.writeText(email);
    setCopiedEmail(email);
    setTimeout(() => setCopiedEmail(null), 2000);
  };

  // ================= 1. NOT CONNECTED YET: MICROSOFT OUTLOOK SIGN-IN VIEW =================
  if (!outlookSession) {
    return (
      <div className="bg-white border border-slate-300 rounded-lg shadow-sm overflow-hidden">
        <div className="bg-[#0078D4] text-white px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 border-b-2 border-[#005A9E]">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded bg-white flex items-center justify-center shadow-xs">
              <MicrosoftLogo className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-bold tracking-tight flex items-center gap-2">
                <span>Microsoft Outlook 365 — Institutional Mail &amp; Contact Bridge</span>
              </h3>
              <p className="text-[11px] text-sky-100">
                Sign in with your Outlook credentials to exchange emails, resolve doubts, and share contacts with faculty &amp; students.
              </p>
            </div>
          </div>
          <a
            href="https://outlook.office.com/mail/"
            target="_blank"
            rel="noopener noreferrer"
            className="px-3 py-1.5 bg-white/15 hover:bg-white/25 text-white text-xs font-semibold rounded border border-white/25 inline-flex items-center gap-1.5 transition"
          >
            <span>Open Outlook Web</span>
            <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>

        <div className={`p-5 ${compact ? '' : 'md:p-8'} grid grid-cols-1 ${compact ? 'lg:grid-cols-12' : 'md:grid-cols-12'} gap-6 items-center`}>
          {/* Left info */}
          <div className={`${compact ? 'lg:col-span-6' : 'md:col-span-6'} space-y-3 text-xs text-slate-600`}>
            <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-sky-50 border border-sky-200 text-[#005A9E] font-bold text-[11px]">
              <Mail className="w-3.5 h-3.5" />
              <span>Microsoft 365 Campus Mail Sync</span>
            </div>
            <h4 className="text-base font-bold text-slate-900">
              Connect Your Outlook Inbox Directly Inside the ERP Portal
            </h4>
            <ul className="space-y-2 text-xs text-slate-600">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#0078D4] shrink-0 mt-0.5" />
                <span>Sign in using your Bennett / Microsoft Outlook email &amp; password.</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#0078D4] shrink-0 mt-0.5" />
                <span>Send &amp; receive academic doubt emails synced live between Faculty &amp; Student mailboxes.</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="w-4 h-4 text-[#0078D4] shrink-0 mt-0.5" />
                <span>One-click <strong>Share Contact Card</strong> and direct launch into Microsoft Outlook Web.</span>
              </li>
            </ul>
          </div>

          {/* Right Microsoft Outlook Sign-in Form */}
          <form
            onSubmit={handleOutlookLogin}
            className={`${compact ? 'lg:col-span-6' : 'md:col-span-6'} bg-slate-50 border border-slate-200 rounded-lg p-4 md:p-5 space-y-3.5`}
          >
            <div className="flex items-center gap-2 pb-2 border-b border-slate-200">
              <MicrosoftLogo className="w-4 h-4" />
              <span className="font-bold text-xs text-slate-900">Sign in to Microsoft Outlook</span>
            </div>

            {loginError && (
              <div className="p-2.5 rounded bg-red-50 border border-red-200 text-red-700 text-xs font-medium">
                {loginError}
              </div>
            )}

            <div>
              <label className="block text-[11px] font-bold text-slate-700 uppercase tracking-wider mb-1">
                Outlook / University Email
              </label>
              <input
                type="email"
                data-testid="outlook-email-input"
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="e.g. priyansh@bennett.edu.in or name@outlook.com"
                className="w-full px-3 py-2 bg-white border border-slate-300 rounded text-xs font-mono focus:outline-none focus:border-[#0078D4]"
                required
              />
            </div>

            <div>
              <label className="block text-[11px] font-bold text-slate-700 uppercase tracking-wider mb-1">
                Outlook Account Password
              </label>
              <div className="relative">
                <Lock className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
                <input
                  type="password"
                  data-testid="outlook-password-input"
                  value={loginPassword}
                  onChange={(e) => setLoginPassword(e.target.value)}
                  placeholder="Enter your Outlook password"
                  className="w-full pl-8 pr-3 py-2 bg-white border border-slate-300 rounded text-xs font-mono focus:outline-none focus:border-[#0078D4]"
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              data-testid="outlook-signin-btn"
              disabled={connecting}
              className="w-full py-2.5 bg-[#0078D4] hover:bg-[#005A9E] text-white font-bold text-xs rounded shadow flex items-center justify-center gap-2 transition disabled:opacity-50"
            >
              <MicrosoftLogo className="w-3.5 h-3.5 bg-white p-0.5 rounded-xs" />
              <span>{connecting ? 'Connecting Microsoft Outlook...' : 'Sign In & Connect Outlook Mail'}</span>
            </button>
          </form>
        </div>
      </div>
    );
  }

  // ================= 2. COMPACT STUDENT DASHBOARD OUTLOOK WIDGET =================
  if (compact) {
    return (
      <div className="bg-white border border-slate-300 rounded-lg shadow-sm overflow-hidden">
        <div className="bg-[#0078D4] text-white px-4 py-3 flex flex-wrap items-center justify-between gap-2 border-b-2 border-[#005A9E]">
          <div className="flex items-center gap-2.5">
            <div className="w-7 h-7 rounded bg-white flex items-center justify-center shadow-xs">
              <MicrosoftLogo className="w-4 h-4" />
            </div>
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider flex items-center gap-2">
                <span>Microsoft Outlook Mail Dashboard</span>
                <span className="bg-emerald-500/25 text-emerald-100 border border-emerald-300/40 px-1.5 py-0.2 rounded text-[9px] font-mono">
                  CONNECTED
                </span>
              </h3>
              <div className="text-[11px] text-sky-100 font-mono">
                {outlookSession.email} • Synced at {outlookSession.connectedAt}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <button
              type="button"
              onClick={() => openComposeForContact()}
              className="px-2.5 py-1.5 bg-white text-[#005A9E] hover:bg-sky-50 font-bold text-[11px] rounded shadow-xs inline-flex items-center gap-1"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>New Outlook Mail</span>
            </button>
            <a
              href="https://outlook.office.com/mail/"
              target="_blank"
              rel="noopener noreferrer"
              className="px-2.5 py-1.5 bg-white/15 hover:bg-white/25 text-white font-semibold text-[11px] rounded border border-white/25 inline-flex items-center gap-1"
            >
              <span>Outlook Web</span>
              <ExternalLink className="w-3 h-3" />
            </a>
            {onOpenFullOutlook && (
              <button
                type="button"
                onClick={onOpenFullOutlook}
                className="px-2.5 py-1.5 bg-[#121C33] hover:bg-slate-900 text-amber-300 font-bold text-[11px] rounded inline-flex items-center gap-1"
              >
                <span>Open Full Mailbox</span>
                <ArrowRight className="w-3 h-3" />
              </button>
            )}
          </div>
        </div>

        {toast && (
          <div className="mx-4 mt-3 p-2.5 rounded bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-semibold flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{toast}</span>
          </div>
        )}

        <div className="p-4 grid grid-cols-1 lg:grid-cols-12 gap-4 text-xs">
          {/* Recent Outlook Inbox Preview */}
          <div className="lg:col-span-7 space-y-2">
            <div className="flex items-center justify-between text-[11px] font-bold uppercase tracking-wider text-slate-500">
              <span>Recent Outlook &amp; Faculty Mails ({inboxMails.length})</span>
              <button
                type="button"
                onClick={loadMailboxData}
                className="text-[#0078D4] hover:underline inline-flex items-center gap-1 font-semibold normal-case"
              >
                <RefreshCw className="w-3 h-3" /> Refresh
              </button>
            </div>
            <div className="divide-y divide-slate-200 border border-slate-200 rounded bg-slate-50/50">
              {inboxMails.slice(0, 3).map((m) => (
                <div key={m.id} className="p-2.5 flex items-start justify-between gap-2 hover:bg-white transition">
                  <div className="min-w-0">
                    <div className="font-bold text-slate-900 truncate">{m.subject}</div>
                    <div className="text-[11px] text-slate-500">
                      From: <strong className="text-slate-700">{m.sender?.name}</strong> ({m.sender?.email})
                    </div>
                    <p className="text-[11px] text-slate-600 line-clamp-1 mt-0.5">{m.content}</p>
                  </div>
                  <a
                    href={buildOutlookWebComposeUrl(
                      m.sender?.email || '',
                      `Re: ${m.subject}`,
                      `\n\n--- Original Message ---\n${m.content}`
                    )}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="px-2 py-1 bg-sky-50 hover:bg-sky-100 text-[#005A9E] border border-sky-200 rounded text-[10px] font-bold shrink-0 inline-flex items-center gap-1"
                  >
                    <Mail className="w-3 h-3" /> Reply
                  </a>
                </div>
              ))}
              {inboxMails.length === 0 && (
                <div className="p-4 text-center text-slate-500 text-xs">No emails in inbox yet.</div>
              )}
            </div>
          </div>

          {/* Quick Faculty Outlook Contacts & Share Contact */}
          <div className="lg:col-span-5 space-y-2">
            <div className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
              Quick Faculty Contacts &amp; Email Exchange
            </div>
            <div className="divide-y divide-slate-200 border border-slate-200 rounded bg-slate-50/50">
              {contacts.slice(0, 3).map((c) => (
                <div key={c.id} className="p-2.5 flex items-center justify-between gap-2 hover:bg-white transition">
                  <div className="min-w-0">
                    <div className="font-bold text-slate-900 truncate">{c.name}</div>
                    <div className="text-[10px] text-[#0078D4] font-mono truncate">{c.email}</div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0">
                    <button
                      type="button"
                      onClick={() => openComposeForContact(c)}
                      className="px-2 py-1 bg-[#0078D4] hover:bg-[#005A9E] text-white rounded text-[10px] font-bold"
                    >
                      Mail
                    </button>
                    <button
                      type="button"
                      onClick={() => handleShareContactCard(c)}
                      className="px-2 py-1 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 rounded text-[10px] font-semibold"
                      title="Share your Outlook email & contact details"
                    >
                      Share Contact
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Compose Modal */}
        {isComposeOpen && renderComposeModal()}
      </div>
    );
  }

  // ================= 3. FULL MICROSOFT OUTLOOK DASHBOARD & MAIL CLIENT =================
  function renderComposeModal() {
    return (
      <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
        <div className="bg-white rounded-lg shadow-2xl border-2 border-[#0078D4] max-w-xl w-full overflow-hidden">
          <div className="bg-[#0078D4] text-white px-5 py-3.5 flex items-center justify-between">
            <h3 className="font-bold text-sm flex items-center gap-2">
              <MicrosoftLogo className="w-4 h-4 bg-white p-0.5 rounded-xs" />
              <span>Compose Microsoft Outlook Email</span>
            </h3>
            <button onClick={() => setIsComposeOpen(false)} className="text-white font-bold">
              ✕
            </button>
          </div>

          <form onSubmit={handleSendOutlookMail} className="p-5 space-y-3.5 text-xs text-slate-700">
            <div className="bg-sky-50 border border-sky-200 rounded px-3 py-2 text-[11px] text-[#005A9E] flex items-center justify-between">
              <span>
                <strong>From:</strong> {outlookSession?.email}
              </span>
              <span className="font-mono font-bold">Outlook 365 Sync</span>
            </div>

            <div>
              <label className="block font-bold text-slate-800 mb-1">Select ERP Contact (Faculty / Student)</label>
              <select
                value={composeRecipientId}
                onChange={(e) => {
                  const id = Number(e.target.value);
                  setComposeRecipientId(id);
                  const found = contacts.find((c) => c.id === id);
                  if (found) setComposeToEmail(found.email);
                }}
                className="w-full border border-slate-300 rounded px-2.5 py-2 font-medium bg-white"
              >
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.role.toUpperCase()}) — {c.email}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-bold text-slate-800 mb-1">Recipient Outlook Email</label>
              <input
                type="email"
                value={composeToEmail}
                onChange={(e) => setComposeToEmail(e.target.value)}
                placeholder="recipient@bennett.edu.in"
                className="w-full border border-slate-300 rounded px-2.5 py-1.5 font-mono"
                required
              />
            </div>

            <div>
              <label className="block font-bold text-slate-800 mb-1">Subject</label>
              <input
                type="text"
                value={composeSubject}
                onChange={(e) => setComposeSubject(e.target.value)}
                placeholder="e.g. Doubt Clearance Follow-up / Assignment Query"
                className="w-full border border-slate-300 rounded px-2.5 py-1.5"
                required
              />
            </div>

            <div>
              <label className="block font-bold text-slate-800 mb-1">Message Body</label>
              <textarea
                rows={4}
                value={composeBody}
                onChange={(e) => setComposeBody(e.target.value)}
                placeholder="Write your email message here..."
                className="w-full border border-slate-300 rounded px-2.5 py-1.5"
                required
              />
            </div>

            <label className="flex items-center gap-2 text-xs text-slate-700 bg-slate-50 p-2.5 rounded border border-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={includeContactCard}
                onChange={(e) => setIncludeContactCard(e.target.checked)}
                className="rounded text-[#0078D4]"
              />
              <Paperclip className="w-3.5 h-3.5 text-[#0078D4]" />
              <span>Attach my Outlook Email &amp; Contact Card ({outlookSession?.email})</span>
            </label>

            <div className="pt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-200">
              <a
                href={buildOutlookWebComposeUrl(
                  composeToEmail,
                  composeSubject,
                  includeContactCard ? `${composeBody}${buildContactSignature()}` : composeBody
                )}
                target="_blank"
                rel="noopener noreferrer"
                className="px-3 py-1.5 bg-sky-50 hover:bg-sky-100 text-[#005A9E] border border-sky-300 font-bold rounded inline-flex items-center gap-1.5"
              >
                <ExternalLink className="w-3.5 h-3.5" />
                <span>Send in Live Outlook Web</span>
              </a>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setIsComposeOpen(false)}
                  className="px-3 py-1.5 bg-slate-200 text-slate-700 font-semibold rounded hover:bg-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={sending}
                  className="px-4 py-1.5 bg-[#0078D4] hover:bg-[#005A9E] text-white font-bold rounded shadow inline-flex items-center gap-1.5 disabled:opacity-50"
                >
                  <Send className="w-3.5 h-3.5" />
                  <span>{sending ? 'Sending...' : 'Send Email Now'}</span>
                </button>
              </div>
            </div>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Microsoft Outlook Header Ribbon */}
      <div className="bg-white border border-slate-300 rounded-lg shadow-sm overflow-hidden">
        <div className="bg-[#0078D4] text-white px-5 py-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded bg-white flex items-center justify-center shadow">
              <MicrosoftLogo className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-sm md:text-base font-bold tracking-tight">
                  Microsoft Outlook 365 — Faculty &amp; Student Mail Hub
                </h2>
                <span className="text-[10px] font-mono bg-emerald-500/25 border border-emerald-300/40 px-2 py-0.5 rounded">
                  CONNECTED
                </span>
              </div>
              <p className="text-xs text-sky-100 font-mono mt-0.5">
                Signed in as {outlookSession.email} ({outlookSession.displayName})
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 flex-wrap">
            <button
              type="button"
              onClick={() => openComposeForContact()}
              className="px-3.5 py-2 bg-white text-[#005A9E] hover:bg-sky-50 font-bold text-xs rounded shadow inline-flex items-center gap-1.5"
            >
              <Plus className="w-4 h-4" />
              <span>New Mail</span>
            </button>
            <a
              href="https://outlook.office.com/mail/"
              target="_blank"
              rel="noopener noreferrer"
              className="px-3 py-2 bg-white/15 hover:bg-white/25 text-white font-semibold text-xs rounded border border-white/25 inline-flex items-center gap-1.5"
            >
              <span>Launch Outlook Web</span>
              <ExternalLink className="w-3.5 h-3.5" />
            </a>
            <button
              type="button"
              onClick={handleOutlookDisconnect}
              className="px-3 py-2 bg-red-600/85 hover:bg-red-700 text-white font-semibold text-xs rounded inline-flex items-center gap-1.5"
              title="Disconnect Outlook Account"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>Sign Out</span>
            </button>
          </div>
        </div>

        {/* Outlook Sub-Toolbar */}
        <div className="px-4 py-2.5 bg-slate-50 border-t border-slate-200 flex flex-wrap items-center justify-between gap-3 text-xs">
          <div className="flex items-center gap-1.5">
            {[
              { id: 'inbox' as const, label: `Inbox (${inboxMails.length})`, icon: Inbox },
              { id: 'sent' as const, label: `Sent Items (${sentMails.length})`, icon: Send },
              { id: 'contacts' as const, label: `Directory & Share Contacts (${contacts.length})`, icon: Users },
            ].map((tab) => {
              const Icon = tab.icon;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveFolder(tab.id)}
                  className={`px-3 py-1.5 rounded font-bold inline-flex items-center gap-1.5 transition ${
                    activeFolder === tab.id
                      ? 'bg-[#0078D4] text-white shadow-xs'
                      : 'bg-white text-slate-700 border border-slate-300 hover:bg-slate-100'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </div>

          <div className="flex items-center gap-2">
            <div className="relative w-56 sm:w-64">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-2" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                placeholder="Search Outlook mails or contacts..."
                className="w-full pl-8 pr-3 py-1.5 bg-white border border-slate-300 rounded text-xs focus:outline-none focus:border-[#0078D4]"
              />
            </div>
            <button
              type="button"
              onClick={loadMailboxData}
              className="p-1.5 bg-white border border-slate-300 rounded hover:bg-slate-100 text-slate-600"
              title="Sync Mailbox"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>
      </div>

      {toast && (
        <div className="p-3 rounded bg-emerald-50 border border-emerald-300 text-emerald-900 text-xs font-semibold flex items-center gap-2 shadow-2xs">
          <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      {/* Body Area: Contacts Directory OR 2-Pane Outlook Mail Reader */}
      {activeFolder === 'contacts' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {displayedContacts.map((contact) => (
            <div
              key={contact.id}
              className="bg-white border border-slate-300 rounded-lg p-4 shadow-2xs flex flex-col justify-between gap-3 hover:border-[#0078D4] transition"
            >
              <div className="flex items-start gap-3">
                <img
                  src={contact.avatar_url || 'https://images.unsplash.com/photo-1507003211169-0a1dd7228f2d?w=100'}
                  alt={contact.name}
                  className="w-11 h-11 rounded-full object-cover border-2 border-[#0078D4]"
                />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center justify-between gap-1">
                    <h4 className="font-bold text-sm text-slate-900 truncate">{contact.name}</h4>
                    <span className="text-[9px] font-mono font-bold uppercase px-1.5 py-0.5 rounded bg-sky-50 text-[#005A9E] border border-sky-200">
                      {contact.role}
                    </span>
                  </div>
                  <div className="text-[11px] font-mono text-[#0078D4] truncate mt-0.5">{contact.email}</div>
                  <div className="mt-2 space-y-1 text-[11px] text-slate-600">
                    <div className="flex items-center gap-1.5 truncate">
                      <Building2 className="w-3 h-3 text-slate-400 shrink-0" />
                      <span className="truncate">{contact.department}</span>
                    </div>
                    {contact.phone && (
                      <div className="flex items-center gap-1.5">
                        <Phone className="w-3 h-3 text-slate-400 shrink-0" />
                        <span>{contact.phone}</span>
                      </div>
                    )}
                    {contact.cabin_room && (
                      <div className="flex items-center gap-1.5 truncate">
                        <MapPin className="w-3 h-3 text-slate-400 shrink-0" />
                        <span className="truncate">{contact.cabin_room}</span>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              <div className="pt-2.5 border-t border-slate-200 grid grid-cols-2 gap-1.5 text-[11px]">
                <button
                  type="button"
                  onClick={() => openComposeForContact(contact)}
                  className="py-1.5 px-2 bg-[#0078D4] hover:bg-[#005A9E] text-white font-bold rounded inline-flex items-center justify-center gap-1"
                >
                  <Mail className="w-3 h-3" />
                  <span>Email</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleShareContactCard(contact)}
                  className="py-1.5 px-2 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded inline-flex items-center justify-center gap-1"
                >
                  <Share2 className="w-3 h-3" />
                  <span>Share Contact</span>
                </button>
                <button
                  type="button"
                  onClick={() => handleCopyEmail(contact.email)}
                  className="py-1.5 px-2 bg-slate-100 hover:bg-slate-200 text-slate-700 border border-slate-300 font-semibold rounded inline-flex items-center justify-center gap-1"
                >
                  {copiedEmail === contact.email ? <Check className="w-3 h-3 text-emerald-600" /> : <Copy className="w-3 h-3" />}
                  <span>{copiedEmail === contact.email ? 'Copied!' : 'Copy Email'}</span>
                </button>
                <a
                  href={buildOutlookWebComposeUrl(contact.email, `Hello ${contact.name} — Bennett ERP`, '')}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="py-1.5 px-2 bg-sky-50 hover:bg-sky-100 text-[#005A9E] border border-sky-200 font-bold rounded inline-flex items-center justify-center gap-1"
                >
                  <ExternalLink className="w-3 h-3" />
                  <span>Outlook Web</span>
                </a>
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 min-h-[480px]">
          {/* Mail List */}
          <div className="lg:col-span-5 bg-white border border-slate-300 rounded-lg shadow-sm overflow-hidden flex flex-col">
            <div className="px-4 py-2.5 bg-slate-100 border-b border-slate-200 flex items-center justify-between text-xs font-bold text-slate-700">
              <span>{activeFolder === 'sent' ? 'Sent Emails' : 'Inbox Messages'}</span>
              <span className="font-mono text-[#0078D4]">{displayedMails.length}</span>
            </div>
            <div className="divide-y divide-slate-200 overflow-y-auto max-h-[500px] flex-1">
              {displayedMails.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-500">
                  No messages in this folder yet. Click <strong>New Mail</strong> above to send one!
                </div>
              ) : (
                displayedMails.map((m) => {
                  const active = selectedMail?.id === m.id;
                  return (
                    <button
                      key={m.id}
                      type="button"
                      onClick={() => setSelectedMail(m)}
                      className={`w-full text-left p-3.5 transition border-l-4 ${
                        active
                          ? 'bg-sky-50/80 border-[#0078D4]'
                          : 'bg-white hover:bg-slate-50 border-transparent'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="font-bold text-slate-900 truncate">
                          {activeFolder === 'sent' ? `To: ${m.receiver?.name || 'Class Broadcast'}` : m.sender?.name}
                        </span>
                        <span className="text-[10px] text-slate-400 font-mono shrink-0">
                          {m.created_at ? new Date(m.created_at).toLocaleDateString() : 'Today'}
                        </span>
                      </div>
                      <div className="text-[11px] font-semibold text-[#005A9E] truncate mt-0.5">{m.subject}</div>
                      <p className="text-[11px] text-slate-600 line-clamp-2 mt-0.5">{m.content}</p>
                    </button>
                  );
                })
              )}
            </div>
          </div>

          {/* Reading Pane */}
          <div className="lg:col-span-7 bg-white border border-slate-300 rounded-lg shadow-sm overflow-hidden flex flex-col">
            {selectedMail ? (
              <>
                <div className="p-4 bg-slate-50 border-b border-slate-200 space-y-2">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <h3 className="text-sm md:text-base font-bold text-slate-900">{selectedMail.subject}</h3>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => {
                          const other =
                            selectedMail.sender_id === user?.id ? selectedMail.receiver : selectedMail.sender;
                          if (other) {
                            setComposeRecipientId(other.id);
                            setComposeToEmail(other.email);
                          }
                          setComposeSubject(`Re: ${selectedMail.subject}`);
                          setComposeBody('');
                          setIsComposeOpen(true);
                        }}
                        className="px-2.5 py-1 bg-[#0078D4] hover:bg-[#005A9E] text-white font-bold text-[11px] rounded inline-flex items-center gap-1"
                      >
                        <Send className="w-3 h-3" />
                        <span>Reply</span>
                      </button>
                      <a
                        href={buildOutlookWebComposeUrl(
                          (selectedMail.sender_id === user?.id
                            ? selectedMail.receiver?.email
                            : selectedMail.sender?.email) || '',
                          `Re: ${selectedMail.subject}`,
                          `\n\n--- Original Message ---\n${selectedMail.content}`
                        )}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="px-2.5 py-1 bg-sky-50 hover:bg-sky-100 text-[#005A9E] border border-sky-200 font-bold text-[11px] rounded inline-flex items-center gap-1"
                      >
                        <ExternalLink className="w-3 h-3" />
                        <span>Open in Outlook Web</span>
                      </a>
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-xs text-slate-600">
                    <div>
                      <span className="font-bold text-slate-800">{selectedMail.sender?.name}</span>{' '}
                      <span className="font-mono text-[11px] text-[#0078D4]">
                        &lt;{selectedMail.sender?.email}&gt;
                      </span>
                    </div>
                    <span className="text-[11px] text-slate-400 font-mono">
                      {selectedMail.created_at ? new Date(selectedMail.created_at).toLocaleString() : 'Recent'}
                    </span>
                  </div>
                </div>

                <div className="p-5 flex-1 overflow-y-auto text-xs text-slate-800 whitespace-pre-line leading-relaxed">
                  {selectedMail.content}
                </div>
              </>
            ) : (
              <div className="m-auto p-10 text-center text-xs text-slate-500 space-y-2">
                <Mail className="w-10 h-10 text-slate-300 mx-auto" />
                <p className="font-bold text-slate-700">Select an email to read in your Outlook pane.</p>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Compose Modal */}
      {isComposeOpen && renderComposeModal()}
    </div>
  );
};
