import { useState, useEffect, useRef } from "react"
import { motion, AnimatePresence, useInView, useMotionValue, useSpring, useTransform } from "framer-motion"
import { useAuth } from "../context/AuthContext"

const API = "http://127.0.0.1:8000"

const CATEGORY_STYLE = {
  pending:       { label: "⏳ Awaiting Gate Check", bg: "#1a1d27", border: "#2d3148", text: "#94a3b8" },
  passed:        { label: "🔵 Passed",              bg: "#0c1e2d", border: "#1e3a5f", text: "#93c5fd" },
  needs_review:  { label: "🟡 Needs Review",        bg: "#2d1f0e", border: "#78350f", text: "#fcd34d" },
  likely_fraud:  { label: "🔴 Likely Fraud",        bg: "#2d1515", border: "#7f1d1d", text: "#fca5a5" },
  new_applicant: { label: "🟢 New Applicant",       bg: "#0f2318", border: "#14532d", text: "#86efac" },
}

const BOARD_ORDER = ["pending", "passed", "needs_review", "likely_fraud", "new_applicant"]

// ─── Animated count badge ──────────────────────────────────────────────
function CountBadge({ value, style }) {
  const motionVal = useMotionValue(0)
  const spring     = useSpring(motionVal, { duration: 500, bounce: 0 })
  const display    = useTransform(spring, v => Math.round(v))

  useEffect(() => { motionVal.set(value) }, [value])

  return (
    <motion.span
      key={value}
      initial={{ scale: 1.3 }}
      animate={{ scale: 1 }}
      transition={{ type: "spring", stiffness: 400, damping: 15 }}
      style={style}
    >
      <motion.span>{display}</motion.span>
    </motion.span>
  )
}

export default function SubmissionsPage() {
  const { token } = useAuth()
  const headers    = { Authorization: `Bearer ${token}` }

  const [board, setBoard]       = useState(null)
  const [loading, setLoading]   = useState(true)
  const [busy, setBusy]         = useState(null)
  const [detail, setDetail]     = useState(null)
  const [view, setView]         = useState("board")

  async function loadBoard() {
    setLoading(true)
    try {
      const res  = await fetch(`${API}/submissions/board`, { headers })
      const data = await res.json()
      setBoard(data)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { loadBoard() }, [])

  async function checkGate(id) {
    setBusy(id)
    try {
      await fetch(`${API}/submissions/${id}/check-gate`, { method: "POST", headers })
      await loadBoard()
    } finally {
      setBusy(null)
    }
  }

  async function runAnalysis(id) {
    setBusy(id)
    try {
      const res  = await fetch(`${API}/submissions/${id}/run-analysis`, { method: "POST", headers })
      const data = await res.json()
      setDetail(null)
      await loadBoard()
      setView("analyzed")
      setDetail({ ...data, _justAnalyzed: true })
    } finally {
      setBusy(null)
    }
  }

  return (
    <div style={{ padding: "0 0 2rem" }}>

      <motion.div
        initial={{ opacity: 0, y: -6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        style={{ marginBottom: 20 }}
      >
        <h2 style={{ fontSize: 20, fontWeight: 600, color: "var(--color-text-primary)", margin: "0 0 4px" }}>
          Applicant Submissions
        </h2>
        <p style={{ fontSize: 12, color: "var(--color-text-tertiary)", margin: 0 }}>
          Check identity verification first, then run full document + network analysis
        </p>
      </motion.div>

      {/* View toggle — sliding pill */}
      <div style={{
        display: "flex", gap: 2, marginBottom: 20,
        background: "#141621", borderRadius: 10, padding: 3, width: "fit-content"
      }}>
        {[
          { key: "board",    label: "🗂 Submission Board" },
          { key: "analyzed", label: "✅ Analyzed Documents" }
        ].map(t => {
          const isActive = view === t.key
          return (
            <motion.button
              key={t.key}
              onClick={() => setView(t.key)}
              whileTap={{ scale: 0.97 }}
              style={{
                position: "relative", padding: "8px 18px",
                borderRadius: 8, border: "none",
                cursor: "pointer", fontSize: 13, fontWeight: 500,
                background: "transparent",
                color: isActive ? "#fff" : "#94a3b8",
                zIndex: 1
              }}
            >
              {isActive && (
                <motion.div
                  layoutId="view-pill"
                  transition={{ type: "spring", stiffness: 400, damping: 32 }}
                  style={{
                    position: "absolute", inset: 0,
                    background: "#6366f1", borderRadius: 8, zIndex: -1
                  }}
                />
              )}
              {t.label}
            </motion.button>
          )
        })}
      </div>

      {loading && (
        <motion.div
          animate={{ opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 1.4, repeat: Infinity }}
          style={{ fontSize: 13, color: "var(--color-text-tertiary)" }}
        >
          Loading...
        </motion.div>
      )}

      <AnimatePresence mode="wait">
        {!loading && board && view === "board" && (
          <motion.div key="board-view" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}>
            <BoardView
              board={board}
              busy={busy}
              onCardClick={setDetail}
              onCheckGate={checkGate}
            />
          </motion.div>
        )}

        {!loading && board && view === "analyzed" && (
          <motion.div key="analyzed-view" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}>
            <AnalyzedList items={board.analyzed || []} onCardClick={setDetail} />
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {detail && (
          <DetailModal
            data={detail}
            busy={busy}
            onClose={() => setDetail(null)}
            onRunAnalysis={runAnalysis}
          />
        )}
      </AnimatePresence>
    </div>
  )
}

// ─── 4-category board ──────────────────────────────────────────────────
function BoardView({ board, busy, onCardClick, onCheckGate }) {
  return (
    <motion.div
      initial="hidden"
      animate="visible"
      variants={{ visible: { transition: { staggerChildren: 0.07 } } }}
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
        gap: 14
      }}
    >
      {BOARD_ORDER.map(cat => {
        const style = CATEGORY_STYLE[cat]
        const items = board[cat] || []

        return (
          <motion.div
            key={cat}
            variants={{
              hidden:  { opacity: 0, y: 14 },
              visible: { opacity: 1, y: 0, transition: { duration: 0.35, ease: "easeOut" } }
            }}
            style={{
              background: "#141621", border: "1px solid #2d3148",
              borderRadius: 12, padding: 14, minHeight: 200
            }}
          >
            <div style={{
              display: "flex", justifyContent: "space-between",
              alignItems: "center", marginBottom: 12
            }}>
              <span style={{ fontSize: 12, fontWeight: 600, color: style.text }}>
                {style.label}
              </span>
              <CountBadge
                value={items.length}
                style={{
                  fontSize: 11, background: style.border, color: style.text,
                  padding: "1px 8px", borderRadius: 10, display: "inline-block",
                  minWidth: 18, textAlign: "center"
                }}
              />
            </div>

            {items.length === 0 && (
              <motion.div
                animate={{ opacity: [0.5, 0.8, 0.5] }}
                transition={{ duration: 2.5, repeat: Infinity }}
                style={{ fontSize: 11, color: "#475569", textAlign: "center", padding: "20px 0" }}
              >
                Empty
              </motion.div>
            )}

            <AnimatePresence>
              {items.map(item => (
                <motion.div
                  key={item.submission_id}
                  layout
                  initial={{ opacity: 0, y: 8, scale: 0.96 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.15 } }}
                  whileHover={{
                    y: -3, scale: 1.01,
                    boxShadow: "0 8px 20px rgba(0,0,0,0.25)",
                    borderColor: style.text
                  }}
                  transition={{ type: "spring", stiffness: 300, damping: 24 }}
                  onClick={() => onCardClick(item)}
                  style={{
                    background: style.bg, border: `1px solid ${style.border}`,
                    borderRadius: 10, padding: "10px 12px", marginBottom: 8,
                    cursor: "pointer"
                  }}
                >
                  <div style={{ fontSize: 13, fontWeight: 500, color: "#e2e8f0", marginBottom: 4 }}>
                    {item.applicant_name}
                  </div>
                  <div style={{ fontSize: 10, color: "#64748b" }}>
                    PAN: {item.declared_pan || "—"} · {item.document_count} doc(s)
                    {item.has_selfie ? " · 📷" : ""}
                  </div>

                  {cat === "pending" && (
                    <motion.button
                      whileHover={{ scale: 1.03 }}
                      whileTap={{ scale: 0.96 }}
                      disabled={busy === item.submission_id}
                      onClick={e => { e.stopPropagation(); onCheckGate(item.submission_id) }}
                      style={{
                        marginTop: 8, width: "100%", padding: "6px 0",
                        borderRadius: 6, border: "none", fontSize: 11, fontWeight: 600,
                        cursor: busy === item.submission_id ? "wait" : "pointer",
                        background: "#6366f1", color: "#fff"
                      }}
                    >
                      <AnimatePresence mode="wait">
                        {busy === item.submission_id ? (
                          <motion.span key="checking" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                            Checking...
                          </motion.span>
                        ) : (
                          <motion.span key="check" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                            Check Gate
                          </motion.span>
                        )}
                      </AnimatePresence>
                    </motion.button>
                  )}
                </motion.div>
              ))}
            </AnimatePresence>
          </motion.div>
        )
      })}
    </motion.div>
  )
}

// ─── Analyzed documents list ──────────────────────────────────────────
function AnalyzedList({ items, onCardClick }) {
  if (items.length === 0) {
    return (
      <motion.div
        initial={{ opacity: 0 }} animate={{ opacity: 1 }}
        style={{
          background: "var(--color-background-secondary)",
          border: "0.5px solid var(--color-border-tertiary)",
          borderRadius: 12, padding: 40, textAlign: "center",
          fontSize: 13, color: "var(--color-text-tertiary)"
        }}
      >
        No analyzed documents yet.
      </motion.div>
    )
  }

  return (
    <motion.div initial="hidden" animate="visible" variants={{ visible: { transition: { staggerChildren: 0.05 } } }}>
      {items.map(item => (
        <motion.div
          key={item.submission_id}
          variants={{ hidden: { opacity: 0, y: 10 }, visible: { opacity: 1, y: 0 } }}
          whileHover={{ y: -2, scale: 1.005, boxShadow: "0 8px 20px rgba(0,0,0,0.2)" }}
          whileTap={{ scale: 0.99 }}
          onClick={() => onCardClick(item)}
          style={{
            background: "#1a1d27", border: "1px solid #2d3148",
            borderRadius: 12, padding: "16px 20px", marginBottom: 10,
            cursor: "pointer", display: "flex",
            justifyContent: "space-between", alignItems: "center"
          }}
        >
          <div>
            <div style={{ fontSize: 14, fontWeight: 500, color: "#e2e8f0", marginBottom: 4 }}>
              {item.applicant_name}
            </div>
            <div style={{ fontSize: 11, color: "#64748b" }}>
              PAN: {item.declared_pan || "—"} · Report ID: {item.report_id?.slice(0, 8)}...
            </div>
          </div>
          <motion.span
            whileHover={{ x: 3 }}
            style={{ fontSize: 11, color: "#6366f1" }}
          >
            View report →
          </motion.span>
        </motion.div>
      ))}
    </motion.div>
  )
}

// ─── Detail / action modal ────────────────────────────────────────────
function DetailModal({ data, busy, onClose, onRunAnalysis }) {
  const gate    = data.gate_result || data.gate_result === null ? data.gate_result : null
  const status  = data.status
  const canRunAnalysis = ["passed", "needs_review", "new_applicant"].includes(status)

  return (
    <motion.div
      initial={{ opacity: 0, backdropFilter: "blur(0px)" }}
      animate={{ opacity: 1, backdropFilter: "blur(4px)" }}
      exit={{ opacity: 0, backdropFilter: "blur(0px)" }}
      onClick={onClose}
      style={{
        position: "fixed", inset: 0, background: "rgba(0,0,0,0.6)",
        display: "flex", alignItems: "center", justifyContent: "center",
        zIndex: 100, padding: 24, overflowY: "auto"
      }}
    >
      <motion.div
        initial={{ scale: 0.94, opacity: 0, y: 12 }}
        animate={{ scale: 1, opacity: 1, y: 0 }}
        exit={{ scale: 0.96, opacity: 0, y: 8 }}
        transition={{ type: "spring", stiffness: 340, damping: 28 }}
        onClick={e => e.stopPropagation()}
        style={{
          background: "#1a1d27", border: "1px solid #2d3148",
          borderRadius: 16, padding: 28, maxWidth: 640,
          width: "100%", maxHeight: "85vh", overflowY: "auto"
        }}
      >
        <motion.div
          initial="hidden" animate="visible"
          variants={{ visible: { transition: { staggerChildren: 0.06, delayChildren: 0.05 } } }}
        >
          {/* Header */}
          <motion.div
            variants={{ hidden: { opacity: 0, y: 6 }, visible: { opacity: 1, y: 0 } }}
            style={{ marginBottom: 16 }}
          >
            <div style={{ fontSize: 17, fontWeight: 600, color: "#e2e8f0" }}>
              {data.applicant_name}
            </div>
            <div style={{ fontSize: 12, color: "#64748b" }}>
              PAN: {data.declared_pan || "—"} · Aadhaar: {data.declared_aadhaar || "—"}
            </div>
          </motion.div>

          {/* Submitted details */}
          {(data.loan_type || data.branch) && (
            <motion.div
              variants={{ hidden: { opacity: 0, y: 6 }, visible: { opacity: 1, y: 0 } }}
              style={{
                background: "#141621", borderRadius: 8, padding: "10px 14px",
                fontSize: 12, color: "#94a3b8", marginBottom: 16, lineHeight: 1.7
              }}
            >
              Loan: {data.loan_type} · ₹{data.loan_amount?.toLocaleString?.() || data.loan_amount}<br/>
              Branch: {data.branch || "—"} · Documents: {data.document_count ?? "—"}<br/>
              Selfie provided: {data.has_selfie ? "Yes" : "No"}
            </motion.div>
          )}

          {/* Gate findings */}
          {gate && (
            <motion.div
              variants={{ hidden: { opacity: 0, y: 6 }, visible: { opacity: 1, y: 0 } }}
              style={{ marginBottom: 16 }}
            >
              <div style={{ fontSize: 11, fontWeight: 600, color: "#64748b", textTransform: "uppercase", marginBottom: 8 }}>
                Why is this here?
              </div>
              {(gate.findings || []).map((f, i) => (
                <motion.div
                  key={i}
                  initial={{ opacity: 0, x: -6 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.1 + i * 0.04 }}
                  style={{
                    fontSize: 12, color: "#cbd5e1", lineHeight: 1.7,
                    marginBottom: 6, padding: "8px 12px",
                    background: "#141621", borderRadius: 6
                  }}
                >
                  {f}
                </motion.div>
              ))}
              {gate.face_verification?.findings?.map((f, i) => (
                <motion.div
                  key={`f${i}`}
                  initial={{ opacity: 0, x: -6 }}
                  animate={{ opacity: 1, x: 0 }}
                  transition={{ delay: 0.15 + i * 0.04 }}
                  style={{
                    fontSize: 12, color: "#cbd5e1", lineHeight: 1.7,
                    marginBottom: 6, padding: "8px 12px",
                    background: "#141621", borderRadius: 6
                  }}
                >
                  👤 {f}
                </motion.div>
              ))}
            </motion.div>
          )}

          {/* Analysis results, if analyzed */}
          {data.combined_risk_score !== undefined && (
            <motion.div
              variants={{ hidden: { opacity: 0, y: 6 }, visible: { opacity: 1, y: 0 } }}
              style={{ marginBottom: 16 }}
            >
              <div style={{ fontSize: 11, fontWeight: 600, color: "#64748b", textTransform: "uppercase", marginBottom: 8 }}>
                Analysis Result
              </div>
              {data.gate_origin_note && (
  <motion.div
    initial={{ opacity: 0, y: 6 }}
    animate={{ opacity: 1, y: 0 }}
    style={{
      background: data.gate_origin_status === "needs_review" ? "#2d1f0e" : "#0c1e2d",
      border: `1px solid ${data.gate_origin_status === "needs_review" ? "#78350f" : "#1e3a5f"}`,
      borderRadius: 8, padding: "10px 14px", fontSize: 12,
      color: data.gate_origin_status === "needs_review" ? "#fcd34d" : "#93c5fd",
      marginBottom: 10, lineHeight: 1.6
    }}
  >
    {data.gate_origin_note}
  </motion.div>
)}
              <motion.div
                initial={{ scale: 0.97 }}
                animate={{ scale: 1 }}
                transition={{ delay: 0.2, type: "spring", stiffness: 300 }}
                style={{
                  background: "#0f2318", border: "1px solid #14532d",
                  borderRadius: 8, padding: "12px 14px", fontSize: 13, color: "#86efac"
                }}
              >
                Combined Risk Score: <strong>{data.combined_risk_score}/100</strong>
                {data.report_id && (
                  <div style={{ fontSize: 11, color: "#64748b", marginTop: 4 }}>
                    Report ID: {data.report_id}
                  </div>
                )}
              </motion.div>

              {data.network_analysis && !data.network_analysis.skipped && (
                <motion.div
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: 0.25 }}
                  style={{
                    marginTop: 10, background: "#141621", borderRadius: 8,
                    padding: "10px 14px", fontSize: 12, color: "#94a3b8"
                  }}
                >
                  🌐 Network Layer: {data.network_analysis.network_score}/100 — {data.network_analysis.risk_level}
                  {data.network_analysis.flags?.map((f, i) => (
                    <div key={i} style={{ marginTop: 4 }}>{f}</div>
                  ))}
                </motion.div>
              )}
            </motion.div>
          )}

          {/* Action button */}
          {canRunAnalysis && (
  <>
    <div style={{
      fontSize: 11, fontWeight: 600, color: "#64748b",
      textTransform: "uppercase", marginBottom: 8,
      display: "flex", alignItems: "center", gap: 6
    }}>
      <motion.span
        animate={{ opacity: [1, 0.4, 1] }}
        transition={{ duration: 1.6, repeat: Infinity }}
        style={{ width: 6, height: 6, borderRadius: "50%", background: "#6366f1", display: "inline-block" }}
      />
      Next Step
    </div>
    <motion.button
      variants={{ hidden: { opacity: 0, y: 6 }, visible: { opacity: 1, y: 0 } }}
      whileHover={{ scale: 1.01, boxShadow: "0 6px 24px rgba(99,102,241,0.45)" }}
      whileTap={{ scale: 0.98 }}
      animate={!busy ? {
        boxShadow: [
          "0 0 0 0 rgba(99,102,241,0.4)",
          "0 0 0 8px rgba(99,102,241,0)",
        ]
      } : {}}
      transition={!busy ? { boxShadow: { duration: 1.8, repeat: Infinity, ease: "easeOut" } } : {}}
      disabled={busy}
      onClick={() => onRunAnalysis(data.submission_id)}
      style={{
        width: "100%", padding: 14, marginBottom: 10,
        background: busy ? "#1e2235" : "linear-gradient(135deg, #6366f1, #8b5cf6)",
        color: "#fff", border: "none", borderRadius: 10,
        fontSize: 14, fontWeight: 700,
        cursor: busy ? "wait" : "pointer"
      }}
    >
      <AnimatePresence mode="wait">
        {busy ? (
          <motion.span key="running" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
            <motion.span
              style={{ width: 14, height: 14, borderRadius: "50%", border: "2px solid #475569", borderTopColor: "#fff", display: "inline-block" }}
              animate={{ rotate: 360 }}
              transition={{ duration: 0.7, repeat: Infinity, ease: "linear" }}
            />
            Running Document + Network Analysis...
          </motion.span>
        ) : (
          <motion.span key="run" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
            ▶ Run Full Analysis (Document + Network)
          </motion.span>
        )}
      </AnimatePresence>
    </motion.button>
  </>
)}

          <motion.button
            variants={{ hidden: { opacity: 0, y: 6 }, visible: { opacity: 1, y: 0 } }}
            whileHover={{ scale: 1.01, background: "#374159" }}
            whileTap={{ scale: 0.98 }}
            onClick={onClose}
            style={{
              width: "100%", padding: 10, background: "#2d3148",
              border: "none", borderRadius: 8, color: "#e2e8f0",
              fontSize: 13, cursor: "pointer"
            }}
          >
            Close
          </motion.button>
        </motion.div>
      </motion.div>
    </motion.div>
  )
}