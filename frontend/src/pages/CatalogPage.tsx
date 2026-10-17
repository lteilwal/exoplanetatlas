import React, { useEffect, useState } from "react";
import { api } from "../api/client";
import { CatalogFilterBar } from "../components/CatalogFilterBar";
import { Pagination } from "../components/Pagination";
import { PlanetCard } from "../components/PlanetCard";
import { PlanetTable } from "../components/PlanetTable";
import { CatalogFilterParams, PlanetSummary } from "../types";

interface CatalogPageProps {
  onSelectPlanet: (name: string) => void;
}

export const CatalogPage: React.FC<CatalogPageProps> = ({
  onSelectPlanet,
}) => {
  const [viewMode, setViewMode] = useState<"grid" | "table">("grid");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [planets, setPlanets] = useState<PlanetSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [rollingRandom, setRollingRandom] = useState(false);

  const [filters, setFilters] = useState<CatalogFilterParams>({
    page: 1,
    page_size: 24,
    sort_by: "name",
    order: "asc",
  });

  const loadData = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await api.getPlanets(filters);
      setPlanets(res.items);
      setTotal(res.total);
      setTotalPages(res.total_pages);
    } catch (err: any) {
      setError(err.message || "Failed to load exoplanets");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [filters]);

  const handleFilterChange = (newFilters: CatalogFilterParams) => {
    setFilters(newFilters);
  };

  const handleReset = () => {
    setFilters({
      page: 1,
      page_size: 24,
      sort_by: "name",
      order: "asc",
    });
  };

  const handleSortChange = (sortBy: string) => {
    if (filters.sort_by === sortBy) {
      setFilters({
        ...filters,
        order: filters.order === "asc" ? "desc" : "asc",
      });
    } else {
      setFilters({
        ...filters,
        sort_by: sortBy,
        order: "asc",
      });
    }
  };

  const handleRandomPlanet = async () => {
    setRollingRandom(true);
    try {
      // Pick a random page from the estimated ~200 pages
      const randomPage = Math.floor(Math.random() * Math.max(1, totalPages)) + 1;
      const res = await api.getPlanets({ page: randomPage, page_size: 20 });
      if (res.items.length > 0) {
        const randomIndex = Math.floor(Math.random() * res.items.length);
        onSelectPlanet(res.items[randomIndex].name);
      }
    } catch (err) {
      console.error("Failed to select random planet", err);
    } finally {
      setRollingRandom(false);
    }
  };

  return (
    <div className="content-wrapper">
      {/* Page Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">PLANET ARCHIVE</h1>
          <p className="page-subtitle">
            CONFIRMED EXTRA-SOLAR PLANETARY CATALOG // {total.toLocaleString()} RECORDS
          </p>
        </div>

        {/* Header Actions: Random Planet & View Toggle */}
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", fontFamily: "var(--font-mono)", fontSize: "0.75rem" }}>
          <button
            onClick={handleRandomPlanet}
            disabled={rollingRandom}
            className="btn-primary"
            style={{ padding: "0.35rem 0.8rem", fontSize: "0.75rem" }}
            title="Jump to a serendipitous random exoplanet"
          >
            {rollingRandom ? "SELECTING..." : "⚄ RANDOM PLANET"}
          </button>

          <div style={{ display: "flex", gap: "0.25rem" }}>
            <button
              onClick={() => setViewMode("grid")}
              className={`btn-icon ${viewMode === "grid" ? "active" : ""}`}
              style={{ padding: "0.35rem 0.6rem" }}
              title="Grid View"
            >
              <span>▦ GRID</span>
            </button>
            <button
              onClick={() => setViewMode("table")}
              className={`btn-icon ${viewMode === "table" ? "active" : ""}`}
              style={{ padding: "0.35rem 0.6rem" }}
              title="Table View"
            >
              <span>▤ TABLE</span>
            </button>
          </div>
        </div>
      </div>

      {/* Filter Bar */}
      <CatalogFilterBar
        filters={filters}
        onFilterChange={handleFilterChange}
        onReset={handleReset}
      />

      {/* Content Area */}
      {loading ? (
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            padding: "5rem 0",
            border: "1px solid var(--border)",
            backgroundColor: "var(--bg-card)",
            fontFamily: "var(--font-mono)",
            color: "var(--text-muted)",
          }}
        >
          <div style={{ fontSize: "1.25rem", marginBottom: "0.5rem" }}>⚙</div>
          <span>QUERYING RELATIONAL DATABASE...</span>
        </div>
      ) : error ? (
        <div
          style={{
            padding: "2rem",
            border: "1px solid var(--border)",
            backgroundColor: "var(--bg-card)",
            textAlign: "center",
            fontFamily: "var(--font-mono)",
          }}
        >
          <div style={{ color: "var(--text-main)", marginBottom: "0.5rem" }}>ERROR FETCHING CATALOG DATA</div>
          <div style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>{error}</div>
          <button onClick={loadData} className="btn-primary">
            RETRY
          </button>
        </div>
      ) : planets.length === 0 ? (
        <div
          style={{
            padding: "3rem",
            border: "1px solid var(--border)",
            backgroundColor: "var(--bg-card)",
            textAlign: "center",
            fontFamily: "var(--font-mono)",
          }}
        >
          <div style={{ color: "var(--text-main)", marginBottom: "0.5rem" }}>NO EXOPLANETS MATCH YOUR CRITERIA</div>
          <div style={{ color: "var(--text-muted)", marginBottom: "1rem" }}>
            Try adjusting search terms or widening filter parameters.
          </div>
          <button onClick={handleReset} className="btn-primary">
            CLEAR FILTERS
          </button>
        </div>
      ) : viewMode === "grid" ? (
        <div className="card-grid">
          {planets.map((planet) => (
            <PlanetCard
              key={planet.id}
              planet={planet}
              onSelect={onSelectPlanet}
            />
          ))}
        </div>
      ) : (
        <PlanetTable
          planets={planets}
          onSelect={onSelectPlanet}
          sortBy={filters.sort_by || "name"}
          onSortChange={handleSortChange}
        />
      )}

      {/* Pagination Controls */}
      {!loading && planets.length > 0 && (
        <Pagination
          page={filters.page || 1}
          totalPages={totalPages}
          totalItems={total}
          pageSize={filters.page_size || 24}
          onPageChange={(page) => setFilters({ ...filters, page })}
          onPageSizeChange={(page_size) => setFilters({ ...filters, page_size, page: 1 })}
        />
      )}
    </div>
  );
};
