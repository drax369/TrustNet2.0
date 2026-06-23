import { motion, AnimatePresence } from "framer-motion"
import { useState, useRef, useEffect } from "react"

const API_BASE = "http://localhost:8000"

export default function UploaderPage() {
  const [form, setForm] = useState({
    applicant_name:   "",
    declared_pan:     "",
    declared_aadhaar: "",
    declared_dob:     "",
    declared_address: "",
    loan_type:        "personal",
    loan_amount:      "",
    branch:           "",
  })
  const [selfie,    setSelfie]    = useState(null)
  const [documents, setDocuments] = useState([])
  const [submitting, setSubmitting] = useState(false)
  const [result,     setResult]     = useState(null)
  const [error,      setError]      = useState("")

  function updateField(key, value) {
    setForm(prev => ({ ...prev, [key]: value }))
  }

  async function handleSubmit(e) {
    e.preventDefault()
    setSubmitting(true)
    setError("")

    try {
      const fd = new FormData()
      Object.entries(form).forEach(([k, v]) => fd.append(k, v))
      if (selfie)  fd.append("selfie", selfie)
      documents.forEach(doc => fd.append("documents", doc))

      const res = await fetch(`${API_BASE}/submissions`, {
        method: "POST",
        body: fd
      })
      const data = await res.json()

      if (!res.ok) throw new Error(data.detail || "Submission failed")
      setResult(data)
    } catch (err) {
      setError(err.message || "Something went wrong. Please try again.")
    } finally {
      setSubmitting(false)
    }
  }

  const inputStyle = {
    width: "100%", padding: "10px 14px",
    background: "#141621",
    border: "1px solid #2d3148",
    borderRadius: 8, color: "#e2e8f0",
    fontSize: 14, outline: "none",
    boxSizing: "border-box"
  }
  const labelStyle = {
    fontSize: 12, color: "#94a3b8",
    display: "block", marginBottom: 6
  }
  const fieldWrap = { marginBottom: 16 }

  // ── Success screen ────────────────────────────────────────────────
  if (result) {
    return (
      <div style={{
        minHeight: "100vh", background: "#0f1117",
        display: "flex", alignItems: "center",
        justifyContent: "center", padding: 24
      }}>
        <motion.div
          initial={{ opacity: 0, y: 14, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.4, ease: "easeOut" }}
          style={{
            maxWidth: 460, width: "100%",
            background: "#0f2318", border: "1px solid #14532d",
            borderRadius: 16, padding: 32, textAlign: "center"
          }}
        >
          <motion.div
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ delay: 0.15, type: "spring", stiffness: 200 }}
            style={{ fontSize: 40, marginBottom: 16 }}
          >
            ✅
          </motion.div>
          <div style={{ fontSize: 17, fontWeight: 600, color: "#fff", marginBottom: 10 }}>
            Application Submitted
          </div>
          <div style={{ fontSize: 13, color: "#86efac", marginBottom: 20, lineHeight: 1.6 }}>
            {result.message}
          </div>
          <div style={{
            background: "#141621", borderRadius: 8,
            padding: "12px 16px", fontSize: 11,
            color: "#64748b", wordBreak: "break-all"
          }}>
            Tracking Reference<br />
            <span style={{ color: "#e2e8f0", fontFamily: "monospace", fontSize: 12 }}>
              {result.submission_id}
            </span>
          </div>
          <motion.button
            onClick={() => { setResult(null); setForm({
              applicant_name: "", declared_pan: "", declared_aadhaar: "",
              declared_dob: "", declared_address: "", loan_type: "personal",
              loan_amount: "", branch: ""
            }); setSelfie(null); setDocuments([]) }}
            whileHover={{ scale: 1.02 }}
            whileTap={{ scale: 0.97 }}
            style={{
              marginTop: 20, width: "100%", padding: 12,
              background: "linear-gradient(135deg, #6366f1, #8b5cf6)",
              color: "#fff", border: "none", borderRadius: 8,
              fontSize: 13, fontWeight: 600, cursor: "pointer"
            }}
          >
            Submit Another Application
          </motion.button>
        </motion.div>
      </div>
    )
  }

  // ── Form screen ────────────────────────────────────────────────────
  return (
    <div style={{
      minHeight: "100vh", background: "#0f1117",
      padding: "40px 24px", display: "flex",
      justifyContent: "center"
    }}>
      <motion.div
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.4 }}
        style={{ width: "100%", maxWidth: 520 }}
      >
        {/* Header */}
        <div style={{ textAlign: "center", marginBottom: 32 }}>
          <div style={{
            width: 52, height: 52, margin: "0 auto 14px",
            background: "linear-gradient(135deg, #6366f1, #8b5cf6)",
            borderRadius: 14, display: "flex",
            alignItems: "center", justifyContent: "center",
            fontSize: 24
          }}>🛡️</div>
          <div style={{ fontSize: 21, fontWeight: 700, color: "#fff", marginBottom: 4 }}>
            Loan Application
          </div>
          <div style={{ fontSize: 13, color: "#64748b" }}>
            Submit your details and documents for review
          </div>
        </div>

        <form onSubmit={handleSubmit}>
          <div style={{
            background: "#1a1d27", border: "1px solid #2d3148",
            borderRadius: 16, padding: 28, marginBottom: 16
          }}>
            <div style={{ fontSize: 13, fontWeight: 600, color: "#94a3b8", marginBottom: 16, textTransform: "uppercase", letterSpacing: "0.05em" }}>
              Personal Details
            </div>

            <div style={fieldWrap}>
              <label style={labelStyle}>Full Name *</label>
              <input style={inputStyle} required value={form.applicant_name}
                onChange={e => updateField("applicant_name", e.target.value)}
                placeholder="As per your ID documents" />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
              <div style={fieldWrap}>
                <label style={labelStyle}>PAN Number</label>
                <input style={inputStyle} value={form.declared_pan}
                  onChange={e => updateField("declared_pan", e.target.value.toUpperCase())}
                  placeholder="ABCDE1234F" maxLength={10} />
              </div>
              <div style={fieldWrap}>
                <label style={labelStyle}>Aadhaar Number</label>
                <input style={inputStyle} value={form.declared_aadhaar}
                  onChange={e => updateField("declared_aadhaar", e.target.value)}
                  placeholder="12 digits" maxLength={12} />
              </div>
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
              <div style={fieldWrap}>
                <label style={labelStyle}>Date of Birth</label>
                <input style={inputStyle} type="date" value={form.declared_dob}
                  onChange={e => updateField("declared_dob", e.target.value)} />
              </div>
              <div style={fieldWrap}>
                <label style={labelStyle}>Branch</label>
                <input style={inputStyle} value={form.branch}
                  onChange={e => updateField("branch", e.target.value)}
                  placeholder="Nearest branch" />
              </div>
            </div>

            <div style={fieldWrap}>
              <label style={labelStyle}>Address</label>
              <input style={inputStyle} value={form.declared_address}
                onChange={e => updateField("declared_address", e.target.value)}
                placeholder="Current residential address" />
            </div>

            <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
              <div style={fieldWrap}>
                <label style={labelStyle}>Loan Type</label>
                <select style={inputStyle} value={form.loan_type}
                  onChange={e => updateField("loan_type", e.target.value)}>
                  <option value="personal">Personal</option>
                  <option value="home">Home</option>
                  <option value="business">Business</option>
                  <option value="vehicle">Vehicle</option>
                </select>
              </div>
              <div style={fieldWrap}>
                <label style={labelStyle}>Loan Amount (₹)</label>
                <input style={inputStyle} type="number" value={form.loan_amount}
                  onChange={e => updateField("loan_amount", e.target.value)}
                  placeholder="50000" />
              </div>
            </div>
          </div>

          {/* Photos */}
          <div style={{
            background: "#1a1d27", border: "1px solid #2d3148",
            borderRadius: 16, padding: 28, marginBottom: 16
          }}>
            <div style={{ fontSize: 13, fontWeight: 600, color: "#94a3b8", marginBottom: 16, textTransform: "uppercase", letterSpacing: "0.05em" }}>
              Identity Verification
            </div>

            <SelfieCapture file={selfie} onChange={setSelfie} />
          </div>

          {/* Documents */}
          <div style={{
            background: "#1a1d27", border: "1px solid #2d3148",
            borderRadius: 16, padding: 28, marginBottom: 16
          }}>
            <div style={{ fontSize: 13, fontWeight: 600, color: "#94a3b8", marginBottom: 16, textTransform: "uppercase", letterSpacing: "0.05em" }}>
              Supporting Documents
            </div>
            <MultiFileDropZone
              files={documents}
              onChange={setDocuments}
              hint="Salary slips, bank statements, etc. (PDF)"
            />
          </div>

          <AnimatePresence>
            {error && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                style={{
                  background: "#2d1515", border: "1px solid #7f1d1d",
                  borderRadius: 8, padding: "10px 14px",
                  color: "#fca5a5", fontSize: 13, marginBottom: 16,
                  overflow: "hidden"
                }}
              >
                {error}
              </motion.div>
            )}
          </AnimatePresence>

          <motion.button
            type="submit"
            disabled={submitting}
            whileHover={!submitting ? { scale: 1.01 } : {}}
            whileTap={!submitting ? { scale: 0.98 } : {}}
            style={{
              width: "100%", padding: 14,
              background: submitting ? "#1e2235" : "linear-gradient(135deg, #6366f1, #8b5cf6)",
              color: submitting ? "#475569" : "#fff",
              border: "none", borderRadius: 10,
              fontSize: 14, fontWeight: 600,
              cursor: submitting ? "not-allowed" : "pointer"
            }}
          >
            {submitting ? "Submitting..." : "Submit Application"}
          </motion.button>
        </form>
      </motion.div>
    </div>
  )
}


// ─── Selfie capture/upload component ─────────────────────────────────
function SelfieCapture({ file, onChange }) {
  const [mode, setMode]       = useState("upload")   // "upload" | "camera"
  const [stream, setStream]   = useState(null)
  const [captured, setCaptured] = useState(null)      // preview URL
  const videoRef = useRef(null)
  const canvasRef = useRef(null)

  useEffect(() => {
    if (mode === "camera") startCamera()
    else stopCamera()
    return () => stopCamera()
  }, [mode])

  async function startCamera() {
    try {
      const s = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: "user" }
      })
      setStream(s)
      if (videoRef.current) videoRef.current.srcObject = s
    } catch (err) {
      console.error("Camera access denied:", err)
      setMode("upload")
    }
  }

  function stopCamera() {
    if (stream) {
      stream.getTracks().forEach(t => t.stop())
      setStream(null)
    }
  }

  function capturePhoto() {
    const video  = videoRef.current
    const canvas = canvasRef.current
    if (!video || !canvas) return

    canvas.width  = video.videoWidth
    canvas.height = video.videoHeight
    const ctx = canvas.getContext("2d")
    ctx.drawImage(video, 0, 0)

    canvas.toBlob(blob => {
      const capturedFile = new File([blob], "selfie_capture.jpg", { type: "image/jpeg" })
      onChange(capturedFile)
      setCaptured(URL.createObjectURL(blob))
      stopCamera()
    }, "image/jpeg", 0.92)
  }

  function retake() {
    setCaptured(null)
    onChange(null)
    setMode("camera")
  }

  return (
    <div>
      <label style={{ fontSize: 12, color: "#94a3b8", display: "block", marginBottom: 6 }}>
        Selfie
      </label>

      {/* Mode toggle */}
      <div style={{ display: "flex", gap: 6, marginBottom: 8 }}>
        <button
          type="button"
          onClick={() => { setMode("upload"); setCaptured(null); onChange(null) }}
          style={{
            flex: 1, padding: "6px 10px", fontSize: 11, fontWeight: 500,
            borderRadius: 6, cursor: "pointer",
            border: `1px solid ${mode === "upload" ? "#6366f1" : "#2d3148"}`,
            background: mode === "upload" ? "#6366f120" : "transparent",
            color: mode === "upload" ? "#a5b4fc" : "#64748b"
          }}
        >
          📁 Upload Photo
        </button>
        <button
          type="button"
          onClick={() => { setCaptured(null); onChange(null); setMode("camera") }}
          style={{
            flex: 1, padding: "6px 10px", fontSize: 11, fontWeight: 500,
            borderRadius: 6, cursor: "pointer",
            border: `1px solid ${mode === "camera" ? "#6366f1" : "#2d3148"}`,
            background: mode === "camera" ? "#6366f120" : "transparent",
            color: mode === "camera" ? "#a5b4fc" : "#64748b"
          }}
        >
          📷 Use Camera
        </button>
      </div>

      {/* Upload mode */}
      {mode === "upload" && (
        <label style={{
          display: "flex", flexDirection: "column",
          alignItems: "center", justifyContent: "center",
          height: 160, border: `1.5px dashed ${file ? "#22c55e" : "#2d3148"}`,
          borderRadius: 10, cursor: "pointer",
          background: file ? "#0f2318" : "#141621",
          textAlign: "center"
        }}>
          <input
            type="file"
            accept="image/*"
            onChange={e => onChange(e.target.files[0] || null)}
            style={{ display: "none" }}
          />
          <div style={{ fontSize: 24, marginBottom: 6 }}>
            {file ? "✅" : "📷"}
          </div>
          <div style={{ fontSize: 12, color: file ? "#86efac" : "#64748b" }}>
            {file ? file.name : "A clear live photo of yourself"}
          </div>
        </label>
      )}

      {/* Camera mode */}
      {mode === "camera" && (
        <div style={{
          height: 220, borderRadius: 10, overflow: "hidden",
          background: "#000", position: "relative",
          border: "1.5px solid #2d3148"
        }}>
          {!captured ? (
            <>
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
              <button
                type="button"
                onClick={capturePhoto}
                style={{
                  position: "absolute", bottom: 12, left: "50%",
                  transform: "translateX(-50%)",
                  width: 52, height: 52, borderRadius: "50%",
                  background: "#fff", border: "4px solid #6366f1",
                  cursor: "pointer"
                }}
              />
            </>
          ) : (
            <>
              <img
                src={captured}
                alt="Captured selfie"
                style={{ width: "100%", height: "100%", objectFit: "cover" }}
              />
              <button
                type="button"
                onClick={retake}
                style={{
                  position: "absolute", bottom: 10, left: "50%",
                  transform: "translateX(-50%)",
                  padding: "6px 16px", borderRadius: 20,
                  background: "rgba(0,0,0,0.6)", color: "#fff",
                  border: "1px solid rgba(255,255,255,0.3)",
                  fontSize: 12, cursor: "pointer"
                }}
              >
                ↻ Retake
              </button>
            </>
          )}
          <canvas ref={canvasRef} style={{ display: "none" }} />
        </div>
      )}
    </div>
  )
}

// ─── Reusable multi-file drop zone ───────────────────────────────────
function MultiFileDropZone({ files, onChange, hint }) {
  function handleAdd(e) {
    const newFiles = Array.from(e.target.files || [])
    onChange([...files, ...newFiles])
  }
  function removeAt(idx) {
    onChange(files.filter((_, i) => i !== idx))
  }

  return (
    <div>
      <motion.label
        whileHover={{ borderColor: "#6366f1" }}
        style={{
          display: "flex", flexDirection: "column",
          alignItems: "center", justifyContent: "center",
          height: 84, border: "1.5px dashed #2d3148",
          borderRadius: 10, cursor: "pointer",
          background: "#141621", textAlign: "center",
          marginBottom: files.length ? 10 : 0
        }}
      >
        <input
          type="file"
          accept="application/pdf,image/*"
          multiple
          onChange={handleAdd}
          style={{ display: "none" }}
        />
        <div style={{ fontSize: 20, marginBottom: 4 }}>📄</div>
        <div style={{ fontSize: 11, color: "#64748b" }}>{hint}</div>
      </motion.label>

      <AnimatePresence>
        {files.map((f, i) => (
          <motion.div
            key={f.name + i}
            initial={{ opacity: 0, x: -8 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, height: 0 }}
            style={{
              display: "flex", alignItems: "center",
              justifyContent: "space-between",
              background: "#141621", borderRadius: 8,
              padding: "8px 12px", marginBottom: 6
            }}
          >
            <span style={{ fontSize: 12, color: "#e2e8f0" }}>📎 {f.name}</span>
            <button
              type="button"
              onClick={() => removeAt(i)}
              style={{
                background: "none", border: "none",
                color: "#ef4444", fontSize: 13, cursor: "pointer"
              }}
            >
              ✕
            </button>
          </motion.div>
        ))}
      </AnimatePresence>
    </div>
  )
}