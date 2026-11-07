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

const ProtectedLayout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { isAuthenticated } = useAuth();

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="flex h-screen overflow-hidden bg-slate-50 font-sans">
      <Sidebar />
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        <Header />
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
                <ProtectedLayout>
                  <DashboardPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/receipts"
              element={
                <ProtectedLayout>
                  <ReceiptsPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/quality"
              element={
                <ProtectedLayout>
                  <QualityPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/inventory"
              element={
                <ProtectedLayout>
                  <InventoryPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/inventory/movements"
              element={
                <ProtectedLayout>
                  <MovementsPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/production"
              element={
                <ProtectedLayout>
                  <ProductionPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/utilities"
              element={
                <ProtectedLayout>
                  <UtilitiesPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/costing"
              element={
                <ProtectedLayout>
                  <CostingPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/suppliers"
              element={
                <ProtectedLayout>
                  <SuppliersPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/imports"
              element={
                <ProtectedLayout>
                  <ImportsPage />
                </ProtectedLayout>
              }
            />

            <Route
              path="/audit"
              element={
                <ProtectedLayout>
                  <AuditPage />
                </ProtectedLayout>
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

