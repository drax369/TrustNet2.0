import { useState, useEffect } from "react"
import { motion, AnimatePresence, useMotionValue, useSpring, useTransform } from "framer-motion"
import { useAuth } from "../context/AuthContext"
import axios from "axios"
import {
  RadarChart, Radar, PolarGrid, PolarAngleAxis,
  ResponsiveContainer, BarChart, Bar, XAxis,
  YAxis, Tooltip, Cell
} from "recharts"

const API = "http://127.0.0.1:8000"

// ─── Animated count-up number ──────────────────────────────────────────
function CountUp({ value, decimals = 0, suffix = "", style }) {
  const motionVal = useMotionValue(0)
  const spring     = useSpring(motionVal, { duration: 900, bounce: 0.15 })
  const display    = useTransform(spring, v => v.toFixed(decimals))

  useEffect(() => { motionVal.set(typeof value === "number" ? value : 0) }, [value])

  if (typeof value !== "number") return <span style={style}>{value}</span>

  return (
    <span style={style}>
      <motion.span>{display}</motion.span>{suffix}
    </span>
  )
}

function StatCard({ label, value, sub, colour, delay = 0 }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: "easeOut" }}
      whileHover={{ y: -3, boxShadow: "0 8px 20px rgba(0,0,0,0.25)", borderColor: colour }}
      style={{
        background: "#1a1d27",
        border: "1px solid #2d3148",
        borderRadius: 12, padding: 20
      }}
    >
      <div style={{
        fontSize: 11, color: "#64748b",
        textTransform: "uppercase",
        letterSpacing: "0.06em", marginBottom: 8
      }}>
        {label}
      </div>
      <div style={{
        fontSize: 28, fontWeight: 700,
        color: colour || "#e2e8f0", marginBottom: 4
      }}>
        <CountUp value={value} />
      </div>
      {sub && (
        <div style={{ fontSize: 12, color: "#64748b" }}>{sub}</div>
      )}
    </motion.div>
  )
}

function SummaryCard({ label, value, colour, delay = 0 }) {
  const isPercent = typeof value === "string" && value.endsWith("%")
  const numericVal = isPercent ? parseFloat(value) : null

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.92 }}
      animate={{ opacity: 1, scale: 1 }}
      transition={{ duration: 0.3, delay, type: "spring", stiffness: 260 }}
      whileHover={{ scale: 1.03 }}
      style={{
        background: "#141621",
        borderRadius: 8, padding: "12px 14px",
        textAlign: "center"
      }}
    >
      <div style={{
        fontSize: 18, fontWeight: 600,
        color: colour, marginBottom: 4
      }}>
        {isPercent
          ? <CountUp value={numericVal} decimals={1} suffix="%" />
          : value}
      </div>
      <div style={{ fontSize: 11, color: "#64748b" }}>
        {label}
      </div>
    </motion.div>
  )
}

export default function MetricsPage() {
  const { token }           = useAuth()
  const [stats,    setStats]    = useState(null)
  const [metrics,  setMetrics]  = useState(null)
  const [loading,  setLoading]  = useState(true)
  const [evalLoading, setEvalLoading] = useState(false)
  const headers = { Authorization: `Bearer ${token}` }

  useEffect(() => { loadData() }, [])

  async function loadData() {
    setLoading(true)
    try {
      const [statsRes] = await Promise.all([
        axios.get(`${API}/feedback/stats`, { headers })
      ])
      setStats(statsRes.data)

      try {
        const evalRes = await axios.get(
          `${API}/evaluation/metrics`, { headers }
        )
        if (!evalRes.data.error) setMetrics(evalRes.data)
      } catch {}

    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  async function runEvaluation() {
    setEvalLoading(true)
    try {
      const res = await axios.post(
        `${API}/evaluation/run`, {}, { headers }
      )
      setMetrics(res.data)
    } catch (e) {
      console.error(e)
    } finally {
      setEvalLoading(false)
    }
  }

  if (loading) return (
    <div style={{
      display: "flex", alignItems: "center",
      justifyContent: "center", height: 400,
      flexDirection: "column", gap: 12
    }}>
      <motion.div
        style={{
          width: 32, height: 32, borderRadius: "50%",
          border: "3px solid #2d3148", borderTopColor: "#6366f1"
        }}
        animate={{ rotate: 360 }}
        transition={{ duration: 0.8, repeat: Infinity, ease: "linear" }}
      />
      <motion.div
        animate={{ opacity: [0.4, 1, 0.4] }}
        transition={{ duration: 1.5, repeat: Infinity }}
        style={{ color: "#64748b", fontSize: 14 }}
      >
        Loading metrics...
      </motion.div>
    </div>
  )

  const radarData = metrics ? [
    { metric: "Precision", value: Math.round(metrics.precision * 100) },
    { metric: "Recall",    value: Math.round(metrics.recall    * 100) },
    { metric: "F1 Score",  value: Math.round(metrics.f1_score  * 100) },
    { metric: "Accuracy",  value: Math.round(metrics.accuracy  * 100) },
    { metric: "ROC-AUC",   value: Math.round(metrics.roc_auc   * 100) },
  ] : []

  const cmData = metrics ? [
    { name: "True Negatives",  value: metrics.true_negatives,  fill: "#22c55e" },
    { name: "True Positives",  value: metrics.true_positives,  fill: "#6366f1" },
    { name: "False Positives", value: metrics.false_positives, fill: "#f59e0b" },
    { name: "False Negatives", value: metrics.false_negatives, fill: "#ef4444" },
  ] : []

  return (
    <div style={{ padding: "0 0 40px" }}>

      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        style={{ marginBottom: 28 }}
      >
        <div style={{
          fontSize: 20, fontWeight: 600,
          color: "#e2e8f0", marginBottom: 4
        }}>
          Metrics & Performance
        </div>
        <div style={{ fontSize: 13, color: "#64748b" }}>
          Live system statistics and AI model evaluation results
        </div>
      </motion.div>

      {/* Feedback stats */}
      <div style={{
        fontSize: 11, fontWeight: 500, color: "#94a3b8",
        textTransform: "uppercase", letterSpacing: "0.06em",
        marginBottom: 12
      }}>
        System Statistics
      </div>
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(160px,1fr))",
        gap: 12, marginBottom: 28
      }}>
        <StatCard
          label="Total Analyses"
          value={stats?.total_analyses || 0}
          sub="All time"
          colour="#6366f1"
          delay={0}
        />
        <StatCard
          label="Confirmed Fraud"
          value={stats?.confirmed_fraud || 0}
          sub={`${((stats?.detection_rate||0)*100).toFixed(1)}% detection rate`}
          colour="#ef4444"
          delay={0.05}
        />
        <StatCard
          label="False Positives"
          value={stats?.false_positives || 0}
          sub={`${((stats?.false_positive_rate||0)*100).toFixed(1)}% FP rate`}
          colour="#f59e0b"
          delay={0.1}
        />
        <StatCard
          label="Pending Review"
          value={stats?.pending_review || 0}
          sub="Awaiting officer decision"
          colour="#94a3b8"
          delay={0.15}
        />
        <StatCard
          label="Fraud Memory"
          value={stats?.fraud_memory_entries || 0}
          sub="Known fraud entities"
          colour="#22c55e"
          delay={0.2}
        />
      </div>

      {/* Evaluation section */}
      <div style={{
        display: "flex", alignItems: "center",
        justifyContent: "space-between", marginBottom: 12
      }}>
        <div style={{
          fontSize: 11, fontWeight: 500, color: "#94a3b8",
          textTransform: "uppercase", letterSpacing: "0.06em"
        }}>
          AI Model Evaluation
        </div>
        <motion.button
          onClick={runEvaluation}
          disabled={evalLoading}
          whileHover={!evalLoading ? { scale: 1.03, boxShadow: "0 4px 16px rgba(99,102,241,0.4)" } : {}}
          whileTap={!evalLoading ? { scale: 0.97 } : {}}
          style={{
            padding: "6px 16px",
            background: evalLoading ? "#1e2235" : "#6366f1",
            color: evalLoading ? "#475569" : "#fff",
            border: "none", borderRadius: 8,
            fontSize: 12, fontWeight: 500,
            cursor: evalLoading ? "not-allowed" : "pointer"
          }}
        >
          <AnimatePresence mode="wait">
            {evalLoading ? (
              <motion.span key="running" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} style={{ display: "inline-flex", alignItems: "center", gap: 6 }}>
                <motion.span
                  style={{ width: 10, height: 10, borderRadius: "50%", border: "2px solid #334155", borderTopColor: "#94a3b8", display: "inline-block" }}
                  animate={{ rotate: 360 }}
                  transition={{ duration: 0.6, repeat: Infinity, ease: "linear" }}
                />
                Running...
              </motion.span>
            ) : (
              <motion.span key="run" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                ▶ Run Evaluation
              </motion.span>
            )}
          </AnimatePresence>
        </motion.button>
      </div>

      <AnimatePresence mode="wait">
        {metrics ? (
          <motion.div
            key="metrics-results"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 16, marginBottom: 24
            }}
          >

            {/* Radar chart */}
            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.05 }}
              style={{
                background: "#1a1d27",
                border: "1px solid #2d3148",
                borderRadius: 12, padding: 20
              }}
            >
              <div style={{
                fontSize: 13, fontWeight: 500,
                color: "#e2e8f0", marginBottom: 16
              }}>
                Model Performance Radar
              </div>
              <ResponsiveContainer width="100%" height={220}>
                <RadarChart data={radarData}>
                  <PolarGrid stroke="#2d3148" />
                  <PolarAngleAxis
                    dataKey="metric"
                    tick={{ fill: "#94a3b8", fontSize: 11 }}
                  />
                  <Radar
                    dataKey="value"
                    stroke="#6366f1"
                    fill="#6366f1"
                    fillOpacity={0.3}
                    isAnimationActive={true}
                    animationDuration={800}
                    animationEasing="ease-out"
                  />
                </RadarChart>
              </ResponsiveContainer>
            </motion.div>

            {/* Confusion matrix bars */}
            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.1 }}
              style={{
                background: "#1a1d27",
                border: "1px solid #2d3148",
                borderRadius: 12, padding: 20
              }}
            >
              <div style={{
                fontSize: 13, fontWeight: 500,
                color: "#e2e8f0", marginBottom: 16
              }}>
                Confusion Matrix
              </div>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={cmData} layout="vertical">
                  <XAxis type="number" tick={{ fill: "#64748b", fontSize: 11 }} />
                  <YAxis
                    type="category" dataKey="name" width={120}
                    tick={{ fill: "#94a3b8", fontSize: 10 }}
                  />
                  <Tooltip
                    contentStyle={{
                      background: "#1a1d27",
                      border: "1px solid #2d3148",
                      borderRadius: 8
                    }}
                  />
                  <Bar
                    dataKey="value" radius={[0,4,4,0]}
                    isAnimationActive={true}
                    animationDuration={700}
                    animationEasing="ease-out"
                  >
                    {cmData.map((entry, i) => (
                      <Cell key={i} fill={entry.fill} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </motion.div>

            {/* Key metrics grid */}
            <motion.div
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4, delay: 0.15 }}
              style={{
                background: "#1a1d27",
                border: "1px solid #2d3148",
                borderRadius: 12, padding: 20,
                gridColumn: "1 / -1"
              }}
            >
              <div style={{
                fontSize: 13, fontWeight: 500,
                color: "#e2e8f0", marginBottom: 16
              }}>
                Evaluation Summary
              </div>
              <div style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(140px,1fr))",
                gap: 12
              }}>
                {[
                  { label: "Accuracy",     value: `${(metrics.accuracy*100).toFixed(1)}%`,  colour: "#22c55e" },
                  { label: "Precision",    value: `${(metrics.precision*100).toFixed(1)}%`, colour: "#6366f1" },
                  { label: "Recall",       value: `${(metrics.recall*100).toFixed(1)}%`,    colour: "#6366f1" },
                  { label: "F1 Score",     value: metrics.f1_score.toFixed(4),              colour: "#6366f1" },
                  { label: "ROC-AUC",      value: metrics.roc_auc.toFixed(4),               colour: "#22c55e" },
                  { label: "FP Rate",      value: `${(metrics.false_positive_rate*100).toFixed(1)}%`, colour: "#f59e0b" },
                  { label: "FN Rate",      value: `${(metrics.false_negative_rate*100).toFixed(1)}%`, colour: "#ef4444" },
                  { label: "Docs Tested",  value: metrics.total_documents,                  colour: "#94a3b8" },
                ].map((m, i) => (
                  <SummaryCard key={m.label} {...m} delay={0.2 + i * 0.04} />
                ))}
              </div>
            </motion.div>
          </motion.div>
        ) : (
          <motion.div
            key="no-metrics"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              background: "#1a1d27",
              border: "1px solid #2d3148",
              borderRadius: 12, padding: 40,
              textAlign: "center", color: "#64748b",
              fontSize: 14, marginBottom: 24
            }}
          >
            No evaluation data yet. Click "Run Evaluation" to test the model
            on the synthetic fraud dataset.
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}