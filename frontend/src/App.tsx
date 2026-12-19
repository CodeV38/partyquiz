import { Navigate, Route, Routes } from "react-router-dom";
import { HomePage } from "./pages/HomePage";
import { lazy, Suspense } from "react";

const ScreenPage = lazy(() => import("./pages/ScreenPage").then(m => ({ default: m.ScreenPage })));
const HostPage = lazy(() => import("./pages/HostPage").then(m => ({ default: m.HostPage })));
const PlayerPage = lazy(() => import("./pages/PlayerPage").then(m => ({ default: m.PlayerPage })));
const ResultsPage = lazy(() => import("./pages/ResultsPage").then(m => ({ default: m.ResultsPage })));
const AdminPage = lazy(() => import("./pages/AdminPage").then(m => ({ default: m.AdminPage })));
const SurveyPage = lazy(() => import("./pages/SurveyPage").then(m => ({ default: m.SurveyPage })));

export default function App() {
  return (
    <Suspense fallback={<main className="p-8 text-center text-slate-300">Загрузка…</main>}>
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/screen/:roomCode" element={<ScreenPage />} />
        <Route path="/host/:roomCode" element={<HostPage />} />
        <Route path="/play/:roomCode" element={<PlayerPage />} />
        <Route path="/survey/:roomCode" element={<SurveyPage />} />
        <Route path="/results/:roomCode" element={<ResultsPage />} />
        <Route path="/admin" element={<Navigate to="/admin/builder" replace />} />
        <Route path="/admin/builder" element={<AdminPage tab="builder" />} />
        <Route path="/admin/bank" element={<AdminPage tab="bank" />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
