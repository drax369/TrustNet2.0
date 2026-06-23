const STATUS_STYLE = {
  high:    { bg: "#2d1515", border: "#7f1d1d", text: "#fca5a5", bar: "#ef4444" },
  medium:  { bg: "#2d1f0e", border: "#78350f", text: "#fcd34d", bar: "#f59e0b" },
  clean:   { bg: "#0f2318", border: "#14532d", text: "#86efac", bar: "#22c55e" },
  skipped: { bg: "#1a1d27", border: "#2d3148", text: "#64748b", bar: "#334155" },
}

function LayerRow({ layer }) {
  const s = STATUS_STYLE[layer.status] || STATUS_STYLE.skipped

  return (
    <div style={{
      background: s.bg, border: `1px solid ${s.border}`,
      borderRadius: 10, padding: "14px 16px", marginBottom: 8
    }}>
      <div style={{
        display: "flex", justifyContent: "space-between",
        alignItems: "center", marginBottom: 8
      }}>
        <div style={{ fontSize: 13, fontWeight: 500, color: "#e2e8f0" }}>
          {layer.layer}
        </div>
        <div style={{
          fontSize: 12, color: s.text,
          fontWeight: 600
        }}>
          {layer.skipped ? "Skipped" : `${layer.score}/100`}
        </div>
      </div>

      {/* Score bar */}
      {!layer.skipped && (
        <div style={{
          height: 4, background: "#1a1d27",
          borderRadius: 2, overflow: "hidden"
        }}>
          <div style={{
            height: "100%", width: `${layer.score}%`,
            background: s.bar, borderRadius: 2,
            transition: "width 1s ease"
          }} />
        </div>
      )}
    </div>
  )
}

export default function LayerBreakdown({ report }) {
  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>

      {/* Layer health */}
      <div style={{
        background: "#1a1d27", border: "1px solid #2d3148",
        borderRadius: 12, padding: 20
      }}>
        <div style={{
          fontSize: 13, fontWeight: 500, color: "#94a3b8",
          marginBottom: 14, textTransform: "uppercase",
          letterSpacing: "0.06em", fontSize: 11
        }}>
          Layer Health
        </div>
        {report.layer_health.map(layer => (
          <LayerRow key={layer.layer_key} layer={layer} />
        ))}
      </div>

      {/* Plain English Report */}
      <div style={{
        background: "#1a1d27", border: "1px solid #2d3148",
        borderRadius: 12, padding: 20
      }}>
        <div style={{
          fontSize: 11, fontWeight: 500, color: "#94a3b8",
          marginBottom: 14, textTransform: "uppercase",
          letterSpacing: "0.06em"
        }}>
          Officer Report
        </div>
        <pre style={{
          fontSize: 11, color: "#94a3b8",
          lineHeight: 1.8, whiteSpace: "pre-wrap",
          fontFamily: "monospace",
          maxHeight: 380, overflowY: "auto"
        }}>
          {report.plain_english_report}
        </pre>
      </div>
    </div>
  )
}