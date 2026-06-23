export default function InvestigationPanel({ investigation }) {
  if (!investigation) return null

  const { fraud_patterns_detected, executive_summary,
          final_recommendation, investigation_narrative,
          model } = investigation

  const isHigh = final_recommendation?.includes("HOLD")
  const isMed  = final_recommendation?.includes("SENIOR")

  const colour = isHigh ? "#ef4444" : isMed ? "#f59e0b" : "#22c55e"
  const bg     = isHigh ? "#2d1515" : isMed ? "#2d1f0e" : "#0f2318"
  const border = isHigh ? "#7f1d1d" : isMed ? "#78350f" : "#14532d"

  return (
    <div style={{ marginTop: 16 }}>

      {/* Header */}
      <div style={{
        background: "#1a1d27",
        border: "1px solid #2d3148",
        borderRadius: 12, padding: 20,
        marginBottom: 12
      }}>
        <div style={{
          display: "flex", justifyContent: "space-between",
          alignItems: "center", marginBottom: 12
        }}>
          <div style={{
            fontSize: 13, fontWeight: 500, color: "#e2e8f0"
          }}>
            🤖 AI Investigation Report
          </div>
          <div style={{
            fontSize: 10, color: "#64748b",
            background: "#141621", padding: "3px 8px",
            borderRadius: 8
          }}>
            {model}
          </div>
        </div>

        {/* Executive summary */}
        <div style={{
          background: bg, border: `1px solid ${border}`,
          borderRadius: 8, padding: "12px 14px",
          fontSize: 13, color: colour, lineHeight: 1.6,
          marginBottom: 12
        }}>
          {executive_summary}
        </div>

        {/* Detected patterns */}
        {fraud_patterns_detected?.length > 0 && (
          <div style={{ marginBottom: 12 }}>
            <div style={{
              fontSize: 11, color: "#64748b",
              textTransform: "uppercase",
              letterSpacing: "0.06em", marginBottom: 8
            }}>
              Fraud Patterns Detected
            </div>
            <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
              {fraud_patterns_detected.map((p, i) => (
                <span key={i} style={{
                  fontSize: 11, padding: "3px 10px",
                  background: "#2d1515", color: "#fca5a5",
                  borderRadius: 12
                }}>
                  {p}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Final recommendation */}
        <div style={{
          background: "#141621", borderRadius: 8,
          padding: "10px 14px", fontSize: 12,
          color: colour, lineHeight: 1.6
        }}>
          <strong>Recommendation: </strong>
          {final_recommendation}
        </div>
      </div>

      {/* Full narrative */}
      <div style={{
        background: "#1a1d27",
        border: "1px solid #2d3148",
        borderRadius: 12, padding: 20
      }}>
        <div style={{
          fontSize: 11, color: "#64748b",
          textTransform: "uppercase",
          letterSpacing: "0.06em", marginBottom: 12
        }}>
          Full Investigation Narrative
        </div>
        <pre style={{
          fontSize: 11, color: "#94a3b8",
          lineHeight: 1.8, whiteSpace: "pre-wrap",
          fontFamily: "monospace",
          maxHeight: 400, overflowY: "auto",
          margin: 0
        }}>
          {investigation_narrative}
        </pre>
      </div>
    </div>
  )
}