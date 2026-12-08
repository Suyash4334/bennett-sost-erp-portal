import React, { useState, useEffect, useRef } from 'react';
import { useAuth } from '../context/AuthContext';
import {
  Assignment,
  AssignmentRosterOverview,
  Course,
  Submission,
} from '../types';
import { api } from '../services/api';
import { YearBatchFilterBar } from '../components/YearBatchFilterBar';
import {
  FileCheck,
  Calendar,
  Clock,
  PlusCircle,
  Upload,
  CheckCircle2,
  AlertCircle,
  FileText,
  Download,
  Award,
  Eye,
  Filter,
  Search,
  Trash2,
  Edit3,
  Users,
  X,
  RefreshCw,
  ShieldCheck,
  History,
  FileUp,
  AlertTriangle,
} from 'lucide-react';

function formatBytes(bytes?: number | null): string {
  if (!bytes || bytes <= 0) return 'PDF Document';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function getDeadlineMeta(dueStr: string) {
  const normalized = (dueStr || '').replace('T', ' ').trim();
  const parsed = new Date(normalized.includes(' ') ? normalized.replace(' ', 'T') : `${normalized}T23:59:00`);
  if (isNaN(parsed.getTime())) {
    return { label: dueStr, isOverdue: false, isUrgent: false };
  }
  const diffMs = parsed.getTime() - Date.now();
  const hours = diffMs / (1000 * 3600);
  if (diffMs < 0) {
    return { label: 'Deadline Passed', isOverdue: true, isUrgent: false };
  }
  if (hours <= 24) {
    return { label: `${Math.max(1, Math.floor(hours))}h remaining`, isOverdue: false, isUrgent: true };
  }
  const days = Math.floor(hours / 24);
  return { label: `${days}d remaining`, isOverdue: false, isUrgent: hours <= 72 };
}

function getAllowedExtensionsForFormats(allowedFormats?: string): { exts: string[] | null; acceptAttr: string; label: string } {
  const raw = (allowedFormats || 'PDF').trim().toUpperCase();
  if (!raw || raw === 'ANY' || raw === 'ALL' || raw === '*') {
    return { exts: null, acceptAttr: '*/*', label: 'Any File Format (PDF, DOCX, ZIP, PPTX, Images, Code)' };
  }
  const tokens = raw.split(/[,;/| ]+/).map((t) => t.trim().replace(/^\./, '')).filter(Boolean);
  if (tokens.includes('ANY') || tokens.includes('ALL') || tokens.includes('*')) {
    return { exts: null, acceptAttr: '*/*', label: 'Any File Format' };
  }
  const map: Record<string, string[]> = {
    PDF: ['.pdf'],
    DOC: ['.doc', '.docx', '.odt', '.rtf'],
    DOCX: ['.doc', '.docx', '.odt', '.rtf'],
    PPT: ['.ppt', '.pptx', '.odp'],
    PPTX: ['.ppt', '.pptx', '.odp'],
    ZIP: ['.zip', '.rar', '.7z', '.tar', '.gz'],
    IMAGES: ['.png', '.jpg', '.jpeg', '.webp', '.gif'],
    IMAGE: ['.png', '.jpg', '.jpeg', '.webp', '.gif'],
    XLS: ['.xls', '.xlsx', '.csv'],
    XLSX: ['.xls', '.xlsx', '.csv'],
    CSV: ['.csv'],
    CODE: ['.py', '.cpp', '.c', '.java', '.ts', '.js', '.ipynb', '.sql', '.txt', '.md', '.json', '.v', '.sv'],
    TXT: ['.txt', '.md'],
  };
  const set = new Set<string>();
  tokens.forEach((tok) => {
    if (map[tok]) {
      map[tok].forEach((e) => set.add(e));
    } else {
      set.add(`.${tok.toLowerCase()}`);
    }
  });
  const exts = Array.from(set);
  return {
    exts,
    acceptAttr: exts.join(','),
    label: tokens.join(', '),
  };
}

export const SubmissionsPage: React.FC = () => {
  const { user, role } = useAuth();
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [courses, setCourses] = useState<Course[]>([]);
  const [loading, setLoading] = useState(true);

  // Filters
  const [yearFilter, setYearFilter] = useState<string>('ALL');
  const [selectedYearNum, setSelectedYearNum] = useState<number | null>(null);
  const [batchFilter, setBatchFilter] = useState<string>('');
  const [sectionFilter, setSectionFilter] = useState<string>('ALL');
  const [courseFilter, setCourseFilter] = useState<number>(0);
  const [statusFilter, setStatusFilter] = useState<string>('ALL');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [assignSortBy, setAssignSortBy] = useState<string>('due_date');
  const [assignSortOrder, setAssignSortOrder] = useState<'asc' | 'desc'>('asc');

  // Review Modal Batch Filter & Sort
  const [reviewBatch, setReviewBatch] = useState<string>('');
  const [reviewSearch, setReviewSearch] = useState<string>('');
  const [reviewSortBy, setReviewSortBy] = useState<string>('identifier');
  const [reviewSortOrder, setReviewSortOrder] = useState<'asc' | 'desc'>('asc');

  // Toast feedback
  const [toast, setToast] = useState<{ type: 'success' | 'error'; message: string } | null>(null);
  const showToast = (message: string, type: 'success' | 'error' = 'success') => {
    setToast({ type, message });
    setTimeout(() => setToast(null), 4500);
  };

  // Faculty Create / Edit Assignment Modal
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const [editingAssignment, setEditingAssignment] = useState<Assignment | null>(null);
  const [formCourseId, setFormCourseId] = useState<number>(0);
  const [formAcademicYear, setFormAcademicYear] = useState<string>('3rd Year');
  const [formTargetSection, setFormTargetSection] = useState<string>('Sec-A');
  const [formStudentGroup, setFormStudentGroup] = useState<string>('All Students');
  const [formAllowedFormats, setFormAllowedFormats] = useState<string[]>(['PDF', 'DOCX', 'ZIP']);
  const [formAllowMultipleFiles, setFormAllowMultipleFiles] = useState<boolean>(false);
  const [formMaxFiles, setFormMaxFiles] = useState<number>(3);
  const [formTitle, setFormTitle] = useState('');
  const [formDesc, setFormDesc] = useState('');
  const [formInstructions, setFormInstructions] = useState('');
  const [formDueDate, setFormDueDate] = useState('');
  const [formMarks, setFormMarks] = useState(50);
  const [formAllowResubmit, setFormAllowResubmit] = useState(true);
  const [formMaxSizeMb, setFormMaxSizeMb] = useState(15);
  const [formReferenceFile, setFormReferenceFile] = useState<File | null>(null);
  const [savingAssignment, setSavingAssignment] = useState(false);

  // Faculty Submissions & Roster Review Modal
  const [selectedAssignmentForReview, setSelectedAssignmentForReview] = useState<Assignment | null>(null);
  const [rosterOverview, setRosterOverview] = useState<AssignmentRosterOverview | null>(null);
  const [submissionsList, setSubmissionsList] = useState<Submission[]>([]);
  const [reviewTab, setReviewTab] = useState<'SUBMITTED' | 'MISSING'>('SUBMITTED');
  const [loadingSubmissions, setLoadingSubmissions] = useState(false);

  // Faculty Evaluation Modal
  const [selectedSubForGrade, setSelectedSubForGrade] = useState<Submission | null>(null);
  const [gradeMarks, setGradeMarks] = useState<number>(0);
  const [gradeStatus, setGradeStatus] = useState<string>('GRADED');
  const [gradeFeedback, setGradeFeedback] = useState<string>('');
  const [grading, setGrading] = useState(false);

  // Student Upload Files Modal
  const [selectedAssignmentForSubmit, setSelectedAssignmentForSubmit] = useState<Assignment | null>(null);
  const [selectedPdfFile, setSelectedPdfFile] = useState<File | null>(null);
  const [selectedFilesList, setSelectedFilesList] = useState<File[]>([]);
  const [localPdfPreviewUrl, setLocalPdfPreviewUrl] = useState<string | null>(null);
  const [fileValidationError, setFileValidationError] = useState<string | null>(null);
  const [isDraggingFile, setIsDraggingFile] = useState(false);
  const [submitText, setSubmitText] = useState('');
  const [submittingWork, setSubmittingWork] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  // Embedded Protected PDF Viewer Modal
  const [pdfViewerOpen, setPdfViewerOpen] = useState(false);
  const [pdfViewerTitle, setPdfViewerTitle] = useState('');
  const [pdfViewerFilename, setPdfViewerFilename] = useState('document.pdf');
  const [pdfViewerApiUrl, setPdfViewerApiUrl] = useState('');
  const [pdfViewerBlobUrl, setPdfViewerBlobUrl] = useState<string | null>(null);
  const [loadingPdfViewer, setLoadingPdfViewer] = useState(false);
  const [pdfViewerError, setPdfViewerError] = useState<string | null>(null);

  const loadData = async () => {
    setLoading(true);
    try {
      const [assigns, courseList] = await Promise.all([
        api.getAssignments(),
        api.getAttendanceCourses(),
      ]);
      setAssignments(assigns);
      setCourses(courseList);
      if (courseList.length > 0 && !formCourseId) {
        setFormCourseId(courseList[0].id);
      }
    } catch (err: any) {
      showToast(err.message || 'Failed to load assignments.', 'error');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  // Cleanup local preview blob URL
  useEffect(() => {
    return () => {
      if (localPdfPreviewUrl) URL.revokeObjectURL(localPdfPreviewUrl);
      if (pdfViewerBlobUrl) URL.revokeObjectURL(pdfViewerBlobUrl);
    };
  }, [localPdfPreviewUrl, pdfViewerBlobUrl]);

  // Validate and select single or multiple files according to assignment's dynamic requirements
  const handleSelectSubmissionFiles = (incomingFiles: FileList | File[] | null, assign: Assignment) => {
    if (localPdfPreviewUrl) {
      URL.revokeObjectURL(localPdfPreviewUrl);
      setLocalPdfPreviewUrl(null);
    }
    setFileValidationError(null);

    if (!incomingFiles || incomingFiles.length === 0) {
      setSelectedPdfFile(null);
      setSelectedFilesList([]);
      return;
    }

    const allowMulti = Boolean(assign.allow_multiple_files);
    const maxCount = allowMulti ? Math.max(1, assign.max_files || 5) : 1;
    const maxMb = assign.max_file_size_mb || 10;
    const maxBytes = maxMb * 1024 * 1024;
    const { exts } = getAllowedExtensionsForFormats(assign.allowed_formats);
    const forbiddenExec = ['.exe', '.bat', '.cmd', '.sh', '.ps1', '.msi', '.dll', '.scr', '.com'];

    let candidateFiles = Array.from(incomingFiles);
    if (allowMulti && selectedFilesList.length > 0) {
      // Merge newly picked files with existing selection up to maxCount
      const existingNames = new Set(selectedFilesList.map((f) => f.name));
      const additions = candidateFiles.filter((f) => !existingNames.has(f.name));
      candidateFiles = [...selectedFilesList, ...additions];
    }

    if (!allowMulti && candidateFiles.length > 1) {
      setFileValidationError('This assignment requires a single file upload. Only 1 file can be selected.');
      candidateFiles = [candidateFiles[0]];
    }

    if (candidateFiles.length > maxCount) {
      setFileValidationError(`Maximum ${maxCount} files are allowed for this assignment.`);
      return;
    }

    for (const file of candidateFiles) {
      const lowerName = file.name.toLowerCase();
      const dotIdx = lowerName.lastIndexOf('.');
      const ext = dotIdx >= 0 ? lowerName.slice(dotIdx) : '';

      if (!ext) {
        setFileValidationError(`File "${file.name}" does not have a valid file extension.`);
        return;
      }

      if (forbiddenExec.some((bad) => lowerName.endsWith(bad))) {
        setFileValidationError(`Unsafe executable file "${file.name}" rejected for security.`);
        return;
      }

      if (exts && !exts.includes(ext)) {
        setFileValidationError(
          `Invalid file format "${ext}" for "${file.name}". Allowed extensions: ${exts.join(', ')}`
        );
        return;
      }

      if (file.size === 0) {
        setFileValidationError(`File "${file.name}" is empty (0 bytes).`);
        return;
      }

      if (file.size > maxBytes) {
        setFileValidationError(
          `File "${file.name}" (${formatBytes(file.size)}) exceeds the maximum size limit of ${maxMb} MB.`
        );
        return;
      }
    }

    setSelectedFilesList(candidateFiles);
    setSelectedPdfFile(candidateFiles[0] || null);

    // If any selected file is a PDF or image, create a live preview URL for the first previewable file
    const firstPdf = candidateFiles.find((f) => f.name.toLowerCase().endsWith('.pdf'));
    if (firstPdf) {
      try {
        setLocalPdfPreviewUrl(URL.createObjectURL(firstPdf));
      } catch {
        // ignore
      }
    }
  };

  const removeSelectedFileAt = (idx: number) => {
    const updated = selectedFilesList.filter((_, i) => i !== idx);
    setSelectedFilesList(updated);
    setSelectedPdfFile(updated[0] || null);
    if (updated.length === 0 && localPdfPreviewUrl) {
      URL.revokeObjectURL(localPdfPreviewUrl);
      setLocalPdfPreviewUrl(null);
    }
  };

  const toggleAllowedFormat = (fmt: string) => {
    setFormAllowedFormats([fmt]);
  };

  const openCreateModal = () => {
    setEditingAssignment(null);
    const defaultCourse = courses[0];
    setFormCourseId(defaultCourse?.id || 0);
    const sem = defaultCourse?.semester || 6;
    setFormAcademicYear(sem <= 2 ? '1st Year' : sem <= 4 ? '2nd Year' : sem <= 6 ? '3rd Year' : '4th Year');
    setFormTargetSection(defaultCourse?.section || 'Sec-A');
    setFormStudentGroup('All Students');
    setFormAllowedFormats(['PDF']);
    setFormAllowMultipleFiles(false);
    setFormMaxFiles(1);
    setFormTitle('');
    setFormDesc('');
    setFormInstructions(
      '1. Upload your solution in the specified file formats before the deadline.\n2. Ensure your Roll Number, Name, and Section are clearly mentioned.'
    );
    setFormDueDate('2026-12-28 23:59');
    setFormMarks(50);
    setFormAllowResubmit(true);
    setFormMaxSizeMb(15);
    setFormReferenceFile(null);
    setIsCreateModalOpen(true);
  };

  const openEditModal = (assign: Assignment) => {
    setEditingAssignment(assign);
    setFormCourseId(assign.course_id);
    setFormAcademicYear(assign.academic_year || '3rd Year');
    setFormTargetSection(assign.target_section || assign.course?.section || 'Sec-A');
    setFormStudentGroup(assign.student_group || 'All Students');
    const parsedFmts = (assign.allowed_formats || 'PDF')
      .split(/[,;/| ]+/)
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean);
    setFormAllowedFormats(parsedFmts.length > 0 ? parsedFmts : ['PDF']);
    setFormAllowMultipleFiles(Boolean(assign.allow_multiple_files));
    setFormMaxFiles(assign.max_files || (assign.allow_multiple_files ? 3 : 1));
    setFormTitle(assign.title);
    setFormDesc(assign.description);
    setFormInstructions(assign.instructions || '');
    setFormDueDate(assign.due_date);
    setFormMarks(assign.total_marks);
    setFormAllowResubmit(assign.allow_resubmission ?? true);
    setFormMaxSizeMb(assign.max_file_size_mb || 10);
    setFormReferenceFile(null);
    setIsCreateModalOpen(true);
  };

  const handleSaveAssignment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formTitle.trim() || !formDueDate.trim() || !formCourseId) {
      showToast('Please complete all required assignment fields.', 'error');
      return;
    }
    setSavingAssignment(true);
    try {
      const allowedFormatsStr = formAllowedFormats.join(',');
      const effectiveMaxFiles = formAllowMultipleFiles ? Math.max(2, Number(formMaxFiles) || 3) : 1;
      const formatSummaryLabel = `${allowedFormatsStr === 'ANY' ? 'Any Format' : allowedFormatsStr.replace(/,/g, ', ')} (${
        formAllowMultipleFiles ? `Multi-File up to ${effectiveMaxFiles}` : 'Single File'
      })`;

      let saved: Assignment;
      if (editingAssignment) {
        saved = await api.updateAssignment(editingAssignment.id, {
          title: formTitle.trim(),
          description: formDesc.trim(),
          instructions: formInstructions.trim() || undefined,
          due_date: formDueDate.trim(),
          total_marks: Number(formMarks),
          submission_format: formatSummaryLabel,
          allow_resubmission: formAllowResubmit,
          max_file_size_mb: Number(formMaxSizeMb),
          academic_year: formAcademicYear,
          target_section: formTargetSection,
          student_group: formStudentGroup,
          allowed_formats: allowedFormatsStr,
          allow_multiple_files: formAllowMultipleFiles,
          max_files: effectiveMaxFiles,
        });
      } else {
        saved = await api.createAssignment({
          course_id: formCourseId,
          title: formTitle.trim(),
          description: formDesc.trim(),
          instructions: formInstructions.trim() || undefined,
          due_date: formDueDate.trim(),
          total_marks: Number(formMarks),
          submission_format: formatSummaryLabel,
          allow_resubmission: formAllowResubmit,
          max_file_size_mb: Number(formMaxSizeMb),
          academic_year: formAcademicYear,
          target_section: formTargetSection,
          student_group: formStudentGroup,
          allowed_formats: allowedFormatsStr,
          allow_multiple_files: formAllowMultipleFiles,
          max_files: effectiveMaxFiles,
        });
      }

      if (formReferenceFile) {
        await api.uploadAssignmentReferencePdf(saved.id, formReferenceFile);
      }

      showToast(
        editingAssignment
          ? `Assignment "${saved.title}" updated successfully.`
          : `Assignment "${saved.title}" published for B.Tech ${formAcademicYear} (${formTargetSection} • ${formStudentGroup}).`
      );
      setIsCreateModalOpen(false);
      await loadData();
    } catch (err: any) {
      showToast(err.message || 'Failed to save assignment.', 'error');
    } finally {
      setSavingAssignment(false);
    }
  };

  const handleDeleteAssignment = async (assign: Assignment) => {
    if (!confirm(`Delete assignment "${assign.title}" and all associated student submissions?`)) {
      return;
    }
    try {
      await api.deleteAssignment(assign.id);
      showToast(`Assignment "${assign.title}" deleted.`);
      await loadData();
    } catch (err: any) {
      showToast(err.message || 'Failed to delete assignment.', 'error');
    }
  };

  const openReviewModal = async (assign: Assignment) => {
    setSelectedAssignmentForReview(assign);
    setReviewTab('SUBMITTED');
    setReviewBatch('');
    setReviewSearch('');
    setReviewSortBy('identifier');
    setReviewSortOrder('asc');
    await fetchReviewData(assign.id, '', '', 'identifier', 'asc');
  };

  const fetchReviewData = async (
    assignId: number,
    batchVal: string,
    searchVal: string,
    sBy: string,
    sOrd: 'asc' | 'desc'
  ) => {
    setLoadingSubmissions(true);
    try {
      const opts = {
        batch: batchVal || undefined,
        search: searchVal || undefined,
        sort_by: sBy,
        order: sOrd,
      };
      const [subs, roster] = await Promise.all([
        api.getAssignmentSubmissions(assignId, opts),
        api.getAssignmentRosterStatus(assignId, opts).catch(() => null),
      ]);
      setSubmissionsList(subs);
      setRosterOverview(roster);
    } catch (err: any) {
      showToast(err.message || 'Failed to load student submissions.', 'error');
    } finally {
      setLoadingSubmissions(false);
    }
  };

  useEffect(() => {
    if (!selectedAssignmentForReview) return;
    const t = setTimeout(() => {
      fetchReviewData(
        selectedAssignmentForReview.id,
        reviewBatch,
        reviewSearch,
        reviewSortBy,
        reviewSortOrder
      );
    }, 100);
    return () => clearTimeout(t);
  }, [reviewBatch, reviewSearch, reviewSortBy, reviewSortOrder]);

  const handleSaveGrade = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedSubForGrade || !selectedAssignmentForReview) return;
    setGrading(true);
    try {
      await api.gradeSubmission(selectedSubForGrade.id, {
        marks_awarded: gradeStatus === 'RESUBMISSION_REQUIRED' ? null : Number(gradeMarks),
        faculty_feedback: gradeFeedback,
        status: gradeStatus,
      });
      showToast(`Evaluation saved for ${selectedSubForGrade.student?.name || 'student'}.`);
      setSelectedSubForGrade(null);
      const [subs, roster] = await Promise.all([
        api.getAssignmentSubmissions(selectedAssignmentForReview.id),
        api.getAssignmentRosterStatus(selectedAssignmentForReview.id).catch(() => null),
      ]);
      setSubmissionsList(subs);
      setRosterOverview(roster);
      await loadData();
    } catch (err: any) {
      showToast(err.message || 'Failed to save evaluation.', 'error');
    } finally {
      setGrading(false);
    }
  };

  const handleStudentSubmitPdf = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAssignmentForSubmit) return;
    const filesToUpload =
      selectedFilesList.length > 0 ? selectedFilesList : selectedPdfFile ? [selectedPdfFile] : [];
    if (filesToUpload.length === 0) {
      setFileValidationError('Please select at least one file from your device before submitting.');
      return;
    }
    setSubmittingWork(true);
    try {
      await api.uploadAssignmentPdf(
        selectedAssignmentForSubmit.id,
        filesToUpload,
        submitText
      );
      showToast(
        `${filesToUpload.length} file(s) (${filesToUpload.map((f) => f.name).join(', ')}) uploaded and recorded for ${selectedAssignmentForSubmit.title}!`
      );
      setSelectedAssignmentForSubmit(null);
      setSelectedPdfFile(null);
      setSelectedFilesList([]);
      if (localPdfPreviewUrl) {
        URL.revokeObjectURL(localPdfPreviewUrl);
        setLocalPdfPreviewUrl(null);
      }
      setSubmitText('');
      await loadData();
    } catch (err: any) {
      setFileValidationError(err.message || 'Failed to upload assignment submission.');
      showToast(err.message || 'Failed to upload assignment submission.', 'error');
    } finally {
      setSubmittingWork(false);
    }
  };

  const openProtectedPdfViewer = async (apiUrl: string, title: string, filename: string) => {
    if (pdfViewerBlobUrl) {
      URL.revokeObjectURL(pdfViewerBlobUrl);
      setPdfViewerBlobUrl(null);
    }
    setPdfViewerTitle(title);
    setPdfViewerFilename(filename);
    setPdfViewerApiUrl(apiUrl);
    setPdfViewerError(null);
    setPdfViewerOpen(true);
    setLoadingPdfViewer(true);
    try {
      const blob = await api.fetchProtectedPdfBlob(apiUrl);
      const url = URL.createObjectURL(blob);
      setPdfViewerBlobUrl(url);
    } catch (err: any) {
      setPdfViewerError(err.message || 'Unable to load PDF preview.');
    } finally {
      setLoadingPdfViewer(false);
    }
  };

  const handleDownloadPdf = async (apiUrl: string, filename: string) => {
    try {
      await api.downloadProtectedPdf(apiUrl, filename);
    } catch (err: any) {
      showToast(err.message || 'Failed to download PDF file.', 'error');
    }
  };

  // Filtered & sorted assignments by B.Tech Academic Year, Batch, Section, Course, Status, and Search
  const YEAR_NUM_TO_LABEL: Record<number, string> = {
    1: '1st Year',
    2: '2nd Year',
    3: '3rd Year',
    4: '4th Year',
  };
  const filteredAssignments = assignments
    .filter((a) => {
      const effectiveYearLabel = selectedYearNum ? YEAR_NUM_TO_LABEL[selectedYearNum] : yearFilter;
      if (effectiveYearLabel !== 'ALL') {
        const aYear = a.academic_year || '3rd Year';
        if (aYear !== effectiveYearLabel) return false;
      }
      if (batchFilter) {
        const tb = (a.target_batch || 'All Batches').toUpperCase();
        const bf = batchFilter.toUpperCase();
        if (tb !== 'ALL BATCHES' && !tb.includes(bf)) return false;
      }
      if (sectionFilter !== 'ALL') {
        const aSec = a.target_section || a.course?.section || 'Sec-A';
        if (aSec !== sectionFilter && aSec !== 'All Sections') return false;
      }
      if (courseFilter !== 0 && a.course_id !== courseFilter) return false;
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchTitle = a.title.toLowerCase().includes(q);
        const matchCode = a.course?.code?.toLowerCase().includes(q);
        const matchDesc = a.description.toLowerCase().includes(q);
        const matchGroup = (a.student_group || '').toLowerCase().includes(q);
        const matchBatch = (a.target_batch || '').toLowerCase().includes(q);
        if (!matchTitle && !matchCode && !matchDesc && !matchGroup && !matchBatch) return false;
      }
      if (role === 'student' && statusFilter !== 'ALL') {
        const sub = a.my_submission;
        if (statusFilter === 'PENDING' && sub) return false;
        if (statusFilter === 'SUBMITTED' && (!sub || !['SUBMITTED', 'UNDER_REVIEW'].includes(sub.status))) return false;
        if (statusFilter === 'EVALUATED' && (!sub || !['GRADED', 'EVALUATED'].includes(sub.status))) return false;
        if (statusFilter === 'LATE' && (!sub || (!sub.is_late && sub.status !== 'LATE'))) return false;
      }
      return true;
    })
    .sort((a, b) => {
      const dir = assignSortOrder === 'asc' ? 1 : -1;
      if (assignSortBy === 'title') return a.title.localeCompare(b.title) * dir;
      if (assignSortBy === 'marks') return (a.total_marks - b.total_marks) * dir;
      if (assignSortBy === 'submissions') return ((a.submissions_count || 0) - (b.submissions_count || 0)) * dir;
      return (a.due_date || '').localeCompare(b.due_date || '') * dir;
    });

  // KPI metrics
  const totalAssigned = assignments.length;
  const studentPendingCount = assignments.filter((a) => !a.my_submission || a.my_submission.status === 'RESUBMISSION_REQUIRED').length;
  const studentSubmittedCount = assignments.filter((a) => !!a.my_submission).length;
  const studentEvaluatedCount = assignments.filter((a) => a.my_submission && ['GRADED', 'EVALUATED'].includes(a.my_submission.status)).length;
  const totalSubmissionsAcrossAssignments = assignments.reduce((acc, a) => acc + (a.submissions_count || 0), 0);
  const totalEvaluatedAcrossAssignments = assignments.reduce((acc, a) => acc + (a.evaluated_count || 0), 0);

  return (
    <div className="space-y-6">
      {/* Top Banner */}
      <div className="bg-white border border-slate-300 rounded shadow-sm overflow-hidden">
        <div className="bg-[#1B2A4A] text-white p-4 md:p-5 flex flex-col md:flex-row items-start md:items-center justify-between gap-4 border-b-2 border-[#C59B27]">
          <div>
            <div className="flex items-center gap-2">
              <FileCheck className="w-5 h-5 text-[#C59B27]" />
              <h1 className="text-lg font-bold tracking-tight">
                {role === 'faculty'
                  ? 'Faculty Assignment Management & PDF Submission Evaluation'
                  : role === 'admin'
                  ? 'Institutional Assignment & Submission Audit Registry'
                  : 'Student Course Assignments & Direct PDF Submission Portal'}
              </h1>
            </div>
            <p className="text-xs text-slate-300 mt-1">
              {role === 'faculty'
                ? 'Publish course assignments, attach reference PDFs, inspect student PDF submissions, and record marks & feedback.'
                : role === 'admin'
                ? 'Administrative supervision of course assignments, student PDF submission rates, and faculty evaluation progress.'
                : 'View assignments issued by your course faculty, upload verified PDF solutions directly from your device, and track evaluations.'}
            </p>
          </div>

          {role === 'faculty' && (
            <button
              onClick={openCreateModal}
              data-testid="create-assignment-btn"
              className="px-4 py-2 bg-[#6B1D2F] hover:bg-[#4F1220] text-white font-bold text-xs rounded shadow flex items-center gap-1.5 transition border border-red-800 shrink-0"
            >
              <PlusCircle className="w-4 h-4 text-[#C59B27]" />
              <span>Create New Assignment</span>
            </button>
          )}
        </div>

        {/* Role-specific KPI Summary Bar */}
        {role === 'student' ? (
          <div className="grid grid-cols-2 sm:grid-cols-4 bg-slate-50 border-b border-slate-200 divide-x divide-slate-200 text-xs">
            <div className="p-3 text-center">
              <div className="text-[10px] text-slate-500 font-bold uppercase">Total Assigned</div>
              <div className="text-xl font-bold text-[#1B2A4A] mt-0.5 font-mono">{totalAssigned}</div>
            </div>
            <div className="p-3 text-center bg-amber-50/50">
              <div className="text-[10px] text-amber-900 font-bold uppercase">Pending PDF Upload</div>
              <div className="text-xl font-bold text-amber-700 mt-0.5 font-mono">{studentPendingCount}</div>
            </div>
            <div className="p-3 text-center bg-blue-50/40">
              <div className="text-[10px] text-blue-900 font-bold uppercase">PDFs Submitted</div>
              <div className="text-xl font-bold text-blue-800 mt-0.5 font-mono">{studentSubmittedCount}</div>
            </div>
            <div className="p-3 text-center bg-emerald-50/50">
              <div className="text-[10px] text-emerald-900 font-bold uppercase">Evaluated & Graded</div>
              <div className="text-xl font-bold text-emerald-700 mt-0.5 font-mono">{studentEvaluatedCount}</div>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-4 bg-slate-50 border-b border-slate-200 divide-x divide-slate-200 text-xs">
            <div className="p-3 text-center">
              <div className="text-[10px] text-slate-500 font-bold uppercase">Active Assignments</div>
              <div className="text-xl font-bold text-[#1B2A4A] mt-0.5 font-mono">{totalAssigned}</div>
            </div>
            <div className="p-3 text-center bg-blue-50/40">
              <div className="text-[10px] text-blue-900 font-bold uppercase">Submitted PDFs Received</div>
              <div className="text-xl font-bold text-blue-800 mt-0.5 font-mono">{totalSubmissionsAcrossAssignments}</div>
            </div>
            <div className="p-3 text-center bg-amber-50/50">
              <div className="text-[10px] text-amber-900 font-bold uppercase">Awaiting Evaluation</div>
              <div className="text-xl font-bold text-amber-700 mt-0.5 font-mono">
                {Math.max(0, totalSubmissionsAcrossAssignments - totalEvaluatedAcrossAssignments)}
              </div>
            </div>
            <div className="p-3 text-center bg-emerald-50/50">
              <div className="text-[10px] text-emerald-900 font-bold uppercase">Evaluated Submissions</div>
              <div className="text-xl font-bold text-emerald-700 mt-0.5 font-mono">{totalEvaluatedAcrossAssignments}</div>
            </div>
          </div>
        )}

        {/* SOST One-Click Year, Batch & Sort Filter Bar */}
        <div className="p-3.5 bg-white border-b border-slate-200 space-y-2.5">
          <YearBatchFilterBar
            selectedYear={selectedYearNum}
            onYearChange={(yr) => {
              setSelectedYearNum(yr);
              setYearFilter(yr ? YEAR_NUM_TO_LABEL[yr] : 'ALL');
              setCourseFilter(0);
            }}
            selectedBatch={batchFilter}
            onBatchChange={setBatchFilter}
            courses={courses}
            selectedCourseId={courseFilter || null}
            onCourseChange={(id) => setCourseFilter(id || 0)}
            searchQuery={searchQuery}
            onSearchChange={setSearchQuery}
            searchPlaceholder="Search assignment title, course code, format, or batch..."
            sortBy={assignSortBy}
            onSortByChange={setAssignSortBy}
            sortOrder={assignSortOrder}
            onSortOrderChange={setAssignSortOrder}
            sortOptions={[
              { value: 'due_date', label: 'Deadline' },
              { value: 'title', label: 'Title' },
              { value: 'marks', label: 'Max Marks' },
              { value: 'submissions', label: 'Submissions Count' },
            ]}
            resultCount={filteredAssignments.length}
            resultLabel="Assignments"
          />

          {role === 'student' && (
            <div className="flex items-center gap-1 bg-slate-100 p-1 rounded border border-slate-200 w-fit text-xs">
              {[
                { id: 'ALL', label: 'All' },
                { id: 'PENDING', label: 'Pending' },
                { id: 'SUBMITTED', label: 'Submitted' },
                { id: 'EVALUATED', label: 'Evaluated' },
                { id: 'LATE', label: 'Late' },
              ].map((tab) => (
                <button
                  key={tab.id}
                  onClick={() => setStatusFilter(tab.id)}
                  className={`px-2.5 py-1 rounded font-bold transition ${
                    statusFilter === tab.id
                      ? 'bg-[#1B2A4A] text-white shadow-2xs'
                      : 'text-slate-600 hover:text-slate-900'
                  }`}
                >
                  {tab.label}
                </button>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Toast Notification */}
      {toast && (
        <div
          className={`px-4 py-3 rounded border text-xs flex items-center justify-between shadow-sm ${
            toast.type === 'error'
              ? 'bg-red-50 border-red-300 text-red-900'
              : 'bg-emerald-50 border-emerald-300 text-emerald-900'
          }`}
        >
          <div className="flex items-center gap-2 font-semibold">
            {toast.type === 'error' ? (
              <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
            ) : (
              <CheckCircle2 className="w-4 h-4 text-emerald-600 shrink-0" />
            )}
            <span>{toast.message}</span>
          </div>
          <button onClick={() => setToast(null)} className="font-bold">
            ✕
          </button>
        </div>
      )}

      {/* Assignment Cards */}
      <div className="space-y-4">
        {loading ? (
          <div className="p-10 text-center text-xs text-slate-500 bg-white border rounded">
            Loading course assignments and submission records...
          </div>
        ) : filteredAssignments.length === 0 ? (
          <div className="p-10 text-center text-xs text-slate-500 bg-white border rounded space-y-2">
            <FileText className="w-9 h-9 text-slate-300 mx-auto" />
            <p className="font-bold text-slate-700">No assignments match the selected filter criteria.</p>
          </div>
        ) : (
          filteredAssignments.map((assign) => {
            const mySub = assign.my_submission;
            const isGraded = mySub && ['GRADED', 'EVALUATED'].includes(mySub.status);
            const isResubmitReq = mySub?.status === 'RESUBMISSION_REQUIRED';
            const isSubmitted = !!mySub && !isGraded && !isResubmitReq;
            const deadlineMeta = getDeadlineMeta(assign.due_date);

            return (
              <div
                key={assign.id}
                data-testid={`assignment-card-${assign.id}`}
                className="bg-white border border-slate-300 rounded shadow-sm overflow-hidden hover:border-[#1B2A4A] transition"
              >
                <div className="p-4 md:p-5 flex flex-col lg:flex-row items-start justify-between gap-5">
                  {/* Left Details Column */}
                  <div className="space-y-2.5 flex-1 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="font-mono text-xs font-bold bg-[#6B1D2F] text-white px-2 py-0.5 rounded">
                        {assign.course?.code || `COURSE-${assign.course_id}`}
                      </span>
                      <span className="text-xs font-bold text-slate-800">
                        {assign.course?.name}
                      </span>
                      <span className="text-[10px] font-mono bg-[#1B2A4A] text-amber-300 px-2 py-0.5 rounded font-bold">
                        B.Tech {assign.academic_year || '3rd Year'} • {assign.target_section || assign.course?.section || 'Sec-A'}
                      </span>
                      {assign.student_group && (
                        <span className="text-[10px] font-mono bg-purple-50 text-purple-900 px-2 py-0.5 rounded border border-purple-200 font-bold">
                          Group: {assign.student_group}
                        </span>
                      )}
                      <span className="text-[10px] font-mono bg-slate-100 text-slate-700 px-2 py-0.5 rounded border border-slate-300 font-bold">
                        Max Marks: {assign.total_marks}
                      </span>
                      <span className="text-[10px] font-mono bg-blue-50 text-blue-900 px-2 py-0.5 rounded border border-blue-200 font-semibold">
                        Format: {(assign.allowed_formats || 'PDF').replace(/,/g, ', ')} •{' '}
                        {assign.allow_multiple_files ? `Multi-File (up to ${assign.max_files || 3})` : 'Single File'}
                      </span>
                      {deadlineMeta.isOverdue ? (
                        <span className="text-[10px] font-mono bg-rose-100 text-rose-800 px-2 py-0.5 rounded border border-rose-300 font-bold">
                          Past Due Date
                        </span>
                      ) : deadlineMeta.isUrgent ? (
                        <span className="text-[10px] font-mono bg-amber-100 text-amber-900 px-2 py-0.5 rounded border border-amber-300 font-bold">
                          Due Soon ({deadlineMeta.label})
                        </span>
                      ) : (
                        <span className="text-[10px] font-mono bg-emerald-50 text-emerald-800 px-2 py-0.5 rounded border border-emerald-200">
                          {deadlineMeta.label}
                        </span>
                      )}
                    </div>

                    <h3 className="text-sm md:text-base font-bold text-slate-900 leading-snug">
                      {assign.title}
                    </h3>

                    <p className="text-xs text-slate-600 leading-relaxed whitespace-pre-line">
                      {assign.description}
                    </p>

                    {assign.instructions && (
                      <div className="bg-slate-50 border border-slate-200 rounded p-2.5 text-[11px] text-slate-700 space-y-1">
                        <div className="font-bold text-slate-800 uppercase tracking-wider text-[10px]">
                          Submission Instructions & Guidelines:
                        </div>
                        <p className="whitespace-pre-line leading-relaxed">{assign.instructions}</p>
                      </div>
                    )}

                    {/* Reference Material PDF Bar */}
                    {assign.has_reference_pdf && assign.reference_download_url && (
                      <div className="flex items-center gap-2 flex-wrap pt-1">
                        <span className="text-[11px] font-semibold text-slate-700 flex items-center gap-1">
                          <FileText className="w-3.5 h-3.5 text-[#6B1D2F]" />
                          <span>Reference Spec:</span>
                          <strong className="font-mono text-slate-900">
                            {assign.reference_file_name || 'reference_spec.pdf'}
                          </strong>
                        </span>
                        <button
                          type="button"
                          onClick={() =>
                            openProtectedPdfViewer(
                              assign.reference_download_url!,
                              `Reference Specification — ${assign.title}`,
                              assign.reference_file_name || 'reference.pdf'
                            )
                          }
                          className="px-2 py-0.5 bg-slate-100 hover:bg-slate-200 text-slate-800 rounded border border-slate-300 text-[10px] font-bold flex items-center gap-1"
                        >
                          <Eye className="w-3 h-3 text-[#1B2A4A]" />
                          <span>Preview Spec PDF</span>
                        </button>
                        <button
                          type="button"
                          onClick={() =>
                            handleDownloadPdf(
                              assign.reference_download_url!,
                              assign.reference_file_name || 'reference.pdf'
                            )
                          }
                          className="px-2 py-0.5 bg-slate-100 hover:bg-slate-200 text-slate-800 rounded border border-slate-300 text-[10px] font-bold flex items-center gap-1"
                        >
                          <Download className="w-3 h-3 text-[#6B1D2F]" />
                          <span>Download PDF</span>
                        </button>
                      </div>
                    )}

                    <div className="flex items-center gap-4 flex-wrap text-[11px] text-slate-500 pt-1">
                      <span className="flex items-center gap-1 font-mono font-medium">
                        <Calendar className="w-3.5 h-3.5 text-amber-600" />
                        <span>
                          Deadline: <strong className="text-slate-800">{assign.due_date}</strong>
                        </span>
                      </span>
                      <span>•</span>
                      <span>
                        Assigned by:{' '}
                        <strong className="text-slate-800">
                          {assign.faculty?.name || 'Course Faculty'}
                        </strong>
                      </span>
                      <span>•</span>
                      <span>
                        Resubmission:{' '}
                        <strong>{assign.allow_resubmission !== false ? 'Allowed before grading' : 'Single attempt'}</strong>
                      </span>
                    </div>
                  </div>

                  {/* Right Status / Action Pillar */}
                  <div className="w-full lg:w-80 shrink-0 border-t lg:border-t-0 lg:border-l border-slate-200 pt-3 lg:pt-0 lg:pl-5 flex flex-col justify-between gap-3">
                    {role === 'faculty' || role === 'admin' ? (
                      <div className="space-y-3">
                        <div className="bg-slate-50 border border-slate-200 rounded p-3 space-y-2 text-xs">
                          <div className="flex items-center justify-between">
                            <span className="text-slate-600 font-medium">PDFs Submitted:</span>
                            <span className="font-mono font-bold text-slate-900">
                              {assign.submissions_count || 0} / {assign.enrolled_students_count || 0} Students
                            </span>
                          </div>
                          <div className="w-full bg-slate-200 rounded-full h-2 overflow-hidden">
                            <div
                              className="bg-emerald-600 h-2 rounded-full"
                              style={{
                                width: `${Math.min(
                                  100,
                                  Math.round(
                                    ((assign.submissions_count || 0) /
                                      Math.max(1, assign.enrolled_students_count || 1)) *
                                      100
                                  )
                                )}%`,
                              }}
                            />
                          </div>
                          <div className="flex items-center justify-between text-[11px] text-slate-500">
                            <span>Evaluated: <strong className="text-emerald-700">{assign.evaluated_count || 0}</strong></span>
                            <span>
                              Pending Review:{' '}
                              <strong className="text-amber-700">
                                {Math.max(0, (assign.submissions_count || 0) - (assign.evaluated_count || 0))}
                              </strong>
                            </span>
                          </div>
                        </div>

                        <button
                          onClick={() => openReviewModal(assign)}
                          data-testid={`review-submissions-btn-${assign.id}`}
                          className="w-full px-3.5 py-2 bg-[#1B2A4A] hover:bg-[#2D3F66] text-white font-bold text-xs rounded shadow-xs flex items-center justify-center gap-1.5 transition"
                        >
                          <Eye className="w-3.5 h-3.5 text-[#C59B27]" />
                          <span>
                            {role === 'faculty'
                              ? `Review Submitted PDFs & Grade (${assign.submissions_count || 0})`
                              : `Inspect Submission Roster (${assign.submissions_count || 0})`}
                          </span>
                        </button>

                        {role === 'faculty' && (
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => openEditModal(assign)}
                              className="flex-1 py-1.5 px-2.5 bg-slate-100 hover:bg-slate-200 text-slate-700 font-semibold text-[11px] rounded border border-slate-300 flex items-center justify-center gap-1"
                            >
                              <Edit3 className="w-3 h-3" />
                              <span>Edit</span>
                            </button>
                            <button
                              type="button"
                              onClick={() => handleDeleteAssignment(assign)}
                              className="py-1.5 px-2.5 bg-red-50 hover:bg-red-100 text-red-700 font-semibold text-[11px] rounded border border-red-200 flex items-center justify-center gap-1"
                            >
                              <Trash2 className="w-3 h-3" />
                              <span>Delete</span>
                            </button>
                          </div>
                        )}
                      </div>
                    ) : (
                      /* STUDENT ACTION PILLAR */
                      <div className="space-y-2.5 text-xs">
                        {/* Status Badge */}
                        <div className="flex items-center justify-between">
                          <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                            Submission Status
                          </span>
                          {isGraded ? (
                            <span className="px-2 py-0.5 rounded bg-emerald-100 text-emerald-900 border border-emerald-300 font-bold text-[10px] uppercase font-mono">
                              EVALUATED
                            </span>
                          ) : isResubmitReq ? (
                            <span className="px-2 py-0.5 rounded bg-rose-100 text-rose-900 border border-rose-300 font-bold text-[10px] uppercase font-mono">
                              RESUBMISSION REQUIRED
                            </span>
                          ) : isSubmitted ? (
                            <span
                              className={`px-2 py-0.5 rounded font-bold text-[10px] uppercase font-mono border ${
                                mySub.is_late || mySub.status === 'LATE'
                                  ? 'bg-amber-100 text-amber-900 border-amber-300'
                                  : mySub.status === 'UNDER_REVIEW'
                                  ? 'bg-indigo-100 text-indigo-900 border-indigo-300'
                                  : 'bg-blue-100 text-blue-900 border-blue-300'
                              }`}
                            >
                              {mySub.is_late || mySub.status === 'LATE'
                                ? 'LATE SUBMISSION'
                                : mySub.status.replace('_', ' ')}
                            </span>
                          ) : (
                            <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 border border-slate-300 font-bold text-[10px] uppercase font-mono">
                              PENDING UPLOAD
                            </span>
                          )}
                        </div>

                        {/* Uploaded File(s) Metadata Card */}
                        {mySub && (
                          <div className="bg-slate-50 border border-slate-200 rounded p-2.5 space-y-2">
                            <div className="flex items-start justify-between gap-2">
                              <div className="min-w-0 flex-1">
                                <div className="font-mono font-bold text-slate-900 text-[11px] truncate flex items-center gap-1">
                                  <FileText className="w-3.5 h-3.5 text-[#6B1D2F] shrink-0" />
                                  <span className="truncate">
                                    {mySub.original_filename || mySub.attachment_name || 'submission_file'}
                                  </span>
                                </div>
                                <div className="text-[10px] text-slate-500 font-mono mt-0.5">
                                  Version v{mySub.version || 1}
                                  {mySub.submitted_files && mySub.submitted_files.length > 1 && (
                                    <> • {mySub.submitted_files.length} Files Uploaded</>
                                  )}
                                  {mySub.submitted_at && (
                                    <> • {new Date(mySub.submitted_at).toLocaleDateString()}</>
                                  )}
                                </div>
                              </div>
                            </div>

                            {mySub.submitted_files && mySub.submitted_files.length > 1 && (
                              <div className="space-y-1 pt-1 border-t border-slate-200">
                                {mySub.submitted_files.map((sf) => (
                                  <div
                                    key={sf.index}
                                    className="flex items-center justify-between gap-1.5 text-[10px] font-mono bg-white px-2 py-1 rounded border border-slate-200"
                                  >
                                    <span className="truncate text-slate-800">
                                      {sf.index + 1}. {sf.original_filename}
                                    </span>
                                    {sf.download_url && (
                                      <button
                                        type="button"
                                        onClick={() => handleDownloadPdf(sf.download_url!, sf.original_filename)}
                                        className="text-[#6B1D2F] font-bold hover:underline shrink-0"
                                      >
                                        Download
                                      </button>
                                    )}
                                  </div>
                                ))}
                              </div>
                            )}

                            {mySub.has_pdf && mySub.file_download_url && (
                              <div className="flex items-center gap-1.5 pt-1">
                                {(mySub.original_filename || '').toLowerCase().endsWith('.pdf') && (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      openProtectedPdfViewer(
                                        mySub.file_download_url!,
                                        `My Submitted File — ${assign.title}`,
                                        mySub.original_filename || 'submission.pdf'
                                      )
                                    }
                                    className="flex-1 py-1 px-2 bg-white hover:bg-slate-100 text-slate-800 border border-slate-300 rounded font-bold text-[10px] flex items-center justify-center gap-1"
                                  >
                                    <Eye className="w-3 h-3 text-[#1B2A4A]" />
                                    <span>Preview</span>
                                  </button>
                                )}
                                <button
                                  type="button"
                                  onClick={() =>
                                    handleDownloadPdf(
                                      mySub.file_download_url!,
                                      mySub.original_filename || 'submission_file'
                                    )
                                  }
                                  className="flex-1 py-1 px-2 bg-white hover:bg-slate-100 text-slate-800 border border-slate-300 rounded font-bold text-[10px] flex items-center justify-center gap-1"
                                >
                                  <Download className="w-3 h-3 text-[#6B1D2F]" />
                                  <span>Download</span>
                                </button>
                              </div>
                            )}
                          </div>
                        )}

                        {/* Graded Score & Faculty Feedback */}
                        {isGraded && mySub && (
                          <div className="bg-emerald-50 border border-emerald-300 p-3 rounded space-y-1.5">
                            <div className="flex items-center justify-between text-emerald-900 font-extrabold text-xs">
                              <span className="flex items-center gap-1">
                                <Award className="w-4 h-4 text-emerald-600" />
                                <span>Marks Awarded:</span>
                              </span>
                              <span className="font-mono text-sm">
                                {mySub.marks_awarded} / {assign.total_marks} (
                                {Math.round(((mySub.marks_awarded || 0) / Math.max(1, assign.total_marks)) * 100)}
                                %)
                              </span>
                            </div>
                            {mySub.faculty_feedback && (
                              <div className="text-[11px] text-slate-700 bg-white/80 p-2 rounded border border-emerald-200">
                                <span className="font-bold text-slate-900 block text-[10px] uppercase">
                                  Faculty Evaluation Feedback:
                                </span>
                                "{mySub.faculty_feedback}"
                              </div>
                            )}
                          </div>
                        )}

                        {isResubmitReq && mySub?.faculty_feedback && (
                          <div className="bg-rose-50 border border-rose-300 p-2.5 rounded text-[11px] text-rose-900">
                            <strong className="block text-[10px] uppercase">Resubmission Requested by Faculty:</strong>
                            "{mySub.faculty_feedback}"
                          </div>
                        )}

                        {/* Upload / Resubmit Button */}
                        {(!mySub || isResubmitReq || (!isGraded && assign.allow_resubmission !== false)) && (
                          <button
                            type="button"
                            data-testid={`open-pdf-upload-btn-${assign.id}`}
                            onClick={() => {
                              setSelectedAssignmentForSubmit(assign);
                              setSelectedPdfFile(null);
                              setSelectedFilesList([]);
                              setFileValidationError(null);
                              if (localPdfPreviewUrl) {
                                URL.revokeObjectURL(localPdfPreviewUrl);
                                setLocalPdfPreviewUrl(null);
                              }
                              setSubmitText(mySub?.submission_text || '');
                            }}
                            className="w-full px-4 py-2 bg-[#6B1D2F] hover:bg-[#4F1220] text-white font-bold text-xs rounded shadow flex items-center justify-center gap-1.5 border border-red-800 transition"
                          >
                            <Upload className="w-4 h-4 text-[#C59B27]" />
                            <span>
                              {mySub
                                ? 'Upload Revised Files (v' + ((mySub.version || 1) + 1) + ')'
                                : assign.allow_multiple_files
                                ? `Upload Files (Up to ${assign.max_files || 3})`
                                : 'Upload File Submission'}
                            </span>
                          </button>
                        )}
                      </div>
                    )}
                  </div>
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* ===================== FACULTY CREATE / EDIT ASSIGNMENT MODAL ===================== */}
      {isCreateModalOpen && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-lg shadow-2xl border-2 border-[#C59B27] max-w-xl w-full overflow-hidden my-8">
            <div className="bg-[#1B2A4A] text-white px-5 py-3.5 flex items-center justify-between border-b-2 border-[#C59B27]">
              <h3 className="font-bold text-sm">
                {editingAssignment ? 'Edit Course Assignment' : 'Create & Publish New Course Assignment'}
              </h3>
              <button
                onClick={() => setIsCreateModalOpen(false)}
                className="text-slate-300 hover:text-white font-bold"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSaveAssignment} className="p-5 space-y-3.5 text-xs text-slate-700">
              {/* Target B.Tech Year, Section, Subject & Student Group */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 bg-slate-50 p-3 rounded border border-slate-200">
                <div>
                  <label className="block font-bold text-slate-800 mb-1">B.Tech Academic Year *</label>
                  <select
                    value={formAcademicYear}
                    onChange={(e) => setFormAcademicYear(e.target.value)}
                    className="w-full border border-slate-300 rounded px-2.5 py-1.5 font-semibold bg-white"
                  >
                    <option value="1st Year">B.Tech 1st Year</option>
                    <option value="2nd Year">B.Tech 2nd Year</option>
                    <option value="3rd Year">B.Tech 3rd Year</option>
                    <option value="4th Year">B.Tech 4th Year</option>
                  </select>
                </div>
                <div>
                  <label className="block font-bold text-slate-800 mb-1">Target Section *</label>
                  <select
                    value={formTargetSection}
                    onChange={(e) => setFormTargetSection(e.target.value)}
                    className="w-full border border-slate-300 rounded px-2.5 py-1.5 font-semibold bg-white"
                  >
                    <option value="Sec-A">Section A (Sec-A)</option>
                    <option value="Sec-B">Section B (Sec-B)</option>
                    <option value="Sec-C">Section C (Sec-C)</option>
                    <option value="All Sections">All Sections</option>
                  </select>
                </div>
                <div>
                  <label className="block font-bold text-slate-800 mb-1">Student Group / Batch *</label>
                  <select
                    value={formStudentGroup}
                    onChange={(e) => setFormStudentGroup(e.target.value)}
                    className="w-full border border-slate-300 rounded px-2.5 py-1.5 font-semibold bg-white"
                  >
                    <option value="All Students">All Enrolled Students</option>
                    <option value="Lab Batch G1">Lab Batch G1</option>
                    <option value="Lab Batch G2">Lab Batch G2</option>
                    <option value="Capstone Project Group">Capstone Project Group</option>
                    <option value="Honors / Research Group">Honors / Research Group</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block font-bold text-slate-800 mb-1">Subject / Course *</label>
                <select
                  value={formCourseId}
                  disabled={!!editingAssignment}
                  onChange={(e) => {
                    const cid = Number(e.target.value);
                    setFormCourseId(cid);
                    const found = courses.find((c) => c.id === cid);
                    if (found) {
                      const sem = found.semester || 6;
                      setFormAcademicYear(
                        sem <= 2 ? '1st Year' : sem <= 4 ? '2nd Year' : sem <= 6 ? '3rd Year' : '4th Year'
                      );
                      if (found.section) setFormTargetSection(found.section);
                    }
                  }}
                  className="w-full border border-slate-300 rounded px-2.5 py-2 font-medium bg-slate-50 disabled:opacity-60"
                >
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>
                      [{c.code}] {c.name} (Sem {c.semester} • {c.section || 'Sec-A'})
                    </option>
                  ))}
                </select>
              </div>

              {/* Dynamic Allowed File Formats & Single vs Multi-File Controls */}
              <div className="bg-slate-50 p-3 rounded border border-slate-200 space-y-2.5">
                <div className="flex items-center justify-between">
                  <label className="font-bold text-slate-800">
                    Required / Allowed Submission File Formats *
                  </label>
                  <span className="text-[10px] font-mono text-indigo-700 bg-indigo-50 px-2 py-0.5 rounded border border-indigo-200">
                    Selected: {formAllowedFormats.join(', ')}
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {[
                    { id: 'PDF', label: 'PDF (.pdf)' },
                    { id: 'DOCX', label: 'Word (.doc/.docx)' },
                    { id: 'ZIP', label: 'Archive (.zip/.rar/.7z)' },
                    { id: 'PPTX', label: 'Slides (.ppt/.pptx)' },
                    { id: 'IMAGES', label: 'Images (.png/.jpg)' },
                    { id: 'XLSX', label: 'Excel/CSV (.xlsx/.csv)' },
                    { id: 'CODE', label: 'Source Code (.py/.cpp/.c/.ipynb)' },
                    { id: 'ANY', label: '✨ Any Format (Unrestricted)' },
                  ].map((fmt) => {
                    const active = formAllowedFormats.includes(fmt.id);
                    return (
                      <button
                        key={fmt.id}
                        type="button"
                        onClick={() => toggleAllowedFormat(fmt.id)}
                        className={`px-2.5 py-1 rounded text-[11px] font-semibold border transition ${
                          active
                            ? 'bg-[#1B2A4A] text-amber-300 border-[#1B2A4A]'
                            : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-100'
                        }`}
                      >
                        {active ? '✓ ' : ''}{fmt.label}
                      </button>
                    );
                  })}
                </div>

                <div className="pt-2 border-t border-slate-200 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <span className="font-bold text-slate-800">Upload Mode:</span>
                    <label className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="radio"
                        name="uploadMode"
                        checked={!formAllowMultipleFiles}
                        onChange={() => {
                          setFormAllowMultipleFiles(false);
                          setFormMaxFiles(1);
                        }}
                      />
                      <span>Single File Only</span>
                    </label>
                    <label className="inline-flex items-center gap-1.5 cursor-pointer">
                      <input
                        type="radio"
                        name="uploadMode"
                        checked={formAllowMultipleFiles}
                        onChange={() => {
                          setFormAllowMultipleFiles(true);
                          if (formMaxFiles < 2) setFormMaxFiles(4);
                        }}
                      />
                      <span className="font-semibold text-[#6B1D2F]">Allow Multiple Files</span>
                    </label>
                  </div>

                  {formAllowMultipleFiles && (
                    <div className="flex items-center gap-1.5">
                      <span className="text-[11px] font-semibold text-slate-700">Max Files Allowed:</span>
                      <input
                        type="number"
                        min={2}
                        max={10}
                        value={formMaxFiles}
                        onChange={(e) => setFormMaxFiles(Number(e.target.value))}
                        className="w-16 border border-slate-300 rounded px-2 py-1 font-mono bg-white text-center font-bold"
                      />
                    </div>
                  )}
                </div>
              </div>

              <div>
                <label className="block font-bold text-slate-800 mb-1">Assignment Title *</label>
                <input
                  type="text"
                  data-testid="assignment-title-input"
                  value={formTitle}
                  onChange={(e) => setFormTitle(e.target.value)}
                  placeholder="e.g. Assignment 3: Raft Consensus Leader Election Proof & Simulation"
                  className="w-full border border-slate-300 rounded px-2.5 py-2"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-slate-800 mb-1">Problem Statement & Description *</label>
                <textarea
                  rows={3}
                  data-testid="assignment-desc-input"
                  value={formDesc}
                  onChange={(e) => setFormDesc(e.target.value)}
                  placeholder="Detailed problem statement, deliverables, and evaluation criteria..."
                  className="w-full border border-slate-300 rounded px-2.5 py-2"
                  required
                />
              </div>

              <div>
                <label className="block font-bold text-slate-800 mb-1">
                  Formatting & Submission Instructions
                </label>
                <textarea
                  rows={2}
                  value={formInstructions}
                  onChange={(e) => setFormInstructions(e.target.value)}
                  placeholder="Step-by-step instructions for preparing the PDF report..."
                  className="w-full border border-slate-300 rounded px-2.5 py-2"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block font-bold text-slate-800 mb-1">Submission Deadline *</label>
                  <input
                    type="text"
                    data-testid="assignment-due-input"
                    value={formDueDate}
                    onChange={(e) => setFormDueDate(e.target.value)}
                    placeholder="2026-12-30 23:59"
                    className="w-full border border-slate-300 rounded px-2.5 py-2 font-mono"
                    required
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-800 mb-1">Maximum Marks *</label>
                  <input
                    type="number"
                    min={1}
                    max={500}
                    value={formMarks}
                    onChange={(e) => setFormMarks(Number(e.target.value))}
                    className="w-full border border-slate-300 rounded px-2.5 py-2 font-mono"
                    required
                  />
                </div>
                <div>
                  <label className="block font-bold text-slate-800 mb-1">Max PDF Size (MB)</label>
                  <input
                    type="number"
                    min={1}
                    max={50}
                    value={formMaxSizeMb}
                    onChange={(e) => setFormMaxSizeMb(Number(e.target.value))}
                    className="w-full border border-slate-300 rounded px-2.5 py-2 font-mono"
                  />
                </div>
              </div>

              <div className="flex items-center justify-between bg-slate-50 p-2.5 rounded border border-slate-200">
                <div>
                  <div className="font-bold text-slate-800">Allow PDF Resubmissions Before Grading</div>
                  <div className="text-[10px] text-slate-500">
                    Retains version history while allowing students to upload updated PDF versions prior to evaluation.
                  </div>
                </div>
                <input
                  type="checkbox"
                  checked={formAllowResubmit}
                  onChange={(e) => setFormAllowResubmit(e.target.checked)}
                  className="w-4 h-4 rounded text-[#1B2A4A]"
                />
              </div>

              <div>
                <label className="block font-bold text-slate-800 mb-1">
                  Reference Document / Problem Sheet (Optional PDF, DOCX, PPTX, or ZIP)
                </label>
                <input
                  type="file"
                  accept=".pdf,.doc,.docx,.ppt,.pptx,.zip"
                  onChange={(e) => setFormReferenceFile(e.target.files?.[0] || null)}
                  className="w-full text-xs border border-slate-300 rounded p-1.5 bg-slate-50"
                />
              </div>

              <div className="pt-3 flex justify-end gap-2 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setIsCreateModalOpen(false)}
                  className="px-3.5 py-2 bg-slate-200 text-slate-700 font-semibold rounded hover:bg-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  data-testid="publish-assignment-submit-btn"
                  disabled={savingAssignment}
                  className="px-4 py-2 bg-[#6B1D2F] text-white font-bold rounded shadow hover:bg-[#4F1220] transition disabled:opacity-50"
                >
                  {savingAssignment
                    ? 'Saving...'
                    : editingAssignment
                    ? 'Save Changes'
                    : 'Publish Assignment'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ===================== STUDENT UPLOAD PDF SUBMISSION MODAL ===================== */}
      {selectedAssignmentForSubmit && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4 overflow-y-auto">
          <div className="bg-white rounded-lg shadow-2xl border-2 border-[#C59B27] max-w-2xl w-full overflow-hidden my-8">
            <div className="bg-[#6B1D2F] text-white px-5 py-3.5 flex items-center justify-between border-b-2 border-[#C59B27]">
              <div>
                <h3 className="font-bold text-sm flex items-center gap-2">
                  <FileUp className="w-4 h-4 text-[#C59B27]" />
                  <span>Upload PDF Assignment Submission: {selectedAssignmentForSubmit.title}</span>
                </h3>
                <p className="text-[11px] text-amber-200 mt-0.5">
                  Course: {selectedAssignmentForSubmit.course?.code} • Max Marks:{' '}
                  {selectedAssignmentForSubmit.total_marks} • Due: {selectedAssignmentForSubmit.due_date}
                </p>
              </div>
              <button
                onClick={() => setSelectedAssignmentForSubmit(null)}
                className="text-white font-bold text-base"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleStudentSubmitPdf} className="p-5 space-y-4 text-xs text-slate-700">
              {/* Assignment Format & Multi-File Rules Banner */}
              <div className="bg-slate-50 border border-slate-200 rounded p-3 flex flex-wrap items-center justify-between gap-2 text-[11px]">
                <div>
                  <span className="font-bold text-slate-800">Target Class:</span>{' '}
                  <span className="font-mono text-[#1B2A4A] font-bold">
                    B.Tech {selectedAssignmentForSubmit.academic_year || '3rd Year'} •{' '}
                    {selectedAssignmentForSubmit.target_section || 'Sec-A'} •{' '}
                    {selectedAssignmentForSubmit.student_group || 'All Students'}
                  </span>
                </div>
                <div>
                  <span className="font-bold text-slate-800">Allowed Formats:</span>{' '}
                  <span className="font-mono text-[#6B1D2F] font-bold">
                    {(selectedAssignmentForSubmit.allowed_formats || 'PDF').replace(/,/g, ', ')}
                  </span>{' '}
                  •{' '}
                  <span className="font-semibold text-slate-700">
                    {selectedAssignmentForSubmit.allow_multiple_files
                      ? `Up to ${selectedAssignmentForSubmit.max_files || 3} files`
                      : 'Single file'}
                  </span>
                </div>
              </div>

              {/* Drag and Drop File(s) Upload Zone */}
              <div>
                <label className="block font-bold text-slate-800 mb-1.5">
                  Select Assignment File{selectedAssignmentForSubmit.allow_multiple_files ? '(s)' : ''} (
                  {getAllowedExtensionsForFormats(selectedAssignmentForSubmit.allowed_formats).label}) *
                </label>

                <div
                  onDragOver={(e) => {
                    e.preventDefault();
                    setIsDraggingFile(true);
                  }}
                  onDragLeave={() => setIsDraggingFile(false)}
                  onDrop={(e) => {
                    e.preventDefault();
                    setIsDraggingFile(false);
                    handleSelectSubmissionFiles(
                      e.dataTransfer.files,
                      selectedAssignmentForSubmit
                    );
                  }}
                  onClick={() => fileInputRef.current?.click()}
                  className={`border-2 border-dashed rounded-lg p-5 text-center cursor-pointer transition ${
                    isDraggingFile
                      ? 'border-[#6B1D2F] bg-red-50/40'
                      : selectedFilesList.length > 0
                      ? 'border-emerald-500 bg-emerald-50/30'
                      : 'border-slate-300 bg-slate-50 hover:border-[#1B2A4A] hover:bg-slate-100/70'
                  }`}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    data-testid="student-pdf-file-input"
                    multiple={Boolean(selectedAssignmentForSubmit.allow_multiple_files)}
                    accept={getAllowedExtensionsForFormats(selectedAssignmentForSubmit.allowed_formats).acceptAttr}
                    onChange={(e) =>
                      handleSelectSubmissionFiles(
                        e.target.files,
                        selectedAssignmentForSubmit
                      )
                    }
                    className="hidden"
                  />

                  {selectedFilesList.length > 0 ? (
                    <div className="space-y-1.5">
                      <CheckCircle2 className="w-8 h-8 text-emerald-600 mx-auto" />
                      <div className="font-mono font-bold text-sm text-emerald-950">
                        {selectedFilesList.length === 1
                          ? selectedFilesList[0].name
                          : `${selectedFilesList.length} Files Selected for Submission`}
                      </div>
                      <div className="text-[11px] text-emerald-800 font-mono">
                        Total Size:{' '}
                        {formatBytes(selectedFilesList.reduce((acc, f) => acc + f.size, 0))}
                      </div>
                      <div className="text-[10px] text-slate-500 underline pt-1">
                        {selectedAssignmentForSubmit.allow_multiple_files
                          ? 'Click or drag more files to add to this submission'
                          : 'Click or drag another file to replace'}
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-1.5">
                      <Upload className="w-8 h-8 text-[#1B2A4A] mx-auto" />
                      <div className="font-bold text-slate-800 text-xs">
                        Drag & drop your file{selectedAssignmentForSubmit.allow_multiple_files ? '(s)' : ''} here, or{' '}
                        <span className="text-[#6B1D2F] underline">browse from device</span>
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Accepted Format:{' '}
                        <strong>
                          {(selectedAssignmentForSubmit.allowed_formats || 'PDF').replace(/,/g, ', ')}
                        </strong>
                      </div>
                    </div>
                  )}
                </div>

                {/* Selected Multi-File List with Remove Button */}
                {selectedFilesList.length > 0 && (
                  <div className="mt-2 space-y-1">
                    {selectedFilesList.map((f, idx) => (
                      <div
                        key={`${f.name}-${idx}`}
                        className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded px-2.5 py-1.5 text-[11px] font-mono"
                      >
                        <span className="truncate text-slate-800 font-semibold">
                          {idx + 1}. {f.name} ({formatBytes(f.size)})
                        </span>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            removeSelectedFileAt(idx);
                          }}
                          className="text-red-600 hover:underline font-bold ml-2 shrink-0"
                        >
                          Remove ✕
                        </button>
                      </div>
                    ))}
                  </div>
                )}

                {fileValidationError && (
                  <div
                    data-testid="pdf-validation-error"
                    className="mt-2 p-2.5 bg-red-50 border border-red-300 text-red-800 rounded flex items-center gap-2 text-xs font-semibold"
                  >
                    <AlertCircle className="w-4 h-4 text-red-600 shrink-0" />
                    <span>{fileValidationError}</span>
                  </div>
                )}
              </div>

              {/* Embedded Local PDF Preview before submitting */}
              {localPdfPreviewUrl && (
                <div className="border border-slate-300 rounded overflow-hidden bg-slate-900">
                  <div className="bg-[#121C33] text-white px-3 py-1.5 text-[11px] font-mono flex items-center justify-between">
                    <span>Selected PDF Preview — {selectedPdfFile?.name}</span>
                    <span className="text-emerald-400">Ready to Upload</span>
                  </div>
                  <iframe
                    src={localPdfPreviewUrl}
                    title="Selected PDF Preview"
                    className="w-full h-56 bg-white"
                  />
                </div>
              )}

              <div>
                <label className="block font-bold text-slate-800 mb-1">
                  Submission Summary / Notes for Faculty (Optional)
                </label>
                <textarea
                  rows={2}
                  data-testid="student-submission-notes"
                  value={submitText}
                  onChange={(e) => setSubmitText(e.target.value)}
                  placeholder="Add any implementation notes, assumptions, or test summary for your evaluator..."
                  className="w-full border border-slate-300 rounded px-2.5 py-2"
                />
              </div>

              <div className="pt-3 flex items-center justify-between border-t border-slate-200">
                <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
                  <ShieldCheck className="w-4 h-4 text-emerald-600" />
                  <span>SHA-256 checksum & PDF signature verified on upload</span>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setSelectedAssignmentForSubmit(null)}
                    className="px-3.5 py-2 bg-slate-200 text-slate-700 font-semibold rounded hover:bg-slate-300"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    data-testid="confirm-pdf-upload-btn"
                    disabled={submittingWork || selectedFilesList.length === 0}
                    className="px-4 py-2 bg-[#6B1D2F] text-white font-bold rounded shadow hover:bg-[#4F1220] transition disabled:opacity-50 flex items-center gap-1.5"
                  >
                    <Upload className="w-3.5 h-3.5 text-[#C59B27]" />
                    <span>
                      {submittingWork
                        ? 'Uploading File(s)...'
                        : `Upload & Submit (${selectedFilesList.length || 1} File${
                            selectedFilesList.length > 1 ? 's' : ''
                          })`}
                    </span>
                  </button>
                </div>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ===================== FACULTY SUBMISSIONS & ROSTER REVIEW MODAL ===================== */}
      {selectedAssignmentForReview && (
        <div className="fixed inset-0 z-50 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-2xl border-2 border-[#1B2A4A] max-w-4xl w-full max-h-[88vh] flex flex-col overflow-hidden">
            <div className="bg-[#1B2A4A] text-white px-5 py-3.5 flex items-center justify-between border-b-2 border-[#C59B27] shrink-0">
              <div>
                <h3 className="font-bold text-sm">
                  Submissions & Class Roster: {selectedAssignmentForReview.title}
                </h3>
                <p className="text-[11px] text-amber-300 mt-0.5">
                  Course: [{selectedAssignmentForReview.course?.code}]{' '}
                  {selectedAssignmentForReview.course?.name} • Max Marks:{' '}
                  {selectedAssignmentForReview.total_marks} • Due:{' '}
                  {selectedAssignmentForReview.due_date}
                </p>
              </div>
              <button
                onClick={() => setSelectedAssignmentForReview(null)}
                className="text-slate-300 hover:text-white font-bold text-lg"
              >
                ✕
              </button>
            </div>

            {/* Roster Batch Filter & Sort Bar inside Review Modal */}
            <div className="px-4 py-2.5 bg-white border-b border-slate-200 shrink-0">
              <YearBatchFilterBar
                selectedYear={null}
                onYearChange={() => {}}
                showYearSelector={false}
                lockedYear={selectedAssignmentForReview.course?.academic_year ?? null}
                selectedBatch={reviewBatch}
                onBatchChange={setReviewBatch}
                searchQuery={reviewSearch}
                onSearchChange={setReviewSearch}
                searchPlaceholder="Filter students by Roll No (e.g. 26CS1001), Name, or Batch..."
                sortBy={reviewSortBy}
                onSortByChange={setReviewSortBy}
                sortOrder={reviewSortOrder}
                onSortOrderChange={setReviewSortOrder}
                sortOptions={[
                  { value: 'identifier', label: 'Roll Number' },
                  { value: 'name', label: 'Student Name' },
                  { value: 'status', label: 'Submission Status' },
                  { value: 'marks', label: 'Marks Awarded' },
                  { value: 'batch', label: 'Batch Code' },
                ]}
                resultCount={rosterOverview?.total_enrolled ?? submissionsList.length}
                resultLabel="Students"
                compact
              />
            </div>

            {/* Roster KPI Strip & Sub-tabs */}
            {rosterOverview && (
              <div className="bg-slate-50 border-b border-slate-200 px-5 py-2.5 flex flex-wrap items-center justify-between gap-3 text-xs shrink-0">
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setReviewTab('SUBMITTED')}
                    className={`px-3 py-1 rounded font-bold transition ${
                      reviewTab === 'SUBMITTED'
                        ? 'bg-[#1B2A4A] text-white'
                        : 'bg-white text-slate-700 border border-slate-300'
                    }`}
                  >
                    Submitted PDFs ({rosterOverview.submitted_count})
                  </button>
                  <button
                    type="button"
                    onClick={() => setReviewTab('MISSING')}
                    className={`px-3 py-1 rounded font-bold transition ${
                      reviewTab === 'MISSING'
                        ? 'bg-[#6B1D2F] text-white'
                        : 'bg-white text-slate-700 border border-slate-300'
                    }`}
                  >
                    Not Submitted ({rosterOverview.missing_count})
                  </button>
                </div>

                <div className="flex items-center gap-4 text-[11px] font-mono text-slate-600">
                  <span>Enrolled: <strong>{rosterOverview.total_enrolled}</strong></span>
                  <span>Late: <strong className="text-amber-700">{rosterOverview.late_count}</strong></span>
                  <span>Evaluated: <strong className="text-emerald-700">{rosterOverview.evaluated_count}</strong></span>
                </div>
              </div>
            )}

            <div className="p-4 overflow-y-auto flex-1 space-y-3">
              {loadingSubmissions ? (
                <div className="p-8 text-center text-xs text-slate-500">
                  Loading student PDF submissions...
                </div>
              ) : reviewTab === 'MISSING' && rosterOverview ? (
                rosterOverview.students.filter((s) => !s.has_submitted).length === 0 ? (
                  <div className="p-8 text-center text-xs text-emerald-700 font-semibold">
                    All enrolled students have submitted their assignment PDFs!
                  </div>
                ) : (
                  <div className="divide-y divide-slate-200 border border-slate-200 rounded">
                    {rosterOverview.students
                      .filter((s) => !s.has_submitted)
                      .map((item) => (
                        <div
                          key={item.student.id}
                          className="p-3 flex items-center justify-between text-xs bg-white hover:bg-slate-50"
                        >
                          <div>
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="font-bold text-slate-900">{item.student.name}</span>
                              {item.student.academic_year && (
                                <span className="px-1.5 py-0.2 bg-[#1B2A4A] text-white rounded text-[9px] font-bold">
                                  Y{item.student.academic_year}
                                </span>
                              )}
                              {item.student.batch && (
                                <span className="px-1.5 py-0.2 bg-amber-100 text-amber-900 border border-amber-300 rounded font-mono text-[9px] font-extrabold">
                                  {item.student.batch}
                                </span>
                              )}
                            </div>
                            <div className="text-[10px] font-mono text-slate-500">
                              {item.student.identifier} • {item.student.email}
                            </div>
                          </div>
                          <span className="px-2 py-0.5 rounded bg-rose-50 text-rose-800 border border-rose-200 font-mono text-[10px] font-bold">
                            NOT SUBMITTED
                          </span>
                        </div>
                      ))}
                  </div>
                )
              ) : submissionsList.length === 0 ? (
                <div className="p-8 text-center text-xs text-slate-500">
                  No student PDF submissions have been uploaded yet.
                </div>
              ) : (
                submissionsList.map((sub) => {
                  const isEvaluated = ['GRADED', 'EVALUATED'].includes(sub.status);
                  const filename = sub.original_filename || sub.attachment_name || `submission_${sub.id}.pdf`;

                  return (
                    <div
                      key={sub.id}
                      data-testid={`submission-row-${sub.id}`}
                      className="p-4 rounded border border-slate-200 bg-slate-50/70 hover:bg-white transition flex flex-col md:flex-row items-start md:items-center justify-between gap-4 text-xs"
                    >
                      <div className="space-y-1.5 flex-1 min-w-0">
                        <div className="flex items-center gap-2 flex-wrap">
                          <span className="font-bold text-slate-900 text-sm">
                            {sub.student?.name || `Student #${sub.student_id}`}
                          </span>
                          <span className="font-mono text-[10px] bg-blue-100 text-blue-900 px-1.5 py-0.2 rounded border border-blue-200 font-bold">
                            {sub.student?.identifier}
                          </span>
                          {sub.student?.academic_year && (
                            <span className="px-1.5 py-0.2 bg-[#1B2A4A] text-white rounded text-[9px] font-bold">
                              Y{sub.student.academic_year}
                            </span>
                          )}
                          {sub.student?.batch && (
                            <span className="px-1.5 py-0.2 bg-amber-100 text-amber-900 border border-amber-300 rounded font-mono text-[9px] font-extrabold">
                              {sub.student.batch}
                            </span>
                          )}
                          <span className="font-mono text-[10px] bg-slate-200 text-slate-800 px-1.5 py-0.2 rounded font-semibold">
                            v{sub.version || 1}
                          </span>
                          {(sub.is_late || sub.status === 'LATE') && (
                            <span className="font-mono text-[10px] bg-amber-100 text-amber-900 px-1.5 py-0.2 rounded border border-amber-300 font-bold">
                              LATE SUBMISSION
                            </span>
                          )}
                          <span
                            className={`font-mono text-[10px] px-1.5 py-0.2 rounded font-bold border ${
                              isEvaluated
                                ? 'bg-emerald-100 text-emerald-900 border-emerald-300'
                                : sub.status === 'RESUBMISSION_REQUIRED'
                                ? 'bg-rose-100 text-rose-900 border-rose-300'
                                : 'bg-slate-100 text-slate-700 border-slate-300'
                            }`}
                          >
                            {sub.status}
                          </span>
                        </div>

                        {sub.submission_text && (
                          <p className="text-[11px] text-slate-600 italic">
                            "{sub.submission_text}"
                          </p>
                        )}

                        <div className="flex items-center gap-3 flex-wrap text-[11px] text-slate-600 font-mono pt-0.5">
                          <span className="flex items-center gap-1 text-slate-900 font-bold">
                            <FileText className="w-3.5 h-3.5 text-[#6B1D2F]" />
                            <span>{filename}</span>
                          </span>
                          {sub.submitted_files && sub.submitted_files.length > 1 && (
                            <span className="bg-indigo-100 text-indigo-900 px-1.5 py-0.2 rounded font-bold text-[10px]">
                              {sub.submitted_files.length} Files Attached
                            </span>
                          )}
                          {sub.submitted_at && (
                            <span>
                              • Submitted: {new Date(sub.submitted_at).toLocaleString()}
                            </span>
                          )}
                        </div>

                        {sub.submitted_files && sub.submitted_files.length > 1 && (
                          <div className="flex flex-wrap gap-1.5 pt-1">
                            {sub.submitted_files.map((sf) => (
                              <button
                                key={sf.index}
                                type="button"
                                onClick={() =>
                                  handleDownloadPdf(
                                    sf.download_url || `${sub.file_download_url}?file_index=${sf.index}`,
                                    sf.original_filename
                                  )
                                }
                                className="px-2 py-0.5 bg-white hover:bg-slate-100 border border-slate-300 rounded text-[10px] font-mono text-slate-800 flex items-center gap-1"
                              >
                                <Download className="w-2.5 h-2.5 text-[#6B1D2F]" />
                                <span>
                                  {sf.index + 1}. {sf.original_filename}
                                </span>
                              </button>
                            ))}
                          </div>
                        )}

                        {sub.faculty_feedback && (
                          <div className="text-[11px] text-emerald-900 bg-emerald-50/80 border border-emerald-200 px-2.5 py-1.5 rounded">
                            <strong>Feedback:</strong> {sub.faculty_feedback}
                          </div>
                        )}
                      </div>

                      {/* Right Actions: View PDF / Download PDF / Evaluate */}
                      <div className="flex flex-wrap items-center gap-2 shrink-0 w-full md:w-auto justify-end">
                        {sub.file_download_url && (
                          <>
                            <button
                              type="button"
                              data-testid={`view-pdf-btn-${sub.id}`}
                              onClick={() =>
                                openProtectedPdfViewer(
                                  sub.file_download_url!,
                                  `${sub.student?.name} (${sub.student?.identifier}) — ${selectedAssignmentForReview.title}`,
                                  filename
                                )
                              }
                              className="px-2.5 py-1.5 bg-white hover:bg-slate-100 text-slate-800 border border-slate-300 rounded font-bold text-xs flex items-center gap-1 shadow-2xs"
                            >
                              <Eye className="w-3.5 h-3.5 text-[#1B2A4A]" />
                              <span>View PDF</span>
                            </button>
                            <button
                              type="button"
                              data-testid={`download-pdf-btn-${sub.id}`}
                              onClick={() => handleDownloadPdf(sub.file_download_url!, filename)}
                              className="px-2.5 py-1.5 bg-white hover:bg-slate-100 text-slate-800 border border-slate-300 rounded font-bold text-xs flex items-center gap-1 shadow-2xs"
                            >
                              <Download className="w-3.5 h-3.5 text-[#6B1D2F]" />
                              <span>Download</span>
                            </button>
                          </>
                        )}

                        {role === 'faculty' && (
                          <button
                            type="button"
                            data-testid={`evaluate-sub-btn-${sub.id}`}
                            onClick={() => {
                              setSelectedSubForGrade(sub);
                              setGradeMarks(
                                sub.marks_awarded ?? selectedAssignmentForReview.total_marks
                              );
                              setGradeStatus(isEvaluated ? 'GRADED' : 'GRADED');
                              setGradeFeedback(
                                sub.faculty_feedback ||
                                  'Well-structured PDF report and verified experimental results.'
                              );
                            }}
                            className={`px-3 py-1.5 font-bold text-xs rounded shadow-xs flex items-center gap-1 ${
                              isEvaluated
                                ? 'bg-[#1B2A4A] hover:bg-[#2D3F66] text-white'
                                : 'bg-emerald-700 hover:bg-emerald-800 text-white'
                            }`}
                          >
                            <Award className="w-3.5 h-3.5 text-[#C59B27]" />
                            <span>
                              {isEvaluated
                                ? `Score: ${sub.marks_awarded}/${selectedAssignmentForReview.total_marks} (Edit)`
                                : 'Evaluate & Grade'}
                            </span>
                          </button>
                        )}
                      </div>
                    </div>
                  );
                })
              )}
            </div>
          </div>
        </div>
      )}

      {/* ===================== FACULTY EVALUATE SUBMISSION MODAL ===================== */}
      {selectedSubForGrade && selectedAssignmentForReview && (
        <div className="fixed inset-0 z-60 bg-slate-900/60 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-2xl border-2 border-[#C59B27] max-w-md w-full overflow-hidden">
            <div className="bg-[#1B2A4A] text-white px-4 py-3 flex items-center justify-between border-b-2 border-[#C59B27]">
              <div>
                <h4 className="font-bold text-xs">
                  Evaluate Submission: {selectedSubForGrade.student?.name} (
                  {selectedSubForGrade.student?.identifier})
                </h4>
                <div className="text-[10px] text-amber-300 font-mono">
                  File: {selectedSubForGrade.original_filename || selectedSubForGrade.attachment_name}
                </div>
              </div>
              <button
                onClick={() => setSelectedSubForGrade(null)}
                className="text-slate-300 hover:text-white font-bold"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSaveGrade} className="p-4 space-y-3 text-xs text-slate-700">
              <div>
                <label className="block font-bold text-slate-800 mb-1">Evaluation Status</label>
                <select
                  value={gradeStatus}
                  onChange={(e) => setGradeStatus(e.target.value)}
                  className="w-full border border-slate-300 rounded px-2.5 py-1.5 font-semibold bg-slate-50"
                >
                  <option value="GRADED">Evaluated & Graded (Final)</option>
                  <option value="UNDER_REVIEW">Under Review</option>
                  <option value="RESUBMISSION_REQUIRED">Return for PDF Resubmission</option>
                </select>
              </div>

              {gradeStatus !== 'RESUBMISSION_REQUIRED' && (
                <div>
                  <label className="block font-bold text-slate-800 mb-1">
                    Marks Awarded (Max: {selectedAssignmentForReview.total_marks})
                  </label>
                  <input
                    type="number"
                    data-testid="grade-marks-input"
                    min={0}
                    max={selectedAssignmentForReview.total_marks}
                    value={gradeMarks}
                    onChange={(e) => setGradeMarks(Number(e.target.value))}
                    className="w-full border border-slate-300 rounded px-2.5 py-1.5 font-mono text-sm font-bold text-slate-900"
                    required
                  />
                </div>
              )}

              <div>
                <label className="block font-bold text-slate-800 mb-1">
                  Faculty Evaluation Feedback & Remarks
                </label>
                <textarea
                  rows={3}
                  data-testid="grade-feedback-input"
                  value={gradeFeedback}
                  onChange={(e) => setGradeFeedback(e.target.value)}
                  placeholder="Provide constructive evaluation remarks for the student..."
                  className="w-full border border-slate-300 rounded px-2.5 py-1.5"
                  required
                />
              </div>

              <div className="pt-2 flex justify-end gap-2 border-t border-slate-200">
                <button
                  type="button"
                  onClick={() => setSelectedSubForGrade(null)}
                  className="px-3 py-1.5 bg-slate-200 text-slate-700 font-semibold rounded hover:bg-slate-300"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  data-testid="save-evaluation-btn"
                  disabled={grading}
                  className="px-4 py-1.5 bg-emerald-700 text-white font-bold rounded shadow hover:bg-emerald-800 transition disabled:opacity-50"
                >
                  {grading ? 'Saving...' : 'Save Evaluation'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* ===================== EMBEDDED PROTECTED PDF VIEWER MODAL ===================== */}
      {pdfViewerOpen && (
        <div className="fixed inset-0 z-70 bg-slate-950/75 backdrop-blur-xs flex items-center justify-center p-4">
          <div className="bg-white rounded-lg shadow-2xl border-2 border-[#C59B27] max-w-5xl w-full h-[88vh] flex flex-col overflow-hidden">
            <div className="bg-[#121C33] text-white px-4 py-3 flex items-center justify-between border-b-2 border-[#C59B27] shrink-0">
              <div className="min-w-0">
                <h4 className="font-bold text-xs md:text-sm truncate">{pdfViewerTitle}</h4>
                <div className="text-[10px] text-amber-300 font-mono truncate">
                  {pdfViewerFilename} • Authenticated ERP Document Stream
                </div>
              </div>
              <div className="flex items-center gap-2 shrink-0">
                <button
                  type="button"
                  onClick={() => handleDownloadPdf(pdfViewerApiUrl, pdfViewerFilename)}
                  className="px-3 py-1.5 bg-[#6B1D2F] hover:bg-[#4F1220] text-white font-bold text-xs rounded flex items-center gap-1.5 border border-red-800"
                >
                  <Download className="w-3.5 h-3.5 text-[#C59B27]" />
                  <span>Download PDF</span>
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setPdfViewerOpen(false);
                    if (pdfViewerBlobUrl) {
                      URL.revokeObjectURL(pdfViewerBlobUrl);
                      setPdfViewerBlobUrl(null);
                    }
                  }}
                  className="p-1.5 text-slate-300 hover:text-white font-bold"
                >
                  <X className="w-5 h-5" />
                </button>
              </div>
            </div>

            <div className="flex-1 bg-slate-800 flex items-center justify-center overflow-hidden">
              {loadingPdfViewer ? (
                <div className="text-center text-white text-xs space-y-2">
                  <div className="w-8 h-8 border-2 border-amber-400 border-t-transparent rounded-full animate-spin mx-auto" />
                  <div>Decrypting & loading authorized PDF stream...</div>
                </div>
              ) : pdfViewerError ? (
                <div className="bg-red-950/90 border border-red-500 text-red-100 p-6 rounded max-w-md text-center space-y-2 text-xs">
                  <AlertCircle className="w-8 h-8 text-red-400 mx-auto" />
                  <div className="font-bold text-sm">PDF Access Restricted or Failed</div>
                  <div>{pdfViewerError}</div>
                </div>
              ) : pdfViewerBlobUrl ? (
                <iframe
                  src={pdfViewerBlobUrl}
                  title={pdfViewerTitle}
                  className="w-full h-full bg-white"
                />
              ) : null}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
