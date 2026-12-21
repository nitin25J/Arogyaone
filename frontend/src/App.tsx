import React from 'react';
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { WorkspaceProvider, useWorkspace } from './context/WorkspaceContext';
import { AppShell } from './components/layout/AppShell';
import { OnboardingPage } from './pages/OnboardingPage';
import { DashboardPage } from './pages/DashboardPage';
import { DiscoveryPage } from './pages/DiscoveryPage';
import { ComparePage } from './pages/ComparePage';
import { EstimatorPage } from './pages/EstimatorPage';
import { BudgetPage } from './pages/BudgetPage';
import { PlansPage } from './pages/PlansPage';
import { ReportsPage } from './pages/ReportsPage';
import { AssistantPage } from './pages/AssistantPage';
import { ProfilePage } from './pages/ProfilePage';

const RootEntryRoute: React.FC = () => {
  const { onboardingDone } = useWorkspace();
  if (!onboardingDone) {
    return <Navigate to="/welcome" replace />;
  }
  return <DashboardPage />;
};

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <WorkspaceProvider>
        <Routes>
          <Route path="/welcome" element={<OnboardingPage />} />
          <Route path="/welcome/*" element={<Navigate to="/welcome" replace />} />
          <Route
            path="/*"
            element={
              <AppShell>
                <Routes>
                  <Route path="/" element={<RootEntryRoute />} />
                  <Route path="/dashboard" element={<DashboardPage />} />
                  <Route path="/find" element={<DiscoveryPage />} />
                  <Route path="/compare" element={<ComparePage />} />
                  <Route path="/estimator" element={<EstimatorPage />} />
                  <Route path="/budget" element={<BudgetPage />} />
                  <Route path="/plans" element={<PlansPage />} />
                  <Route path="/reports" element={<ReportsPage />} />
                  <Route path="/assistant" element={<AssistantPage />} />
                  <Route path="/profile" element={<ProfilePage />} />
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </AppShell>
            }
          />
        </Routes>
      </WorkspaceProvider>
    </BrowserRouter>
  );
};

export default App;
