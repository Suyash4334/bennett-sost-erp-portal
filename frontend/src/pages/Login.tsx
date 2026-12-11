import React, { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import {
  Building2,
  Lock,
  User as UserIcon,
  ArrowRight,
  AlertCircle,
  ShieldCheck,
} from 'lucide-react';

export const Login: React.FC = () => {
  const { login } = useAuth();
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [infoMessage, setInfoMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setInfoMessage(null);
    if (!identifier.trim() || !password) {
      setError('Please enter your Institutional ID / Email and Password.');
      return;
    }
    setIsSubmitting(true);
    try {
      await login(identifier.trim(), password);
    } catch (err: any) {
      setError(err.message || 'Invalid credentials. Please check your ID and password.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="relative min-h-screen flex flex-col justify-between overflow-hidden bg-[#0E1726]">
      {/* Full-Screen Background Video */}
      <video
        autoPlay
        loop
        muted
        playsInline
        className="absolute inset-0 w-full h-full object-cover z-0 pointer-events-none"
      >
        <source src={`${import.meta.env.BASE_URL}gate.mp4`} type="video/mp4" />
      </video>

      {/* Dark Tint Overlay for Contrast & Readability */}
      <div className="absolute inset-0 bg-[#0E1726]/45 backdrop-blur-[1px] z-0 pointer-events-none" />

      {/* Top University Branding Header */}
      <div className="relative z-10 bg-[#121C33]/90 backdrop-blur-md text-white border-b-4 border-[#C59B27] py-3 px-6 shadow-md">
        <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded bg-[#C59B27] flex items-center justify-center text-[#1B2A4A] font-serif font-black text-xl border border-amber-200 shadow">
              BU
            </div>
            <div>
              <div className="text-[10px] tracking-widest uppercase font-semibold text-amber-300 font-serif-erp">
                BENNETT UNIVERSITY
              </div>
              <div className="text-sm md:text-base font-bold text-white tracking-tight">
                Bennett University — Enterprise Resource Planning (ERP) & Academic Gateway
              </div>
            </div>
          </div>
          <div className="hidden sm:flex items-center gap-3 text-xs bg-black/40 px-3 py-1.5 rounded border border-white/10 text-amber-200">
            <Building2 className="w-4 h-4 text-[#C59B27]" />
            <span>Academic Session: <strong>2026-27 (Odd Semester)</strong></span>
          </div>
        </div>
      </div>

      {/* Main Login Area — Unified Institutional SSO Portal */}
      <div className="relative z-10 max-w-lg mx-auto px-4 py-8 w-full flex-1 flex items-center justify-center">
        <div className="w-full">
          <div className="bg-white/95 backdrop-blur-md rounded-lg shadow-2xl border border-white/30 overflow-hidden">

            {/* Card Banner */}
            <div className="bg-[#1B2A4A] text-white px-6 py-4 border-b-4 border-[#C59B27]">
              <div className="flex items-center justify-between gap-2">
                <div>
                  <h2 className="text-base font-bold tracking-wide">
                    UNIFIED INSTITUTIONAL ERP LOGIN
                  </h2>
                  <p className="text-xs text-slate-300 mt-0.5">
                    Single Sign-On (SSO) — Automatic Role-Based Portal Routing
                  </p>
                </div>
                <ShieldCheck className="w-6 h-6 text-[#C59B27] shrink-0" />
              </div>
            </div>

            {/* Login Form */}
            <form onSubmit={handleLogin} autoComplete="off" className="p-6 md:p-8 space-y-5">
              {error && (
                <div className="p-3 bg-red-50 border border-red-300 text-red-800 rounded text-xs flex items-center gap-2">
                  <AlertCircle className="w-4 h-4 shrink-0 text-red-600" />
                  <span>{error}</span>
                </div>
              )}

              {infoMessage && (
                <div className="p-3 bg-blue-50 border border-blue-200 text-blue-900 rounded text-xs">
                  {infoMessage}
                </div>
              )}

              <div>
                <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider mb-1.5">
                  University ID / Faculty ID / Admin ID / Email
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <UserIcon className="w-4 h-4" />
                  </div>
                  <input
                    type="text"
                    data-testid="login-identifier-input"
                    aria-label="Login Identifier or Email"
                    value={identifier}
                    onChange={(e) => setIdentifier(e.target.value)}
                    placeholder="Enter your institutional ID or official email"
                    className="w-full pl-9 pr-3 py-2.5 bg-slate-50 border border-slate-300 rounded text-xs font-mono focus:ring-2 focus:ring-[#1B2A4A] focus:bg-white focus:outline-hidden"
                    required
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-bold text-slate-800 uppercase tracking-wider mb-1.5">
                  ERP Account Password
                </label>
                <div className="relative">
                  <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-400">
                    <Lock className="w-4 h-4" />
                  </div>
                  <input
                    type="password"
                    data-testid="login-password-input"
                    aria-label="Account Password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your account password"
                    className="w-full pl-9 pr-3 py-2.5 bg-slate-50 border border-slate-300 rounded text-xs font-mono focus:ring-2 focus:ring-[#1B2A4A] focus:bg-white focus:outline-hidden"
                    required
                  />
                </div>
              </div>

              <div className="flex items-center justify-between text-xs text-slate-600 pt-1">
                <label className="flex items-center gap-1.5 cursor-pointer">
                  <input type="checkbox" defaultChecked className="rounded text-[#6B1D2F] focus:ring-[#6B1D2F]" />
                  <span>Remember ERP session</span>
                </label>
                <a
                  href="#reset"
                  onClick={(e) => {
                    e.preventDefault();
                    setError(null);
                    setInfoMessage(
                      'Password resets are managed by the Bennett University Computer Centre & ERP Cell. Please contact IT Helpdesk with your institutional ID.'
                    );
                  }}
                  className="text-[#6B1D2F] hover:underline font-medium"
                >
                  Forgot Password?
                </a>
              </div>

              <button
                type="submit"
                data-testid="login-submit-button"
                aria-label="Sign In to ERP Portal"
                disabled={isSubmitting}
                className="w-full py-3 bg-[#6B1D2F] hover:bg-[#4F1220] text-white font-bold text-xs uppercase tracking-wider rounded shadow transition flex items-center justify-center gap-2 disabled:opacity-50"
              >
                <span>{isSubmitting ? 'Authenticating with ERP...' : 'Sign In to ERP Portal'}</span>
                <ArrowRight className="w-4 h-4" />
              </button>

              <p className="text-[11px] text-slate-500 text-center pt-2 border-t border-slate-200 leading-relaxed">
                Authorized personnel only. You will be automatically routed to your{' '}
                <strong className="text-slate-700">Student</strong>,{' '}
                <strong className="text-slate-700">Faculty</strong>, or{' '}
                <strong className="text-slate-700">Administration</strong> workspace based on your verified credentials.
              </p>
            </form>
          </div>
        </div>
      </div>

      {/* Footer */}
      <footer className="relative z-10 bg-[#121C33]/90 backdrop-blur-md text-slate-400 text-[11px] py-3 px-6 border-t border-slate-800 text-center">
        <div className="max-w-7xl mx-auto flex flex-col sm:flex-row items-center justify-between gap-2">
          <div>
            © 2026 Bennett University • Computer Centre & ERP Cell
          </div>
          <div className="font-mono text-slate-500 text-[10px]">
            Server: NODE-ACAD-01 • Uptime: 99.98% • Secure 256-bit Encryption
          </div>
        </div>
      </footer>
    </div>
  );
};
