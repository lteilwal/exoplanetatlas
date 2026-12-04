import React, { useEffect, useRef, useState } from "react";
import { api, StreamInterruptedError } from "../api";
import { ErrorState } from "../components/StatusMessage";
import { MetricCard } from "../components/MetricCard";
import { OrbitDiagram } from "../components/OrbitDiagram";
import { ScaleDiagram } from "../components/ScaleDiagram";
import { AIProviderId, AIProviderInfo, AIUsage, PlanetDetail } from "../types";
import { fmt } from "../format";

// Token usage and cost for display. Unreported figures are shown as n/a, never as 0.
function usageText(u: AIUsage): string {
  const tokens = (n: number | null) => (n === null ? "n/a" : n.toLocaleString());
  const parts = [`${tokens(u.input_tokens)} in / ${tokens(u.output_tokens)} out tokens`];
  if (u.cost_usd !== null) parts.push(`$${u.cost_usd.toFixed(6)}`);
  return parts.join(" · ");
}

// Number of recent answers kept in the Q&A panel
const MAX_ANSWERS = 5;

interface QAEntry {
  id: number;
  question: string;
  answer: string;
  status: "streaming" | "done" | "stopped" | "interrupted" | "error";
  provider?: string | null;
  model?: string | null;
  usage?: AIUsage | null;
  latencyMs?: number | null;
  message?: string;
}

interface PlanetDetailPageProps {
  planetName: string;
  onBack: () => void;
  onNavigateSystem: (systemName: string) => void;
  onSelectPlanet: (planetName: string) => void;
}

export const PlanetDetailPage: React.FC<PlanetDetailPageProps> = ({
  planetName,
  onBack,
  onNavigateSystem,
  onSelectPlanet,
}) => {
  const [planet, setPlanet] = useState<PlanetDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [rollingRandom, setRollingRandom] = useState(false);

  // AI Q&A state: independent single query & answer
  const [qaInput, setQaInput] = useState("");
  // The most recent answers (newest first). The newest fills in as it streams; `stopped`, `interrupted` and
  // `error` answers are never shown as complete. Kept in memory only and cleared when the planet changes.
  const [history, setHistory] = useState<QAEntry[]>([]);
  const nextId = useRef(0);
  const qaLoading = history[0]?.status === "streaming";
  const updateEntry = (id: number, change: (entry: QAEntry) => Partial<QAEntry>) =>
    setHistory((list) => list.map((entry) => (entry.id === id ? { ...entry, ...change(entry) } : entry)));
  const abortRef = useRef<AbortController | null>(null);

  // Abort a running stream when leaving the page or switching planet
  useEffect(() => () => abortRef.current?.abort(), [planetName]);

  // LLM choice (local Ollama / cloud). Offered by the server; the choice is remembered in the browser.
  const [aiProviders, setAiProviders] = useState<AIProviderInfo[]>([]);
  const [aiProvider, setAiProvider] = useState<AIProviderId | undefined>(undefined);

  useEffect(() => {
    api
      .getAiProviders()
      .then((info) => {
        setAiProviders(info.providers);
        let saved: string | null = null;
        try {
          saved = localStorage.getItem("aiProvider");
        } catch {
          // storage unavailable: use the server default
        }
        const usable = (id?: string | null) => info.providers.some((p) => p.id === id && p.available);
        setAiProvider(
          usable(saved) ? (saved as AIProviderId) : usable(info.default) ? info.default! : info.providers.find((p) => p.available)?.id
        );
      })
      .catch(() => {}); // without the list the server default is used
  }, []);

  const chooseProvider = (id: AIProviderId) => {
    setAiProvider(id);
    try {
      localStorage.setItem("aiProvider", id);
    } catch {
      // not persisted
    }
  };

  useEffect(() => {
    let cancelled = false; // ignore responses that arrive after navigating away
    const fetchDetail = async () => {
      setLoading(true);
      setError(null);
      setHistory([]);
      setQaInput("");

      try {
        const data = await api.getPlanet(planetName);
        if (!cancelled) setPlanet(data);
      } catch (err: any) {
        if (!cancelled) setError(err.message || "Failed to load planet details");
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    fetchDetail();
    return () => {
      cancelled = true;
    };
  }, [planetName]);

  const handleAskQuestion = async (
    e?: React.FormEvent,
    overrideQuestion?: string
  ) => {
    e?.preventDefault();

    const query = (overrideQuestion ?? qaInput).trim();
    if (!query) return;

    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    const current = () => abortRef.current === controller; // ignore events of an older question
    const id = ++nextId.current;
    setHistory((list) => [
      { id, question: query, answer: "", status: "streaming" as const },
      ...list.map((entry) => (entry.status === "streaming" ? { ...entry, status: "stopped" as const } : entry)),
    ].slice(0, MAX_ANSWERS));
    if (!overrideQuestion) setQaInput("");

    try {
      await api.streamChat(query, planetName, aiProvider, (ev) => {
        if (!current()) return;
        if (ev.event === "start") {
          updateEntry(id, () => ({ provider: ev.data.provider, model: ev.data.model }));
        } else if (ev.event === "delta") {
          updateEntry(id, (qa) => ({ answer: qa.answer + ev.data.text }));
        } else if (ev.event === "done") {
          updateEntry(id, () => ({
            answer: ev.data.response,
            status: "done",
            provider: ev.data.provider,
            model: ev.data.model,
            usage: ev.data.usage,
            latencyMs: ev.data.latency_ms,
          }));
        } else {
          updateEntry(id, () => ({ status: "error", message: ev.data.message }));
        }
      }, controller.signal);
    } catch (err: any) {
      if (!current()) return;
      if (err?.name === "AbortError") {
        updateEntry(id, () => ({ status: "stopped" }));
      } else if (err instanceof StreamInterruptedError) {
        updateEntry(id, () => ({ status: "interrupted", message: err.message }));
      } else {
        updateEntry(id, () => ({ status: "error", message: err?.message || "Failed to query exoplanet AI service" }));
      }
    } finally {
      if (current()) abortRef.current = null;
    }
  };

  const stopAnswer = () => abortRef.current?.abort();

  const handleRandomPlanet = async () => {
    setRollingRandom(true);
    try {
      const name = await api.randomPlanetName();
      if (name) onSelectPlanet(name);
    } catch (err) {
      console.error("Failed to select random planet", err);
    } finally {
      setRollingRandom(false);
    }
  };

  if (loading) {
    return (
      <div className="content-wrapper font-mono" style={{ textAlign: "center", padding: "6rem 0", color: "var(--text-muted)" }}>
        LOADING PLANETARY DOSSIER FOR {planetName}...
      </div>
    );
  }

  if (error || !planet) {
    return (
      <div className="content-wrapper font-mono">
        <button onClick={onBack} className="btn-icon" style={{ marginBottom: "1.5rem" }}>
          ← ALL PLANETS
        </button>
        <ErrorState title="ERROR FETCHING PLANET DOSSIER" message={error || "Planet not found"} />
      </div>
    );
  }

  const isHabitable =
    planet.habitability_zone_est === "Conservative Habitable Zone" ||
    planet.habitability_zone_est === "Optimistic Habitable Zone";

  return (
    <div className="content-wrapper font-mono">
      {/* Top Header & Navigation Actions */}
      <div className="page-header">
        <div style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
          <button onClick={onBack} className="btn-icon" title="Return to catalog">
            ← ALL PLANETS
          </button>
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" }}>
              <h1 className="page-title">{planet.name}</h1>
              {isHabitable && (
                <span className="badge badge-highlight">
                  HABITABLE ZONE
                </span>
              )}
              {planet.planet_class && (
                <span className="badge">
                  {planet.planet_class}
                </span>
              )}
            </div>
            <p className="page-subtitle">
              HOST SYSTEM:{" "}
              <span
                onClick={() => planet.system?.name && onNavigateSystem(planet.system.name)}
                style={{ color: "var(--text-main)", textDecoration: "underline", cursor: "pointer", fontWeight: 600 }}
              >
                {planet.system?.name || "Unknown"}
              </span>
            </p>
          </div>
        </div>

        {/* Actions: Random Planet & View System */}
        <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
          <button
            onClick={handleRandomPlanet}
            disabled={rollingRandom}
            className="btn-primary"
            style={{ padding: "0.4rem 0.8rem", fontSize: "0.75rem" }}
            title="Jump to another random planet"
          >
            {rollingRandom ? "SELECTING..." : "⚄ RANDOM PLANET"}
          </button>

          {planet.system?.name && (
            <button
              onClick={() => onNavigateSystem(planet.system!.name)}
              className="btn-icon"
              style={{ padding: "0.4rem 0.8rem" }}
            >
              ◎ VIEW SYSTEM
            </button>
          )}
        </div>
      </div>

      {/* Grid: Visual Diagrams */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr", gap: "1.5rem", marginBottom: "1.5rem" }}>
        <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(320px, 1fr))", gap: "1.5rem" }}>
          <OrbitDiagram
            semiMajorAxisAu={planet.semi_major_axis_au}
            eccentricity={planet.eccentricity}
            stellarMassSolar={planet.star?.mass_solar}
            planetName={planet.name}
            habitabilityZone={planet.habitability_zone_est}
          />
          <ScaleDiagram
            radiusEarth={planet.radius_earth}
            planetName={planet.name}
            planetClass={planet.planet_class}
          />
        </div>

        {/* Telemetry Panels */}
        <div style={{ display: "flex", flexDirection: "column", gap: "1.25rem" }}>
          {/* 1. Physical Dimensions */}
          <div className="panel">
            <div className="panel-header">
              <span>PHYSICAL DIMENSIONS & BULK CHARACTERISTICS</span>
            </div>
            <div className="grid-4col">
              <MetricCard
                label="Radius (Earth)"
                value={fmt(planet.radius_earth, 2)}
                unit="R_E"
                subValue={planet.radius_jupiter ? `${planet.radius_jupiter.toFixed(3)} R_J` : undefined}
                highlight
              />
              <MetricCard
                label="Mass (Earth)"
                value={fmt(planet.mass_earth, 2)}
                unit="M_E"
                subValue={planet.mass_jupiter ? `${planet.mass_jupiter.toFixed(3)} M_J` : undefined}
                highlight
              />
              <MetricCard
                label="Mean Density"
                value={fmt(planet.density_g_cm3, 2)}
                unit="g/cm³"
                subValue="Bulk Structure"
              />
              <MetricCard
                label="Morphology"
                value={planet.planet_class || "Unclassified"}
              />
            </div>
          </div>

          {/* 2. Orbital Mechanics */}
          <div className="panel">
            <div className="panel-header">
              <span>ORBITAL DYNAMICS & EPHEMERIS</span>
            </div>
            <div className="grid-4col">
              <MetricCard
                label="Orbital Period"
                value={fmt(planet.orbital_period_days, 3)}
                unit="days"
              />
              <MetricCard
                label="Semi-Major Axis"
                value={fmt(planet.semi_major_axis_au, 4)}
                unit="AU"
              />
              <MetricCard
                label="Eccentricity"
                value={planet.eccentricity !== null && planet.eccentricity !== undefined ? planet.eccentricity.toFixed(3) : null}
              />
              <MetricCard
                label="Inclination"
                value={fmt(planet.inclination_deg, 2)}
                unit="deg"
              />
            </div>
          </div>

          {/* 3. Thermodynamics */}
          <div className="panel">
            <div className="panel-header">
              <span>THERMODYNAMICS & STELLAR FLUX</span>
            </div>
            <div className="grid-3col">
              <MetricCard
                label="Equilibrium Temp"
                value={planet.equilibrium_temp_k ? Math.round(planet.equilibrium_temp_k) : null}
                unit="K"
                subValue={planet.equilibrium_temp_k ? `${Math.round(planet.equilibrium_temp_k - 273.15)} °C` : undefined}
                highlight
              />
              <MetricCard
                label="Insolation Flux"
                value={fmt(planet.insolation_earth, 2)}
                unit="S_E"
                subValue="Earth Equivalent"
              />
              <MetricCard
                label="Habitability Regime"
                value={planet.habitability_zone_est || "Undetermined"}
              />
            </div>
          </div>

          {/* 4. Host Star */}
          {planet.star && (
            <div className="panel">
              <div className="panel-header">
                <span>HOST STAR // {planet.star.name}</span>
                <span style={{ color: "var(--text-muted)", fontSize: "0.65rem" }}>
                  SPECTRAL TYPE: {planet.star.spectral_type || "N/A"}
                </span>
              </div>
              <div className="grid-4col">
                <div>
                  <span className="telemetry-item-label">EFFECTIVE TEMP</span>
                  <span className="telemetry-item-val tabular-nums">
                    {planet.star.effective_temp_k ? `${Math.round(planet.star.effective_temp_k)} K` : "—"}
                  </span>
                </div>
                <div>
                  <span className="telemetry-item-label">STELLAR MASS</span>
                  <span className="telemetry-item-val tabular-nums">
                    {fmt(planet.star.mass_solar, 2, "M_Sun")}
                  </span>
                </div>
                <div>
                  <span className="telemetry-item-label">STELLAR RADIUS</span>
                  <span className="telemetry-item-val tabular-nums">
                    {fmt(planet.star.radius_solar, 2, "R_Sun")}
                  </span>
                </div>
                <div>
                  <span className="telemetry-item-label">METALLICITY [Fe/H]</span>
                  <span className="telemetry-item-val tabular-nums">
                    {planet.star.metallicity_dex !== null && planet.star.metallicity_dex !== undefined
                      ? `${planet.star.metallicity_dex.toFixed(2)} dex`
                      : "—"}
                  </span>
                </div>
              </div>
            </div>
          )}

          {/* 5. Discovery Circumstances */}
          {planet.discovery && (
            <div className="panel">
              <div className="panel-header">
                <span>DISCOVERY CIRCUMSTANCES & BIBLIOGRAPHY</span>
              </div>
              <div className="grid-3col" style={{ marginBottom: "0.75rem" }}>
                <div>
                  <span className="telemetry-item-label">DETECTION METHOD</span>
                  <span className="telemetry-item-val">{planet.discovery.discovery_method}</span>
                </div>
                <div>
                  <span className="telemetry-item-label">DISCOVERY YEAR</span>
                  <span className="telemetry-item-val">{planet.discovery.discovery_year || "—"}</span>
                </div>
                <div>
                  <span className="telemetry-item-label">FACILITY / MISSION</span>
                  <span className="telemetry-item-val">{planet.discovery.discovery_facility || "—"}</span>
                </div>
              </div>
              {planet.discovery.reference_name && (
                <div
                  style={{
                    borderTop: "1px solid var(--border)",
                    paddingTop: "0.5rem",
                    fontSize: "0.7rem",
                    display: "flex",
                    justifyContent: "space-between",
                    color: "var(--text-muted)",
                  }}
                >
                  <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    REFERENCE: {planet.discovery.reference_name}
                  </span>
                  <a
                    href={`https://ui.adsabs.harvard.edu/search/q=${encodeURIComponent(planet.discovery.reference_name)}`}
                    target="_blank"
                    rel="noreferrer"
                    style={{ color: "var(--text-main)", marginLeft: "0.5rem" }}
                  >
                    ADS ↗
                  </a>
                </div>
              )}
            </div>
          )}

          {/* 6. Independent Grounded AI Q&A Panel */}
          <div className="panel">
            <div className="panel-header">
              <span>FACTUAL ARCHIVAL Q&A</span>
              <span style={{ fontSize: "0.65rem", color: "var(--text-dim)" }}>
                MCP → LLM (STATELESS)
              </span>
            </div>

            {/* LLM switch: local Ollama or cloud */}
            {aiProviders.length > 0 && (
              <div style={{ display: "flex", alignItems: "center", gap: "0.35rem", marginBottom: "0.75rem" }}>
                <span style={{ fontSize: "0.65rem", color: "var(--text-dim)" }}>MODEL:</span>
                {aiProviders.map((p) => (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => chooseProvider(p.id)}
                    className={`preset-btn ${aiProvider === p.id ? "active" : ""}`}
                    style={{ fontSize: "0.65rem", padding: "0.2rem 0.5rem" }}
                    disabled={qaLoading || !p.available}
                    title={p.available ? p.model : `${p.label} AI is not configured on the server`}
                  >
                    {p.label.toUpperCase()}
                  </button>
                ))}
                <span style={{ fontSize: "0.65rem", color: "var(--text-dim)" }}>
                  {aiProviders.find((p) => p.id === aiProvider)?.model}
                </span>
              </div>
            )}

            {/* Quick Sample Questions */}
            <div style={{ display: "flex", flexWrap: "wrap", gap: "0.35rem", marginBottom: "0.75rem" }}>
              <span style={{ fontSize: "0.65rem", color: "var(--text-dim)", alignSelf: "center" }}>SAMPLE:</span>
              {[
                "What is the mass?",
                "Is it in the habitable zone?",
                "What star does it orbit?",
                "How was it discovered?",
              ].map((q, idx) => (
                <button
                  key={idx}
                  onClick={() => handleAskQuestion(undefined, q)}
                  className="preset-btn"
                  style={{ fontSize: "0.65rem", padding: "0.2rem 0.4rem" }}
                  disabled={qaLoading}
                >
                  {q}
                </button>
              ))}
            </div>

            {/* Question Input Form */}
            <form onSubmit={handleAskQuestion} style={{ display: "flex", gap: "0.5rem", marginBottom: "0.75rem" }}>
              <input
                type="text"
                value={qaInput}
                onChange={(e) => setQaInput(e.target.value)}
                placeholder="Ask a factual question about this planet (e.g. mass, radius, distance, temperature)..."
                className="search-input"
                disabled={qaLoading}
              />
              {qaLoading ? (
                <button type="button" className="btn-primary" onClick={stopAnswer}>
                  STOP
                </button>
              ) : (
                <button type="submit" className="btn-primary">
                  ASK
                </button>
              )}
            </form>

            {/* Streamed Q&A results: the last few answers, newest first */}
            {history.map((qa) => (
              <div
                key={qa.id}
                style={{
                  backgroundColor: "var(--bg-card)",
                  border: "1px solid var(--border)",
                  padding: "0.85rem",
                  marginTop: "0.5rem",
                }}
              >
                <div
                  style={{
                    color: "var(--text-muted)",
                    fontSize: "0.7rem",
                    marginBottom: "0.35rem",
                    textTransform: "uppercase",
                    letterSpacing: "0.05em",
                  }}
                >
                  QUESTION: {qa.question}
                </div>
                {(qa.answer || qa.status === "streaming") && (
                  <div style={{ color: "var(--text-main)", fontSize: "0.8rem", lineHeight: 1.6, whiteSpace: "pre-wrap" }}>
                    {qa.answer}
                    {qa.status === "streaming" && <span>▍</span>}
                  </div>
                )}
                {qa.status === "stopped" && (
                  <div style={{ color: "var(--text-dim)", fontSize: "0.7rem", marginTop: "0.4rem" }}>
                    STOPPED — the answer above is incomplete.
                  </div>
                )}
                {(qa.status === "interrupted" || qa.status === "error") && (
                  <div style={{ color: "#ff6b6b", fontSize: "0.75rem", marginTop: "0.4rem" }}>
                    {qa.status === "interrupted" ? "INTERRUPTED — " : ""}
                    {qa.message}
                    {qa.answer ? " The text above is incomplete." : ""}
                  </div>
                )}
                {qa.provider && (
                  <div style={{ color: "var(--text-dim)", fontSize: "0.65rem", marginTop: "0.5rem" }}>
                    via {qa.provider.toUpperCase()}
                    {qa.model ? ` · ${qa.model}` : ""}
                    {qa.status === "done" && qa.usage ? ` · ${usageText(qa.usage)}` : ""}
                    {qa.status === "done" && qa.latencyMs != null
                      ? ` · ${(qa.latencyMs / 1000).toFixed(1)} s`
                      : ""}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
