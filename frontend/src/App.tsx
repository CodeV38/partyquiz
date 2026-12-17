import { Navigate, Route, Routes } from "react-router-dom";
import { HomePage } from "./pages/HomePage";
import { ScreenPage } from "./pages/ScreenPage";
import { HostPage } from "./pages/HostPage";
import { PlayerPage } from "./pages/PlayerPage";
import { ResultsPage } from "./pages/ResultsPage";
import { AdminPage } from "./pages/AdminPage";
import { SurveyPage } from "./pages/SurveyPage";

export default function App() {
  return (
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
  );
}
