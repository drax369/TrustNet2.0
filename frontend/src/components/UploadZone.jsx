import { useRef } from "react"

export default function UploadZone({ file, onFileSelect, onAnalyze, loading }) {
  const inputRef = useRef()

  function handleDrop(e) {
    e.preventDefault()
    const f = e.dataTransfer.files[0]
    if (f) onFileSelect(f)
  }

  return (
    <div style={{
      background: "#1a1d27",
      border: "1px solid #2d3148",
      borderRadius: 12, padding: 32
    }}>
      <div style={{ fontSize: 15, fontWeight: 500, color: "#e2e8f0", marginBottom: 20 }}>
        Upload Financial Document
      </div>

      {/* Drop zone */}
      <div
        onDrop={handleDrop}
        onDragOver={e => e.preventDefault()}
        onClick={() => inputRef.current.click()}
        style={{
          border: "2px dashed " + (file ? "#6366f1" : "#2d3148"),
          borderRadius: 10, padding: "40px 24px",
          textAlign: "center", cursor: "pointer",
          background: file ? "#1e1f3a" : "#141621",
          transition: "all 0.2s", marginBottom: 20
        }}
      >
        <input
          ref={inputRef} type="file"
          accept=".pdf,.jpg,.jpeg,.png"
          style={{ display: "none" }}
          onChange={e => onFileSelect(e.target.files[0])}
        />
        <div style={{ fontSize: 32, marginBottom: 10 }}>
          {file ? "📄" : "⬆️"}
        </div>
        {file ? (
          <>
            <div style={{ color: "#a5b4fc", fontWeight: 500, fontSize: 14 }}>
              {file.name}
            </div>
            <div style={{ color: "#64748b", fontSize: 12, marginTop: 4 }}>
              {(file.size / 1024).toFixed(1)} KB — Click to change
            </div>
          </>
        ) : (
          <>
            <div style={{ color: "#94a3b8", fontSize: 14 }}>
              Drop a PDF or image here, or click to browse
            </div>
            <div style={{ color: "#475569", fontSize: 12, marginTop: 4 }}>
              Supports PDF, JPG, PNG
            </div>
          </>
        )}
      </div>

      <button
        onClick={onAnalyze}
        disabled={!file || loading}
        style={{
          width: "100%", padding: "14px",
          background: file && !loading
            ? "linear-gradient(135deg, #6366f1, #8b5cf6)"
            : "#1e2235",
          color: file && !loading ? "#fff" : "#475569",
          border: "none", borderRadius: 8,
          fontSize: 14, fontWeight: 600,
          cursor: file && !loading ? "pointer" : "not-allowed",
          transition: "all 0.2s"
        }}
      >
        {loading ? "🔍 Analysing document..." : "🛡️ Run TrustNet Analysis"}
      </button>
    </div>
  )
}