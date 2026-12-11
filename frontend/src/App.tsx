import React, { useState, useEffect, useCallback } from 'react';
import { ArrowLeft, Home, ChevronRight } from 'lucide-react';
import { AuthProvider, useAuth } from './context/AuthContext';
import { Login } from './pages/Login';
import { Header } from './components/Header';
import { Sidebar } from './components/Sidebar';
import { StudentDashboard } from './pages/StudentDashboard';
import { FacultyDashboard } from './pages/FacultyDashboard';
import { AdminDashboard } from './pages/AdminDashboard';
import { FacultyDirectoryPage } from './pages/FacultyDirectoryPage';
import { MyAppointmentsPage } from './pages/MyAppointmentsPage';
import { ManageSlotsPage } from './pages/ManageSlotsPage';
import { CampusNoticesPage } from './pages/CampusNoticesPage';
import { StudentRosterPage } from './pages/StudentRosterPage';
import { DailySchedulePage } from './pages/DailySchedulePage';
import { FacultyAttendancePage } from './pages/FacultyAttendancePage';
import { StudentAttendancePage } from './pages/StudentAttendancePage';
import { SubmissionsPage } from './pages/SubmissionsPage';
import { CommunicationBridgePage } from './pages/CommunicationBridgePage';
import { FacultyHRPortalPage } from './pages/FacultyHRPortalPage';
import { GradebookPage } from './pages/GradebookPage';
import { AcademicCalendarPage } from './pages/AcademicCalendarPage';
import { StudentProfilePage } from './pages/StudentProfilePage';
import { CampusGuardSOCPage } from './pages/CampusGuardSOCPage';
import { api } from './services/api';

const TAB_LABELS: Record<string, string> = {
  dashboard: 'Portal Dashboard',
  'student-profile': 'My Academic Profile',
  calendar: 'Academic Calendar',
  gradebook: 'Gradebook & Assessments',
  'daily-schedule': 'Timetable & Schedule',
  attendance: 'Attendance Management',
  submissions: 'Assignments & Submissions',
  communication: 'Communication Bridge',
  'outlook-mail': 'Microsoft Outlook Mail & Contacts',
  book: 'Book Faculty Slot',
  'faculty-directory': 'Faculty Directory & Cabins',
  'my-appointments': 'Appointments & Consultations',
  'manage-slots': 'Office Hours & Availability',
  'faculty-hr': 'Faculty Attendance & HR',
  'student-roster': 'Student Enrollment Records',
  'campus-guard': 'Campus Guard Sentinel SOC',
  notices: 'Campus Circulars & Notices',
};

const MainLayout: React.FC = () => {
  const { user, role, isAuthenticated, isLoading } = useAuth();
  const [currentTab, setCurrentTab] = useState<string>('dashboard');
  const [historyStack, setHistoryStack] = useState<string[]>(['dashboard']);

  // Reset to dashboard (or Admin-only /campus-guard direct path) when authenticated user/role changes
  useEffect(() => {
    if (isAuthenticated && user) {
      const wantsSoc =
        window.location.pathname.replace(/\/+$/, '') === '/campus-guard' ||
        window.location.hash === '#campus-guard';
      const initialTab = wantsSoc && role === 'admin' ? 'campus-guard' : 'dashboard';
      setCurrentTab(initialTab);
      setHistoryStack(initialTab === 'dashboard' ? ['dashboard'] : ['dashboard', initialTab]);
      window.history.replaceState({ tab: initialTab }, '', `#${initialTab}`);
    }
  }, [isAuthenticated, user?.id, role]);

  // Integrate with laptop / browser Back & Forward buttons (Alt+Left, trackpad swipe, browser Back)
  useEffect(() => {
    if (!isAuthenticated) return;

    const handlePopState = (event: PopStateEvent) => {
      const targetTab =
        (event.state && typeof event.state.tab === 'string' && event.state.tab) ||
        window.location.hash.replace(/^#/, '') ||
        'dashboard';

      setCurrentTab(targetTab);
      setHistoryStack((prev) => {
        if (prev.length > 1 && prev[prev.length - 2] === targetTab) {
          return prev.slice(0, -1);
        }
        return [targetTab];
      });
      window.scrollTo({ top: 0, behavior: 'smooth' });
      window.postMessage(
        { type: 'CAMPUS_GUARD_TAB_SWITCH', tab: targetTab, label: TAB_LABELS[targetTab] || targetTab },
        '*'
      );
    };

    window.addEventListener('popstate', handlePopState);
    return () => window.removeEventListener('popstate', handlePopState);
  }, [isAuthenticated]);

  const navigateToTab = useCallback(
    (tab: string) => {
      if (!tab || tab === currentTab) return;
      setCurrentTab(tab);
      setHistoryStack((prev) => [...prev, tab]);
      window.history.pushState({ tab }, '', `#${tab}`);
      window.scrollTo({ top: 0, behavior: 'smooth' });
      window.postMessage(
        { type: 'CAMPUS_GUARD_TAB_SWITCH', tab, label: TAB_LABELS[tab] || tab },
        '*'
      );
      api
        .sendCampusGuardTelemetry({
          event: 'NAVIGATION_AUDIT',
          severity: 'INFO',
          vector: 'ZERO-TRUST',
          section: TAB_LABELS[tab] || tab,
          route: `/#${tab}`,
          dwellSeconds: 1,
          details: `Navigated to "${TAB_LABELS[tab] || tab}"`,
          actionTaken: 'TRACKING_DWELL',
        })
        .catch(() => {});
    },
    [currentTab]
  );

  const handleGoBack = useCallback(() => {
    if (historyStack.length > 1) {
      window.history.back();
    } else if (currentTab !== 'dashboard') {
      navigateToTab('dashboard');
    }
  }, [historyStack.length, currentTab, navigateToTab]);

  if (isLoading) {
    return (
      <div className="min-h-screen bg-[#F0F2F5] flex flex-col items-center justify-center space-y-3 text-slate-700">
        <div className="w-10 h-10 border-4 border-[#1B2A4A] border-t-[#C59B27] rounded-full animate-spin"></div>
        <div className="font-bold text-xs uppercase tracking-widest text-[#1B2A4A]">
          Loading Bennett University ERP Gateway...
        </div>
      </div>
    );
  }

  if (!isAuthenticated || !user) {
    return <Login />;
  }

  const renderContent = () => {
    switch (currentTab) {
      case 'dashboard':
        if (role === 'student') return <StudentDashboard onNavigate={navigateToTab} />;
        if (role === 'faculty') return <FacultyDashboard onNavigate={navigateToTab} />;
        return <AdminDashboard onNavigate={navigateToTab} />;

      case 'student-profile':
        if (role === 'student') {
          return <StudentProfilePage onNavigate={navigateToTab} />;
        }
        return role === 'faculty' ? (
          <FacultyDashboard onNavigate={navigateToTab} />
        ) : (
          <AdminDashboard onNavigate={navigateToTab} />
        );

      case 'calendar':
        return <AcademicCalendarPage onNavigate={navigateToTab} />;

      case 'gradebook':
        return <GradebookPage onNavigate={navigateToTab} />;

      case 'daily-schedule':
        return <DailySchedulePage onNavigate={navigateToTab} />;

      case 'attendance':
        if (role === 'faculty' || role === 'admin') {
          return <FacultyAttendancePage onNavigate={navigateToTab} />;
        }
        return <StudentAttendancePage onNavigate={navigateToTab} />;

      case 'submissions':
        return <SubmissionsPage />;

      case 'communication':
        return <CommunicationBridgePage initialView="threads" />;

      case 'outlook-mail':
        return <CommunicationBridgePage initialView="outlook" />;

      case 'book':
      case 'faculty-directory':
        return <FacultyDirectoryPage />;

      case 'my-appointments':
        return <MyAppointmentsPage />;

      case 'manage-slots':
        // Strict RBAC: faculty and admin only
        if (role === 'faculty' || role === 'admin') {
          return <ManageSlotsPage />;
        }
        return <StudentDashboard onNavigate={navigateToTab} />;

      case 'faculty-hr':
        // Strict RBAC: faculty and admin only
        if (role === 'faculty' || role === 'admin') {
          return <FacultyHRPortalPage onNavigate={navigateToTab} />;
        }
        return <StudentDashboard onNavigate={navigateToTab} />;

      case 'student-roster':
        // Strict RBAC: admin only
        if (role === 'admin') {
          return <StudentRosterPage />;
        }
        return role === 'faculty' ? (
          <FacultyDashboard onNavigate={navigateToTab} />
        ) : (
          <StudentDashboard onNavigate={navigateToTab} />
        );

      case 'campus-guard':
        // Strict RBAC: admin ONLY — faculty and students have zero access
        if (role === 'admin') {
          return <CampusGuardSOCPage />;
        }
        return role === 'faculty' ? (
          <FacultyDashboard onNavigate={navigateToTab} />
        ) : (
          <StudentDashboard onNavigate={navigateToTab} />
        );

      case 'notices':
        return <CampusNoticesPage />;

      default:
        if (role === 'student') return <StudentDashboard onNavigate={navigateToTab} />;
        if (role === 'faculty') return <FacultyDashboard onNavigate={navigateToTab} />;
        return <AdminDashboard onNavigate={navigateToTab} />;
    }
  };

  const previousTab = historyStack.length > 1 ? historyStack[historyStack.length - 2] : 'dashboard';
  const previousLabel = TAB_LABELS[previousTab] || 'Portal Dashboard';

  return (
    <div className="min-h-screen flex flex-col bg-[#F0F2F5]">
      {/* Institutional Top Header Banner */}
      <Header
        onOpenNotices={() => navigateToTab('notices')}
        onNavigateTab={navigateToTab}
      />

      {/* Body Area with Sidebar and Main Content */}
      <div className="flex-1 flex flex-col md:flex-row">
        <Sidebar
          currentTab={currentTab}
          onSelectTab={navigateToTab}
          pendingCount={role === 'faculty' ? 2 : 1}
        />

        <main className="flex-1 p-4 md:p-6 max-w-7xl w-full mx-auto overflow-x-hidden">
          {currentTab !== 'dashboard' && (
            <div className="mb-4 bg-white border border-slate-300 rounded shadow-2xs px-3.5 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  data-testid="portal-back-btn"
                  onClick={handleGoBack}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-[#1B2A4A] hover:bg-[#2D3F66] text-white font-bold rounded shadow-2xs transition"
                  title="Go back to previous view (or press browser/laptop Back button)"
                >
                  <ArrowLeft className="w-3.5 h-3.5 text-[#C59B27]" />
                  <span>Back to {previousLabel}</span>
                </button>
                {previousTab !== 'dashboard' && (
                  <button
                    type="button"
                    data-testid="portal-home-btn"
                    onClick={() => navigateToTab('dashboard')}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 bg-slate-100 hover:bg-slate-200 text-slate-800 border border-slate-300 font-semibold rounded transition"
                  >
                    <Home className="w-3.5 h-3.5 text-[#6B1D2F]" />
                    <span>Dashboard</span>
                  </button>
                )}
              </div>

              <div className="flex items-center gap-1.5 text-[11px] text-slate-500 font-medium">
                <button
                  type="button"
                  onClick={() => navigateToTab('dashboard')}
                  className="hover:text-[#1B2A4A] hover:underline"
                >
                  Portal Dashboard
                </button>
                <ChevronRight className="w-3.5 h-3.5 text-slate-400" />
                <span className="font-bold text-[#1B2A4A]">
                  {TAB_LABELS[currentTab] || currentTab}
                </span>
              </div>
            </div>
          )}

          {renderContent()}
        </main>
      </div>

      {/* Global Academic ERP Footer */}
      <footer className="bg-[#0E1726] text-slate-400 text-[11px] py-3 px-6 border-t-2 border-[#C59B27] text-center">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <div className="font-serif-erp">
            Bennett University — Central Academic ERP System
          </div>
          <div className="font-mono text-slate-400 text-[10px]">
            Academic Session: 2026-27 (Odd Sem) • Status: Active & Secured
          </div>
        </div>
      </footer>
    </div>
  );
};

export function App() {
  return (
    <AuthProvider>
      <MainLayout />
    </AuthProvider>
  );
}

export default App;
