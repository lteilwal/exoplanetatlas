import React, { useEffect, useState } from "react";
import { api } from "./api";
import { Footer } from "./components/Footer";
import { Navbar } from "./components/Navbar";
import { CatalogPage } from "./pages/CatalogPage";
import { PlanetDetailPage } from "./pages/PlanetDetailPage";
import { SystemDetailPage } from "./pages/SystemDetailPage";
import { SystemsListPage } from "./pages/SystemsListPage";

export const App: React.FC = () => {
  // Navigation state
  const [currentTab, setCurrentTab] = useState<string>("catalog");
  const [selectedPlanetName, setSelectedPlanetName] = useState<string | null>(null);
  const [selectedSystemName, setSelectedSystemName] = useState<string | null>(null);
  const [totalPlanets, setTotalPlanets] = useState<number | undefined>(undefined);

  // Planet count for the navbar (silently omitted if the API is unreachable)
  useEffect(() => {
    api.getStats().then((s) => setTotalPlanets(s.total_planets)).catch(() => {});
  }, []);

  // URL Hash Synchronizer for bookmarking and history
  useEffect(() => {
    const handleHashChange = () => {
      const hash = window.location.hash.slice(1);
      if (hash.startsWith("planet/")) {
        const name = decodeURIComponent(hash.replace("planet/", ""));
        setSelectedPlanetName(name);
        setCurrentTab("planet");
      } else if (hash.startsWith("system/")) {
        const name = decodeURIComponent(hash.replace("system/", ""));
        setSelectedSystemName(name);
        setCurrentTab("system");
      } else if (hash === "systems") {
        setCurrentTab("systems");
      } else {
        setCurrentTab("catalog");
      }
    };

    window.addEventListener("hashchange", handleHashChange);
    handleHashChange(); // Handle initial load

    return () => window.removeEventListener("hashchange", handleHashChange);
  }, []);

  const navigate = (tab: string, param?: string) => {
    if (tab === "planet" && param) {
      window.location.hash = `planet/${encodeURIComponent(param)}`;
    } else if (tab === "system" && param) {
      window.location.hash = `system/${encodeURIComponent(param)}`;
    } else if (tab === "systems") {
      window.location.hash = "systems";
    } else {
      window.location.hash = "";
      setCurrentTab("catalog");
    }
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <div className="app-container">
      <div>
        {/* Navigation Bar */}
        <Navbar
          currentTab={currentTab}
          onNavigate={navigate}
          totalPlanets={totalPlanets}
        />

        {/* Dynamic Page Views */}
        <main>
          {currentTab === "catalog" && (
            <CatalogPage
              onSelectPlanet={(name) => navigate("planet", name)}
            />
          )}

          {currentTab === "systems" && (
            <SystemsListPage
              onSelectSystem={(name) => navigate("system", name)}
            />
          )}

          {currentTab === "planet" && selectedPlanetName && (
            <PlanetDetailPage
              planetName={selectedPlanetName}
              onBack={() => navigate("catalog")}
              onNavigateSystem={(sysName) => navigate("system", sysName)}
              onSelectPlanet={(name) => navigate("planet", name)}
            />
          )}

          {currentTab === "system" && selectedSystemName && (
            <SystemDetailPage
              systemName={selectedSystemName}
              onBack={() => navigate("systems")}
              onSelectPlanet={(name) => navigate("planet", name)}
            />
          )}
        </main>
      </div>

      {/* Global Footer */}
      <Footer />
    </div>
  );
};

export default App;
