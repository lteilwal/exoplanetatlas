import React from "react";
import { PlanetSummary } from "../types";
import { fmt } from "../format";

interface PlanetTableProps {
  planets: PlanetSummary[];
  onSelect: (name: string) => void;
  sortBy: string;
  order: "asc" | "desc";
  onSortChange: (sortBy: string) => void;
}

export const PlanetTable: React.FC<PlanetTableProps> = ({
  planets,
  onSelect,
  sortBy,
  order,
  onSortChange,
}) => {
  const renderSortHeader = (label: string, field: string) => {
    const isActive = sortBy === field;
    return (
      <th onClick={() => onSortChange(field)} className="sortable">
        <span>{label}</span> {isActive ? (order === "asc" ? "↑" : "↓") : ""}
      </th>
    );
  };

  return (
    <div className="table-container">
      <table className="data-table">
        <thead>
          <tr>
            {renderSortHeader("PLANET NAME", "name")}
            <th>CLASSIFICATION</th>
            {renderSortHeader("RADIUS (R_E)", "radius")}
            {renderSortHeader("MASS (M_E)", "mass")}
            {renderSortHeader("PERIOD (DAYS)", "period")}
            {renderSortHeader("TEMP (K)", "temp")}
            <th>METHOD</th>
            {renderSortHeader("YEAR", "year")}
          </tr>
        </thead>
        <tbody>
          {planets.map((planet) => {
            return (
              <tr key={planet.id} onClick={() => onSelect(planet.name)}>
                {/* Planet Name */}
                <td className="planet-name-cell font-mono" style={{ fontWeight: 600 }}>
                  {planet.name}
                </td>

                {/* Classification */}
                <td style={{ color: "var(--text-silver)" }}>
                  {planet.planet_class || "—"}
                </td>

                {/* Radius */}
                <td className="tabular-nums" style={{ color: "var(--text-main)" }}>
                  {fmt(planet.radius_earth, 2)}
                </td>

                {/* Mass */}
                <td className="tabular-nums" style={{ color: "var(--text-main)" }}>
                  {fmt(planet.mass_earth, 2)}
                </td>

                {/* Period */}
                <td className="tabular-nums" style={{ color: "var(--text-main)" }}>
                  {fmt(planet.orbital_period_days, 2)}
                </td>

                {/* Temp */}
                <td className="tabular-nums" style={{ color: "var(--text-main)" }}>
                  {planet.equilibrium_temp_k ? Math.round(planet.equilibrium_temp_k) : "—"}
                </td>

                {/* Method */}
                <td style={{ color: "var(--text-silver)" }}>
                  {planet.discovery?.discovery_method || "—"}
                </td>

                {/* Year */}
                <td className="tabular-nums" style={{ color: "var(--text-muted)" }}>
                  {planet.discovery?.discovery_year || "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
};
