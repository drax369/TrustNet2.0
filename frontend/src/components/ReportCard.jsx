import { RadialBarChart, RadialBar, ResponsiveContainer } from "recharts"

const COLOURS = {
  red:   { bg: "#2d1515", border: "#7f1d1d", text: "#fca5a5", accent: "#ef4444" },
  amber: { bg: "#2d1f0e", border: "#78350f", text: "#fcd34d", accent: "#f59e0b" },
  green: { bg: "#0f2318", border: "#14532d", text: "#86efac", accent: "#22c55e" },
}

export default function ReportCard({ report }) {
  const colour = COLOURS[report.risk_colour] || COLOURS.amber
  const score  = report.combined_risk_score

  const chartData = [{ value: score, fill: colour.accent }]

  return (
    <div style={{
      background: colour.bg,
      border: `1px solid ${colour.border}`,
      borderRadius: 12, padding: 24,
      marginBottom: 16,
      display: "grid",
      gridTemplateColumns: "140px 1fr",
      gap: 24, alignItems: "center"
    }}>
      {/* Score ring */}
      <div style={{ position: "relative", width: 120, height: 120 }}>
        <ResponsiveContainer width="100%" height="100%">
          <RadialBarChart
            innerRadius="70%" outerRadius="100%"
            data={chartData} startAngle={90} endAngle={90 - (score / 100) * 360}
          >
            <RadialBar dataKey="value" background={{ fill: "#1a1d27" }} />
          </RadialBarChart>
        </ResponsiveContainer>
        <div style={{
          position: "absolute", inset: 0,
          display: "flex", flexDirection: "column",
          alignItems: "center", justifyContent: "center"
        }}>
          <div style={{
            fontSize: 24, fontWeight: 700, color: colour.accent
          }}>{score}</div>
          <div style={{ fontSize: 10, color: "#64748b" }}>/ 100</div>
        </div>
      </div>

      {/* Info */}
      <div>
        <div style={{
          fontSize: 20, fontWeight: 700,
          color: colour.text, marginBottom: 6
        }}>
          {report.risk_level}
        </div>
        <div style={{
          fontSize: 13, color: "#94a3b8",
          marginBottom: 12, lineHeight: 1.5
        }}>
          {report.recommended_action}
        </div>

        {/* Flag summary */}
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <span style={{
            fontSize: 12, padding: "3px 10px",
            background: "#1e2235", color: "#94a3b8",
            borderRadius: 20
          }}>
            {report.flags_summary.total_flags} flags total
          </span>
          {report.flags_summary.high_severity > 0 && (
            <span style={{
              fontSize: 12, padding: "3px 10px",
              background: "#2d1515", color: "#fca5a5",
              borderRadius: 20
            }}>
              {report.flags_summary.high_severity} high severity
            </span>
          )}
          {report.flags_summary.medium_severity > 0 && (
            <span style={{
              fontSize: 12, padding: "3px 10px",
              background: "#2d1f0e", color: "#fcd34d",
              borderRadius: 20
            }}>
              {report.flags_summary.medium_severity} medium severity
            </span>
          )}
          <span style={{
            fontSize: 12, padding: "3px 10px",
            background: "#162032", color: "#38bdf8",
            borderRadius: 20
          }}>
            {report.urgency}
          </span>
        </div>
      </div>
    </div>
  )
}