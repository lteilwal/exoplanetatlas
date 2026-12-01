import React from "react";

interface NavbarProps {
  currentTab: string;
  onNavigate: (tab: string, param?: string) => void;
  totalPlanets?: number;
}

export const Navbar: React.FC<NavbarProps> = ({
  currentTab,
  onNavigate,
  totalPlanets,
}) => {
  return (
    <header className="navbar">
      <div className="navbar-inner">
        {/* Brand */}
        <div onClick={() => onNavigate("catalog")} className="brand">
          <div className="brand-icon">⏣</div>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
              <span className="brand-title">EXOPLANET ATLAS</span>
              <span className="badge" style={{ fontSize: "0.6rem", padding: "0.1rem 0.3rem" }}>
                v1.0
              </span>
            </div>
            <p className="brand-subtitle">
              NASA EXOPLANET ARCHIVE{totalPlanets ? ` // ${totalPlanets.toLocaleString()} CONFIRMED` : ""}
            </p>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="nav-links">
          <button
            onClick={() => onNavigate("catalog")}
            className={`nav-btn ${currentTab === "catalog" || currentTab === "planet" ? "active" : ""}`}
          >
            <span>▤</span>
            <span>PLANET</span>
          </button>

          <button
            onClick={() => onNavigate("systems")}
            className={`nav-btn ${currentTab === "systems" || currentTab === "system" ? "active" : ""}`}
          >
            <span>◎</span>
            <span>SYSTEMS</span>
          </button>
        </nav>
      </div>
    </header>
  );
};
