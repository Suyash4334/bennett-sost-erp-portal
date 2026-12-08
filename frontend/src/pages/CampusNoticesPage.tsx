import React, { useState, useEffect } from 'react';
import { Notice } from '../types';
import { useAuth } from '../context/AuthContext';
import { api } from '../services/api';
import {
  Bell,
  Pin,
  Calendar,
  PlusCircle,
  Trash2,
  CheckCircle2,
  Search,
} from 'lucide-react';

export const CampusNoticesPage: React.FC = () => {
  const { user, role } = useAuth();
  const [notices, setNotices] = useState<Notice[]>([]);
  const [loading, setLoading] = useState(true);
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');

  // Create Notice Modal (Admin & Faculty)
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState<'ACADEMIC' | 'EXAM' | 'FACULTY' | 'URGENT'>('ACADEMIC');
  const [content, setContent] = useState('');
  const [isPinned, setIsPinned] = useState(false);
  const [publishing, setPublishing] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const loadNotices = async () => {
    try {
      setLoading(true);
      const data = await api.getNotices();
      setNotices(data);
    } catch (err) {
      console.error('Failed to load notices:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadNotices();
  }, []);

  const handlePublishNotice = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim() || !content.trim()) return;
    setPublishing(true);
    try {
      await api.createNotice({
        title: title.trim(),
        category,
        content: content.trim(),
        is_pinned: role === 'admin' ? isPinned : false,
      });
      setIsModalOpen(false);
      setTitle('');
      setContent('');
      setIsPinned(false);
      setToastMsg('Official circular published to the Campus Notice Board.');
      setTimeout(() => setToastMsg(null), 4000);
      await loadNotices();
    } catch (err: any) {
      alert(err.message || 'Failed to publish notice');
    } finally {
      setPublishing(false);
    }
  };

  const handleDeleteNotice = async (n: Notice) => {
    if (!confirm(`Delete circular "${n.title}"?`)) return;
    try {
      await api.deleteNotice(n.id);
      setToastMsg(`Circular "${n.title}" removed.`);
      setTimeout(() => setToastMsg(null), 3500);
      await loadNotices();
    } catch (err: any) {
      alert(err.message || 'Failed to delete notice');
    }
  };

  const filteredNotices = notices.filter((n) => {
    const matchesCat = categoryFilter === 'ALL' || n.category === categoryFilter;
    const matchesSearch =
      searchQuery === '' ||
      n.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      n.content.toLowerCase().includes(searchQuery.toLowerCase()) ||
      n.posted_by.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesCat && matchesSearch;
  });

  return (
    <div className="space-y-6">
      {/* Banner */}
      <div className="bg-white border border-slate-300 rounded shadow-sm overflow-hidden">
        <div className="bg-[#1B2A4A] text-white p-4 md:p-5 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 border-b-2 border-[#C59B27]">
          <div className="flex items-center gap-3">
            <Bell className="w-8 h-8 text-[#C59B27]" />
            <div>
              <h2 className="text-base md:text-lg font-bold tracking-tight">
                Official Campus Notices, Circulars & Academic Orders
              </h2>
              <p className="text-xs text-slate-300">
                Official announcements from Office of the Dean (Academics) & Department Chairs
              </p>
            </div>
          </div>

          {(role === 'admin' || role === 'faculty') && (
            <button
              onClick={() => setIsModalOpen(true)}
              data-testid="publish-notice-btn"
              className="px-4 py-2 bg-[#6B1D2F] hover:bg-[#4F1220] text-white font-bold text-xs rounded shadow flex items-center gap-1.5 border border-red-800 shrink-0"
            >
              <PlusCircle className="w-4 h-4 text-[#C59B27]" />
              <span>Publish Official Circular</span>
            </button>
          )}
        </div>

        {/* Filter bar */}
        <div className="p-4 bg-slate-50 border-t border-slate-200 grid grid-cols-1 sm:grid-cols-12 gap-3">
          <div className="sm:col-span-8 relative">
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search circulars by subject, keyword, or authority..."
              className="w-full pl-9 pr-3 py-2 bg-white border border-slate-300 rounded text-xs focus:ring-1 focus:ring-[#1B2A4A] focus:outline-hidden"
            />
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          </div>

          <div className="sm:col-span-4">
            <select
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
              className="w-full bg-white border border-slate-300 rounded px-3 py-2 text-xs focus:ring-1 focus:ring-[#1B2A4A] focus:outline-hidden font-semibold"
            >
              <option value="ALL">All Categories</option>
              <option value="ACADEMIC">Academic Directives</option>
              <option value="EXAM">Examination & Reviews</option>
              <option value="FACULTY">Faculty Guidelines</option>
              <option value="URGENT">Urgent Alerts</option>
            </select>
          </div>
        </div>
      </div>

      {toastMsg && (
        <div className="p-3 bg-emerald-50 border border-emerald-300 text-emerald-900 rounded text-xs font-semibold flex items-center justify-between">
          <span className="flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
            {toastMsg}
          </span>
          <button onClick={() => setToastMsg(null)}>✕</button>
        </div>
      )}

      {/* Notices List */}
      {loading ? (
        <div className="p-12 text-center text-xs text-slate-500">Loading circulars...</div>
      ) : filteredNotices.length === 0 ? (
        <div className="p-12 text-center text-xs text-slate-500 bg-white border rounded">
          No notices found matching the selected filters.
        </div>
      ) : (
        <div className="space-y-4">
          {filteredNotices.map((n) => {
            const canDelete = role === 'admin' || (role === 'faculty' && n.author_id === user?.id);
            return (
              <div
                key={n.id}
                className={`bg-white border rounded-lg shadow-2xs overflow-hidden transition-all hover:shadow-md ${
                  n.is_pinned ? 'border-[#C59B27] ring-1 ring-[#C59B27]/40' : 'border-slate-300'
                }`}
              >
                {/* Header */}
                <div className="bg-slate-50 px-4 py-2.5 border-b border-slate-200 flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    {n.is_pinned && (
                      <span className="flex items-center gap-1 bg-amber-100 text-amber-900 border border-amber-300 text-[10px] font-bold px-1.5 py-0.2 rounded">
                        <Pin className="w-3 h-3 text-[#C59B27]" /> PINNED
                      </span>
                    )}
                    <span className="bg-red-50 text-[#6B1D2F] border border-red-200 text-[10px] font-bold px-2 py-0.2 rounded uppercase font-mono">
                      {n.category}
                    </span>
                  </div>

                  <div className="flex items-center gap-3 text-[11px] text-slate-500 font-mono">
                    <span className="flex items-center gap-1">
                      <Calendar className="w-3.5 h-3.5 text-slate-400" />
                      <span>{n.date}</span>
                    </span>
                    {canDelete && (
                      <button
                        onClick={() => handleDeleteNotice(n)}
                        className="text-red-600 hover:text-red-800 p-1"
                        title="Delete Circular"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    )}
                  </div>
                </div>

                {/* Body */}
                <div className="p-5 space-y-2.5">
                  <h3 className="text-sm font-bold text-slate-900 leading-snug">{n.title}</h3>
                  <p className="text-xs text-slate-700 leading-relaxed bg-slate-50/70 p-3 rounded border border-slate-100 whitespace-pre-line">
                    {n.content}
                  </p>
                  <div className="pt-2 text-[11px] text-slate-500 flex items-center justify-between border-t border-slate-100">
                    <span className="font-semibold text-slate-700">Issued by: {n.posted_by}</span>
                    <span className="text-[10px] text-slate-400">Authenticated via ERP Registry</span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Publish Notice Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-2xl border-2 border-[#C59B27] max-w-lg w-full overflow-hidden">
            <div className="bg-[#1B2A4A] text-white px-5 py-3.5 flex items-center justify-between border-b-2 border-[#C59B27]">
              <h3 className="font-bold text-sm">Publish Official Campus Circular</h3>
              <button onClick={() => setIsModalOpen(false)} className="text-slate-300 hover:text-white font-bold">
                ✕
              </button>
            </div>

            <form onSubmit={handlePublishNotice} className="p-5 space-y-3.5 text-xs text-slate-700">
              <div>
                <label className="block font-bold text-slate-800 mb-1">Circular Title / Subject *</label>
                <input
                  type="text"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. End-Semester Project Viva Schedule & PDF Report Submission"
                  className="w-full border border-slate-300 rounded px-2.5 py-2"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-slate-800 mb-1">Category</label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value as any)}
                  className="w-full border border-slate-300 rounded px-2.5 py-2 font-semibold bg-slate-50"
                >
                  <option value="ACADEMIC">Academic Directives</option>
                  <option value="EXAM">Examination & Reviews</option>
                  <option value="FACULTY">Faculty Guidelines</option>
                  <option value="URGENT">Urgent Alert</option>
                </select>
              </div>

              <div>
                <label className="block font-bold text-slate-800 mb-1">Official Notice Content *</label>
                <textarea
                  rows={4}
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Enter the full directive text..."
                  className="w-full border border-slate-300 rounded px-2.5 py-2"
                  required
                />
              </div>

              {role === 'admin' && (
                <label className="flex items-center gap-2 cursor-pointer font-semibold text-slate-800">
                  <input
                    type="checkbox"
                    checked={isPinned}
                    onChange={(e) => setIsPinned(e.target.checked)}
                    className="rounded text-[#1B2A4A]"
                  />
                  <span>Pin circular to the top of the Campus Notice Board</span>
                </label>
              )}

              <div className="pt-3 flex justify-end gap-2 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-3.5 py-1.5 bg-slate-200 text-slate-700 font-semibold rounded hover:bg-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={publishing}
                  className="px-4 py-1.5 bg-[#6B1D2F] text-white font-bold rounded shadow hover:bg-[#4F1220] transition disabled:opacity-50"
                >
                  {publishing ? 'Publishing...' : 'Publish Circular'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
