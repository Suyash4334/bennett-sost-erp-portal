import React, { useState, useEffect } from 'react';
import { Course, User } from '../types';
import { api } from '../services/api';
import { YearBatchFilterBar } from '../components/YearBatchFilterBar';
import {
  GraduationCap,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
} from 'lucide-react';

const YEAR_LABELS: Record<number, string> = {
  1: '1st Year (2026)',
  2: '2nd Year (2025)',
  3: '3rd Year (2024)',
  4: '4th Year (2023)',
};

export const StudentRosterPage: React.FC = () => {
  const [students, setStudents] = useState<User[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedDept, setSelectedDept] = useState('All Departments');
  const [selectedYear, setSelectedYear] = useState<number | null>(null);
  const [selectedBatch, setSelectedBatch] = useState<string>('');
  const [selectedCourseId, setSelectedCourseId] = useState<number | null>(null);
  const [sortBy, setSortBy] = useState<string>('identifier');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');
  const [page, setPage] = useState<number>(1);
  const [pageSize, setPageSize] = useState<number>(25);

  useEffect(() => {
    api.getAttendanceCourses().then(setCourses).catch(() => {});
  }, []);

  const loadStudents = async () => {
    try {
      setLoading(true);
      const data = await api.getStudentList(selectedDept, searchQuery, {
        year: selectedYear,
        batch: selectedBatch || undefined,
        course_id: selectedCourseId,
        sort_by: sortBy,
        order: sortOrder,
      });
      setStudents(data);
      setPage(1);
    } catch (err) {
      console.error('Failed to load students:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const timer = setTimeout(() => {
      loadStudents();
    }, 120);
    return () => clearTimeout(timer);
  }, [selectedDept, searchQuery, selectedYear, selectedBatch, selectedCourseId, sortBy, sortOrder]);

  const toggleColumnSort = (col: string) => {
    if (sortBy === col) {
      setSortOrder((prev) => (prev === 'asc' ? 'desc' : 'asc'));
    } else {
      setSortBy(col);
      setSortOrder(col === 'cgpa' ? 'desc' : 'asc');
    }
  };

  const totalPages = pageSize === 0 ? 1 : Math.max(1, Math.ceil(students.length / pageSize));
  const paginatedStudents =
    pageSize === 0 ? students : students.slice((page - 1) * pageSize, page * pageSize);

  return (
    <div className="space-y-5">
      {/* Header Banner */}
      <div className="bg-white border border-slate-300 rounded shadow-sm overflow-hidden">
        <div className="bg-[#1B2A4A] text-white p-4 md:p-5 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 border-b-2 border-[#C59B27]">
          <div className="flex items-center gap-3">
            <GraduationCap className="w-8 h-8 text-[#C59B27]" />
            <div>
              <h2 className="text-base md:text-lg font-bold tracking-tight">
                SOST Student Enrollment &amp; Batch Roster
              </h2>
              <p className="text-xs text-slate-300">
                School of Science &amp; Technology — 4 Academic Years • 40 Batches (Y1-B01 to Y4-B10) • Filter &amp; sort in one click
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <div className="text-xs bg-black/30 border border-white/15 px-3 py-1.5 rounded text-amber-200 font-mono font-bold">
              {students.length} Students Matching
            </div>
          </div>
        </div>

        {/* Reusable Year & Batch Filter + Sort Bar */}
        <div className="p-3.5 bg-white">
          <YearBatchFilterBar
            selectedYear={selectedYear}
            onYearChange={(yr) => {
              setSelectedYear(yr);
              setSelectedCourseId(null);
            }}
            selectedBatch={selectedBatch}
            onBatchChange={setSelectedBatch}
            courses={courses}
            selectedCourseId={selectedCourseId}
            onCourseChange={setSelectedCourseId}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            searchPlaceholder="Search by roll number (e.g. 26CS1001), student name, email, or batch..."
            sortBy={sortBy}
            onSortByChange={setSortBy}
            sortOrder={sortOrder}
            onSortOrderChange={setSortOrder}
            sortOptions={[
              { value: 'identifier', label: 'Roll Number' },
              { value: 'name', label: 'Student Name' },
              { value: 'batch', label: 'Batch Code' },
              { value: 'year', label: 'Academic Year' },
              { value: 'cgpa', label: 'CGPA Standing' },
            ]}
            resultCount={students.length}
            resultLabel="Students"
            extraRightSlot={
              <select
                value={selectedDept}
                onChange={(e) => setSelectedDept(e.target.value)}
                className="bg-white border border-slate-300 rounded px-2.5 py-1.5 text-xs focus:ring-1 focus:ring-[#1B2A4A] focus:outline-none font-semibold text-slate-800"
              >
                <option value="All Departments">All SOST Tracks</option>
                <option value="CSE Core">CSE Core</option>
                <option value="AI & ML">AI &amp; ML</option>
                <option value="Cyber Security">Cyber Security</option>
                <option value="Data Science">Data Science</option>
                <option value="Cloud Computing">Cloud Computing</option>
              </select>
            }
          />
        </div>
      </div>

      {/* Roster Table */}
      <div className="bg-white border border-slate-300 rounded shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-12 text-center text-xs text-slate-500">Loading student roster...</div>
        ) : students.length === 0 ? (
          <div className="p-12 text-center text-xs text-slate-500">
            No student records found matching the selected Year, Batch, or search criteria.
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="bg-[#121C33] text-white text-[11px] font-semibold uppercase tracking-wider">
                    <th
                      className="py-2.5 px-3 cursor-pointer hover:text-amber-300 select-none"
                      onClick={() => toggleColumnSort('identifier')}
                    >
                      <span className="inline-flex items-center gap-1">
                        Roll Number <ArrowUpDown className="w-3 h-3 opacity-75" />
                      </span>
                    </th>
                    <th
                      className="py-2.5 px-3 cursor-pointer hover:text-amber-300 select-none"
                      onClick={() => toggleColumnSort('name')}
                    >
                      <span className="inline-flex items-center gap-1">
                        Student Name <ArrowUpDown className="w-3 h-3 opacity-75" />
                      </span>
                    </th>
                    <th
                      className="py-2.5 px-3 cursor-pointer hover:text-amber-300 select-none"
                      onClick={() => toggleColumnSort('year')}
                    >
                      <span className="inline-flex items-center gap-1">
                        Year &amp; Batch <ArrowUpDown className="w-3 h-3 opacity-75" />
                      </span>
                    </th>
                    <th className="py-2.5 px-3">SOST Track</th>
                    <th
                      className="py-2.5 px-3 cursor-pointer hover:text-amber-300 select-none"
                      onClick={() => toggleColumnSort('cgpa')}
                    >
                      <span className="inline-flex items-center gap-1">
                        CGPA <ArrowUpDown className="w-3 h-3 opacity-75" />
                      </span>
                    </th>
                    <th className="py-2.5 px-3 text-right">Institutional Email</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200">
                  {paginatedStudents.map((stu) => (
                    <tr key={stu.id} className="hover:bg-slate-50 transition-colors">
                      <td className="py-2.5 px-3 font-mono font-bold text-[#6B1D2F] whitespace-nowrap">
                        {stu.identifier}
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-2">
                          <img
                            src={stu.avatar_url || 'https://images.unsplash.com/photo-1534528741775-53994a69daeb?w=100'}
                            alt={stu.name}
                            className="w-7 h-7 rounded-full object-cover border border-slate-300 shrink-0"
                          />
                          <div>
                            <div className="font-bold text-slate-900">{stu.name}</div>
                            <div className="text-[10px] text-slate-500">Sem {stu.semester || '—'}</div>
                          </div>
                        </div>
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        <div className="flex items-center gap-1.5">
                          <span className="px-2 py-0.5 bg-[#1B2A4A] text-white rounded text-[10px] font-bold">
                            {stu.academic_year ? YEAR_LABELS[stu.academic_year] || `Year ${stu.academic_year}` : stu.designation}
                          </span>
                          {stu.batch && (
                            <span className="px-2 py-0.5 bg-amber-100 text-amber-900 border border-amber-300 rounded font-mono text-[10px] font-extrabold">
                              {stu.batch}
                            </span>
                          )}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 font-medium text-slate-800">
                        {stu.department}
                      </td>
                      <td className="py-2.5 px-3 whitespace-nowrap">
                        <span className="font-mono font-bold text-emerald-700 bg-emerald-50 px-2 py-0.5 rounded border border-emerald-200">
                          {stu.cgpa_or_experience}
                        </span>
                      </td>
                      <td className="py-2.5 px-3 text-right font-mono text-[11px] text-slate-500">
                        {stu.email}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {/* Pagination Footer */}
            <div className="px-4 py-3 bg-slate-50 border-t border-slate-200 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs">
              <div className="flex items-center gap-2 text-slate-600">
                <span>
                  Showing{' '}
                  <strong>
                    {pageSize === 0 ? 1 : (page - 1) * pageSize + 1}–
                    {pageSize === 0 ? students.length : Math.min(page * pageSize, students.length)}
                  </strong>{' '}
                  of <strong>{students.length}</strong> students
                </span>
                <select
                  value={pageSize}
                  onChange={(e) => {
                    setPageSize(Number(e.target.value));
                    setPage(1);
                  }}
                  className="bg-white border border-slate-300 rounded px-2 py-1 text-xs font-semibold"
                >
                  <option value={25}>25 / page</option>
                  <option value={50}>50 / page</option>
                  <option value={100}>100 / page</option>
                  <option value={0}>Show All ({students.length})</option>
                </select>
              </div>

              {pageSize !== 0 && totalPages > 1 && (
                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    onClick={() => setPage((p) => Math.max(1, p - 1))}
                    disabled={page === 1}
                    className="px-2.5 py-1 bg-white border border-slate-300 rounded font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-40 inline-flex items-center gap-1"
                  >
                    <ChevronLeft className="w-3.5 h-3.5" /> Prev
                  </button>
                  <span className="px-2 font-mono font-bold text-slate-700">
                    Page {page} / {totalPages}
                  </span>
                  <button
                    type="button"
                    onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                    disabled={page === totalPages}
                    className="px-2.5 py-1 bg-white border border-slate-300 rounded font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-40 inline-flex items-center gap-1"
                  >
                    Next <ChevronRight className="w-3.5 h-3.5" />
                  </button>
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
};
