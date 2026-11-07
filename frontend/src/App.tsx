import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AuthProvider, useAuth } from '@/context/AuthContext';
import { Header } from '@/components/common/Header';
import { Sidebar } from '@/components/common/Sidebar';
import { ErrorBoundary } from '@/components/common/ErrorBoundary';

import { LoginPage } from '@/pages/LoginPage';
import { DashboardPage } from '@/pages/DashboardPage';
import { ReceiptsPage } from '@/pages/ReceiptsPage';
import { QualityPage } from '@/pages/QualityPage';
import { InventoryPage } from '@/pages/InventoryPage';
import { MovementsPage } from '@/pages/MovementsPage';
import { ProductionPage } from '@/pages/ProductionPage';
import { UtilitiesPage } from '@/pages/UtilitiesPage';
import { CostingPage } from '@/pages/CostingPage';
import { SuppliersPage } from '@/pages/SuppliersPage';
import { ImportsPage } from '@/pages/ImportsPage';
import { AuditPage } from '@/pages/AuditPage';

const queryClient = new QueryClient();

interface ProtectedRouteProps {
  children: React.ReactNode;
  allowedRoles?: string[];
}

const ProtectedRoute: React.FC<ProtectedRouteProps> = ({ children, allowedRoles }) => {
  const { isAuthenticated, hasAnyRole } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = React.useState(false);

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !hasAnyRole(allowedRoles)) {
    return <Navigate to="/" replace />;
  }

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 font-sans">
      <Sidebar mobileOpen={mobileMenuOpen} onCloseMobile={() => setMobileMenuOpen(false)} />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <Header onToggleMobileSidebar={() => setMobileMenuOpen(!mobileMenuOpen)} />
        <main className="flex-1 overflow-y-auto p-6 lg:p-8">
          <ErrorBoundary>{children}</ErrorBoundary>
        </main>
      </div>
    </div>
  );
};

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />

            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <DashboardPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/receipts"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Procurement Manager', 'Stores Manager', 'QC Manager', 'Finance Manager', 'Auditor']}>
                  <ReceiptsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/quality"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'QC Manager', 'Stores Manager', 'Procurement Manager', 'Finance Manager', 'Auditor']}>
                  <QualityPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/inventory"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Stores Manager', 'Procurement Manager', 'Production Supervisor', 'Finance Manager', 'Auditor']}>
                  <InventoryPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/inventory/movements"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Stores Manager', 'Procurement Manager', 'Finance Manager', 'Auditor']}>
                  <MovementsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/production"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Production Supervisor', 'Finance Manager', 'Auditor']}>
                  <ProductionPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/utilities"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Utilities Operator', 'Finance Manager', 'Auditor']}>
                  <UtilitiesPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/costing"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Finance Manager', 'Auditor']}>
                  <CostingPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/suppliers"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Procurement Manager', 'Stores Manager', 'QC Manager', 'Finance Manager', 'Auditor']}>
                  <SuppliersPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/imports"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Procurement Manager', 'Stores Manager', 'Finance Manager']}>
                  <ImportsPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/audit"
              element={
                <ProtectedRoute allowedRoles={['Administrator', 'Plant Head', 'Finance Manager', 'Auditor']}>
                  <AuditPage />
                </ProtectedRoute>
              }
            />

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
};

export default App;

