import React from "react";
import { PlanetSummary } from "../types";
import { fmt } from "../format";

interface PlanetCardProps {
  planet: PlanetSummary;
  onSelect: (name: string) => void;
}

export const PlanetCard: React.FC<PlanetCardProps> = ({
  planet,
  onSelect,
}) => {
  const isHabitable =
    planet.habitability_zone_est === "Conservative Habitable Zone" ||
    planet.habitability_zone_est === "Optimistic Habitable Zone";

  return (
    <div className="planet-card" onClick={() => onSelect(planet.name)} style={{ cursor: "pointer" }}>
      <div>
        {/* Header */}
        <div className="card-header">
          <div>
            <h3 className="card-title">
              {planet.name} ↗
            </h3>
            <p className="card-subtitle">
              {planet.planet_class || "Unclassified Planet"}
            </p>
          </div>
        </div>

        {/* Badges */}
        <div className="badge-row">
          {isHabitable && (
            <span className="badge badge-highlight">HABITABLE ZONE</span>
          )}
          {planet.discovery?.discovery_method && (
            <span className="badge">{planet.discovery.discovery_method}</span>
          )}
          {planet.discovery?.discovery_year && (
            <span className="badge" style={{ color: "var(--text-muted)" }}>
              {planet.discovery.discovery_year}
            </span>
          )}
        </div>

        {/* Telemetry Grid */}
        <div className="telemetry-grid-2x2">
          <div>
            <span className="telemetry-item-label">RADIUS</span>
            <span className="telemetry-item-val tabular-nums">
              {fmt(planet.radius_earth, 2, "R_E")}
            </span>
          </div>
          <div>
            <span className="telemetry-item-label">MASS</span>
            <span className="telemetry-item-val tabular-nums">
              {fmt(planet.mass_earth, 2, "M_E")}
            </span>
          </div>
          <div>
            <span className="telemetry-item-label">PERIOD</span>
            <span className="telemetry-item-val tabular-nums">
              {fmt(planet.orbital_period_days, 2, "d")}
            </span>
          </div>
          <div>
            <span className="telemetry-item-label">TEMP (T_EQ)</span>
            <span className="telemetry-item-val tabular-nums">
              {planet.equilibrium_temp_k ? `${Math.round(planet.equilibrium_temp_k)} K` : "—"}
            </span>
          </div>
        </div>
      </div>

      {/* Footer */}
      <div className="card-footer">
        <span>FACILITY:</span>
        <span style={{ color: "var(--text-silver)", maxWidth: "160px", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {planet.discovery?.discovery_facility || "Unknown"}
        </span>
      </div>
    </div>
  );
};
