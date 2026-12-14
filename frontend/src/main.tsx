import { StrictMode, Suspense, lazy } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "leaflet/dist/leaflet.css";
import "./styles.css";
import { AuthProvider, useAuth } from "./auth";
import { I18nProvider } from "./i18n";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";

const SearchPage = lazy(() => import("./pages/Search"));
const Cases = lazy(() => import("./pages/Cases"));
const CaseFile = lazy(() => import("./pages/CaseFile"));
const PersonPage = lazy(() => import("./pages/Person"));
const Networks = lazy(() => import("./pages/Networks"));
const MapPage = lazy(() => import("./pages/MapPage"));
const RiskPage = lazy(() => import("./pages/Risk"));
const ReviewPage = lazy(() => import("./pages/Review"));
const AssistantPage = lazy(() => import("./pages/Assistant"));
const AuditPage = lazy(() => import("./pages/Audit"));
const Evaluation = lazy(() => import("./pages/Evaluation"));
const ReadFir = lazy(() => import("./pages/ReadFir"));
const CasePapers = lazy(() => import("./pages/CasePapers"));
const RegisterCase = lazy(() => import("./pages/RegisterCase"));
const Reports = lazy(() => import("./pages/Reports"));
const HelpPage = lazy(() => import("./pages/Help"));
const Villages = lazy(() => import("./pages/Villages"));
const VillageProfile = lazy(() => import("./pages/VillageProfile"));

const qc = new QueryClient({ defaultOptions: { queries: { staleTime: 60_000, refetchOnWindowFocus: false } } });

function Protected() {
  const { user, loading } = useAuth();
  if (loading) return <div className="page"><Loading /></div>;
  if (!user) return <Navigate to="/login" replace />;
  return <Layout />;
}

function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/help" element={<HelpPage />} />
      <Route element={<Protected />}>
        <Route index element={<Dashboard />} />
        <Route path="search" element={<SearchPage />} />
        <Route path="cases" element={<Cases />} />
        <Route path="cases/:id" element={<CaseFile />} />
        <Route path="read" element={<ReadFir />} />
        <Route path="papers" element={<CasePapers />} />
        <Route path="register" element={<RegisterCase />} />
        <Route path="cases/:id/edit" element={<RegisterCase />} />
        <Route path="reports" element={<Reports />} />
        <Route path="villages" element={<Villages />} />
        <Route path="villages/:id" element={<VillageProfile />} />
        <Route path="persons/:id" element={<PersonPage />} />
        <Route path="networks" element={<Networks />} />
        <Route path="networks/:id" element={<Networks />} />
        <Route path="map" element={<MapPage />} />
        <Route path="risk" element={<RiskPage />} />
        <Route path="review" element={<ReviewPage />} />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="audit" element={<AuditPage />} />
        <Route path="evaluation" element={<Evaluation />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={qc}>
      <I18nProvider>
        <BrowserRouter>
          <AuthProvider>
            <Suspense fallback={<div className="page"><Loading /></div>}>
              <App />
            </Suspense>
          </AuthProvider>
        </BrowserRouter>
      </I18nProvider>
    </QueryClientProvider>
  </StrictMode>,
);
