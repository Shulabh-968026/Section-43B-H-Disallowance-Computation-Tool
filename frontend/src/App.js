import { useEffect } from "react";
import "@/App.css";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { Toaster } from "@/components/ui/sonner";
import ClientsPage from "@/pages/ClientsPage";
import ClientModulesPage from "@/pages/ClientModulesPage";
import Utility43BHLanding from "@/pages/Utility43BHLanding";
import Dashboard from "@/pages/Dashboard";
import Clause44Placeholder from "@/pages/Clause44Placeholder";

function App() {
  useEffect(() => {
    document.title = "MSS × Assure · Audit Utilities";
  }, []);
  return (
    <div className="App">
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Navigate to="/clients" replace />} />
          <Route path="/clients" element={<ClientsPage />} />
          <Route path="/clients/:cid" element={<ClientModulesPage />} />
          <Route path="/clients/:cid/utilities/43bh" element={<Utility43BHLanding />} />
          <Route path="/clients/:cid/utilities/43bh/sessions/:sid" element={<Dashboard />} />
          <Route path="/clients/:cid/utilities/clause44" element={<Clause44Placeholder />} />
          {/* legacy redirects */}
          <Route path="/session/:sid" element={<Navigate to="/clients" replace />} />
        </Routes>
      </BrowserRouter>
      <Toaster richColors position="top-right" />
    </div>
  );
}

export default App;
