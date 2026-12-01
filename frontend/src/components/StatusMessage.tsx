import React from "react";

const panel: React.CSSProperties = {
  border: "1px solid var(--border)",
  backgroundColor: "var(--bg-card)",
  fontFamily: "var(--font-mono)",
};

// Loading panel with spinner glyph
export const LoadingState: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <div
    style={{
      ...panel,
      display: "flex",
      flexDirection: "column",
      alignItems: "center",
      justifyContent: "center",
      padding: "5rem 0",
      color: "var(--text-muted)",
    }}
  >
    <div style={{ fontSize: "1.25rem", marginBottom: "0.5rem" }}>⚙</div>
    <span>{children}</span>
  </div>
);

// Error panel with an optional retry button
export const ErrorState: React.FC<{ title: string; message: string; onRetry?: () => void }> = ({
  title,
  message,
  onRetry,
}) => (
  <div style={{ ...panel, padding: "2rem", textAlign: "center" }}>
    <div style={{ color: "var(--text-main)", marginBottom: "0.5rem" }}>{title}</div>
    <div style={{ color: "var(--text-muted)", marginBottom: onRetry ? "1rem" : 0 }}>{message}</div>
    {onRetry && (
      <button onClick={onRetry} className="btn-primary">
        RETRY
      </button>
    )}
  </div>
);
