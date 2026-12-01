import React, { useEffect, useState } from "react";
import { api } from "../api";
import { ErrorState } from "../components/StatusMessage";
import { MetricCard } from "../components/MetricCard";
import { SystemArchitectureDiagram } from "../components/SystemArchitectureDiagram";
import { SystemDetail } from "../types";
import { fmt } from "../format";

interface SystemDetailPageProps {
  systemName: string;
  onBack: () => void;
  onSelectPlanet: (planetName: string) => void;
}

export const SystemDetailPage: React.FC<SystemDetailPageProps> = ({
  systemName,
  onBack,
  onSelectPlanet,
}) => {
  const [system, setSystem] = useState<SystemDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false; // ignore responses that arrive after navigating away
    const fetchDetail = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await api.getSystem(systemName);
        if (!cancelled) setSystem(data);
      } catch (err: any) {
        if (!cancelled) setError(err.message || "Failed to load system details");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };
    fetchDetail();
    return () => {
      cancelled = true;
    };
  }, [systemName]);

  if (loading) {
    return (
      <div className="content-wrapper font-mono" style={{ textAlign: "center", padding: "6rem 0", color: "var(--text-muted)" }}>
        LOADING SYSTEM TELEMETRY FOR {systemName}...
      </div>
    );
  }

  if (error || !system) {
    return (
      <div className="content-wrapper font-mono">
        <button onClick={onBack} className="btn-icon" style={{ marginBottom: "1.5rem" }}>
          ← BACK
        </button>
        <ErrorState title="ERROR FETCHING SYSTEM" message={error || "System not found"} />
      </div>
    );
  }

  return (
    <div className="content-wrapper font-mono">
      {/* Header */}
      <div className="page-header">
        <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
          <button onClick={onBack} className="btn-icon">
            ← BACK
          </button>
          <div>
            <h1 className="page-title">SYSTEM // {system.name}</h1>
            <p className="page-subtitle">
              STELLAR MULTIPLICITY: {system.star_count || 1} | CONFIRMED PLANETS: {system.planet_count || 0}
            </p>
          </div>
        </div>
      </div>

      {/* Architecture Diagram */}
      <div style={{ marginBottom: "1.5rem" }}>
        <SystemArchitectureDiagram
          systemName={system.name}
          planets={system.planets || []}
          onSelectPlanet={onSelectPlanet}
        />
      </div>

      {/* Coordinates & Photometry */}
      <div className="grid-2col" style={{ marginBottom: "1.5rem" }}>
        {/* Astrometry */}
        <div className="panel" style={{ margin: 0 }}>
          <div className="panel-header">
            <span>ASTROMETRY & SKY POSITION (ICRS J2000)</span>
          </div>
          <div className="grid-3col">
            <MetricCard
              label="Distance"
              value={fmt(system.distance_pc, 2)}
              unit="pc"
              subValue={system.distance_pc ? `${(system.distance_pc * 3.262).toFixed(1)} ly` : undefined}
              highlight
            />
            <MetricCard
              label="Right Ascension"
              value={system.ra ? `${system.ra.toFixed(4)}°` : null}
            />
            <MetricCard
              label="Declination"
              value={system.dec ? `${system.dec.toFixed(4)}°` : null}
            />
            <MetricCard
              label="Parallax"
              value={fmt(system.parallax_mas, 3)}
              unit="mas"
            />
            <MetricCard
              label="Proper Motion"
              value={fmt(system.proper_motion_mas_yr, 2)}
              unit="mas/yr"
            />
            <MetricCard
              label="Circumbinary"
              value={system.is_circumbinary ? "YES" : "NO"}
            />
          </div>
        </div>

        {/* Photometry */}
        <div className="panel" style={{ margin: 0 }}>
          <div className="panel-header">
            <span>APPARENT PHOTOMETRY (MAGNITUDES)</span>
          </div>
          <div className="grid-4col">
            <MetricCard label="Johnson V" value={fmt(system.v_mag, 2)} unit="mag" />
            <MetricCard label="Gaia G" value={fmt(system.gaia_mag, 2)} unit="mag" />
            <MetricCard label="TESS" value={fmt(system.tess_mag, 2)} unit="mag" />
            <MetricCard label="Kepler" value={fmt(system.kepler_mag, 2)} unit="mag" />
          </div>
        </div>
      </div>

      {/* Orbiting Planets Grid */}
      <div className="panel">
        <div className="panel-header">
          <span>CONSTITUENT PLANETS ({system.planets?.length || 0})</span>
        </div>

        <div className="card-grid">
          {system.planets?.map((planet) => {
            return (
              <div
                key={planet.id}
                onClick={() => onSelectPlanet(planet.name)}
                className="planet-card"
                style={{ cursor: "pointer" }}
              >
                <div className="card-header">
                  <span className="card-title">{planet.name} ↗</span>
                </div>
                <div className="telemetry-grid-2x2">
                  <div>
                    <span className="telemetry-item-label">RADIUS</span>
                    <span className="telemetry-item-val tabular-nums">
                      {fmt(planet.radius_earth, 2, "R_E")}
                    </span>
                  </div>
                  <div>
                    <span className="telemetry-item-label">PERIOD</span>
                    <span className="telemetry-item-val tabular-nums">
                      {fmt(planet.orbital_period_days, 2, "d")}
                    </span>
                  </div>
                  <div>
                    <span className="telemetry-item-label">CLASS</span>
                    <span className="telemetry-item-val">{planet.planet_class || "—"}</span>
                  </div>
                  <div>
                    <span className="telemetry-item-label">TEMP</span>
                    <span className="telemetry-item-val tabular-nums">
                      {planet.equilibrium_temp_k ? `${Math.round(planet.equilibrium_temp_k)} K` : "—"}
                    </span>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Host Stars */}
      {system.stars && system.stars.length > 0 && (
        <div className="panel" style={{ marginTop: "1.5rem" }}>
          <div className="panel-header">
            <span>STELLAR HOSTS ({system.stars.length})</span>
          </div>
          <div className="grid-2col">
            {system.stars.map((star) => (
              <div key={star.id} className="metric-tile">
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: "0.5rem" }}>
                  <span style={{ fontWeight: 600, color: "var(--text-main)" }}>{star.name}</span>
                  <span className="badge">{star.spectral_type || "N/A"}</span>
                </div>
                <div className="grid-4col">
                  <div>
                    <span className="telemetry-item-label">TEMPERATURE</span>
                    <span className="telemetry-item-val tabular-nums">
                      {star.effective_temp_k ? `${Math.round(star.effective_temp_k)} K` : "—"}
                    </span>
                  </div>
                  <div>
                    <span className="telemetry-item-label">MASS</span>
                    <span className="telemetry-item-val tabular-nums">
                      {fmt(star.mass_solar, 2, "M_Sun")}
                    </span>
                  </div>
                  <div>
                    <span className="telemetry-item-label">RADIUS</span>
                    <span className="telemetry-item-val tabular-nums">
                      {fmt(star.radius_solar, 2, "R_Sun")}
                    </span>
                  </div>
                  <div>
                    <span className="telemetry-item-label">METALLICITY</span>
                    <span className="telemetry-item-val tabular-nums">
                      {star.metallicity_dex !== null && star.metallicity_dex !== undefined
                        ? `${star.metallicity_dex.toFixed(2)} dex`
                        : "—"}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
