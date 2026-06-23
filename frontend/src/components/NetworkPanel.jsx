const SCORE_COLOUR = s =>
  s >= 60 ? "#ef4444" : s >= 30 ? "#f59e0b" : "#22c55e"

function ScoreBar({ label, score }) {
  return (
    <div style={{ marginBottom: 14 }}>
      <div style={{
        display: "flex", justifyContent: "space-between",
        fontSize: 12, color: "#94a3b8", marginBottom: 5
      }}>
        <span>{label}</span>
        <span style={{ color: SCORE_COLOUR(score), fontWeight: 600 }}>
          {score}/100
        </span>
      </div>
      <div style={{
        height: 6, background: "#141621",
        borderRadius: 3, overflow: "hidden"
      }}>
        <div style={{
          height: "100%", width: `${score}%`,
          background: SCORE_COLOUR(score),
          borderRadius: 3, transition: "width 1s ease"
        }} />
      </div>
    </div>
  )
}

export default function NetworkPanel({ data }) {
  const net = data.network_analysis
  const comp = data.components

  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>

      {/* Network Score Card */}
      <div style={{
        background: "#1a1d27", border: "1px solid #2d3148",
        borderRadius: 12, padding: 20
      }}>
        <div style={{
          fontSize: 11, fontWeight: 500, color: "#94a3b8",
          marginBottom: 16, textTransform: "uppercase", letterSpacing: "0.06em"
        }}>
          Network Threat Score
        </div>

        <div style={{
          fontSize: 36, fontWeight: 700,
          color: SCORE_COLOUR(net.network_score), marginBottom: 4
        }}>
          {net.network_score}
          <span style={{ fontSize: 16, color: "#475569" }}>/100</span>
        </div>
        <div style={{ fontSize: 14, color: "#94a3b8", marginBottom: 20 }}>
          {net.risk_level}
        </div>
        <div style={{
          fontSize: 12, color: "#64748b",
          background: "#141621", borderRadius: 8,
          padding: "10px 12px", marginBottom: 20
        }}>
          {net.action}
        </div>

        <ScoreBar label="Isolation Forest" score={net.component_scores.isolation_forest} />
        <ScoreBar label="LSTM Sequence"    score={net.component_scores.lstm_sequence} />
        <ScoreBar label="Device Fingerprint" score={net.component_scores.device_fingerprint} />
      </div>

      {/* Request Info + Flags */}
      <div style={{
        background: "#1a1d27", border: "1px solid #2d3148",
        borderRadius: 12, padding: 20
      }}>
        <div style={{
          fontSize: 11, fontWeight: 500, color: "#94a3b8",
          marginBottom: 16, textTransform: "uppercase", letterSpacing: "0.06em"
        }}>
          Request Details
        </div>

        {/* Request info */}
        {[
          ["IP Address",   data.request_info.ip],
          ["User Agent",   data.request_info.user_agent],
          ["Hour",         `${data.request_info.hour}:00`],
          ["File Size",    `${data.file_size_mb} MB`],
          ["Fingerprint",  comp.device_fingerprint.fingerprint],
        ].map(([k, v]) => (
          <div key={k} style={{
            display: "flex", justifyContent: "space-between",
            padding: "8px 0",
            borderBottom: "1px solid #1e2235",
            fontSize: 12
          }}>
            <span style={{ color: "#64748b" }}>{k}</span>
            <span style={{
              color: "#94a3b8", maxWidth: 200,
              overflow: "hidden", textOverflow: "ellipsis",
              whiteSpace: "nowrap"
            }}>{v}</span>
          </div>
        ))}

        {/* Flags */}
        {net.flags.length > 0 && (
          <div style={{ marginTop: 16 }}>
            <div style={{
              fontSize: 11, color: "#64748b",
              marginBottom: 8, textTransform: "uppercase",
              letterSpacing: "0.06em"
            }}>
              Network Flags
            </div>
            {net.flags.map((f, i) => (
              <div key={i} style={{
                fontSize: 12, color: "#fcd34d",
                background: "#2d1f0e",
                borderRadius: 6, padding: "8px 10px",
                marginBottom: 6, lineHeight: 1.5
              }}>
                {f}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}