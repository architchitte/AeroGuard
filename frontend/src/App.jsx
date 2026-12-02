import { Routes, Route } from "react-router-dom";

import LandingPage from "./pages/LandingPage";
import Dashboard from "./pages/Dashboard";
import HealthRisk from "./pages/HealthRisk";

function AppLayout() {
  return (
    <div className="bg-void min-h-screen text-slate-300 overflow-x-hidden">
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/dashboard" element={<Dashboard />} />
        <Route path="/health-risk" element={<HealthRisk />} />
      </Routes>
    </div>
  );
}

export default AppLayout;
