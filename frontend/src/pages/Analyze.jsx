import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { analyze } from '../api'
import { AlertIcon, ScanIcon, UploadIcon } from '../components/Icons'

const BODY_PARTS = ['Hand', 'Wrist', 'Forearm', 'Elbow', 'Humerus', 'Shoulder', 'Clavicle', 'Ribs', 'Pelvis', 'Hip', 'Femur', 'Knee', 'Tibia / Fibula', 'Ankle', 'Foot', 'Spine', 'Other']
const EMPTY = { name: '', patient_id: '', age: '', sex: '', body_part: '', physician: '', clinical_notes: '' }

export default function Analyze() {
  const navigate = useNavigate()
  const inputRef = useRef(null)
  const [form, setForm] = useState(EMPTY)
  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [dragOver, setDragOver] = useState(false)
  const [busy, setBusy] = useState(false)
  const [progress, setProgress] = useState(0)
  const [error, setError] = useState('')

  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview])

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }))

  const pick = (f) => {
    if (!f) return
    if (!f.type.startsWith('image/')) {
      setError('Please choose an image file (JPG, PNG, TIFF…).')
      return
    }
    setError('')
    setFile(f)
    setPreview(URL.createObjectURL(f))
  }

  const submit = async (e) => {
    e.preventDefault()
    if (!form.name.trim()) return setError('Patient name is required.')
    if (!file) return setError('Please upload an X-ray image.')
    const fd = new FormData()
    Object.entries(form).forEach(([k, v]) => fd.append(k, v))
    fd.append('image', file)
    setBusy(true)
    setError('')
    setProgress(0)
    try {
      const study = await analyze(fd, setProgress)
      navigate(`/studies/${study.id}`)
    } catch (err) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>New analysis</h1>
          <p>Register the patient, attach the radiograph and run AI fracture detection.</p>
        </div>
      </header>

      <form className="analyze-grid" onSubmit={submit}>
        <section className="card">
          <h2 className="card-title">Patient information</h2>
          <div className="form-grid">
            <label className="field span-2">
              <span>Full name <em>*</em></span>
              <input value={form.name} onChange={set('name')} placeholder="e.g. Amina El Idrissi" required />
            </label>
            <label className="field">
              <span>Patient ID / MRN</span>
              <input value={form.patient_id} onChange={set('patient_id')} placeholder="Optional" />
            </label>
            <label className="field">
              <span>Age</span>
              <input type="number" min="0" max="120" value={form.age} onChange={set('age')} placeholder="Years" />
            </label>
            <label className="field">
              <span>Sex</span>
              <select value={form.sex} onChange={set('sex')}>
                <option value="">Select…</option>
                <option>Female</option>
                <option>Male</option>
                <option>Other</option>
              </select>
            </label>
            <label className="field">
              <span>Body region</span>
              <select value={form.body_part} onChange={set('body_part')}>
                <option value="">Select…</option>
                {BODY_PARTS.map((b) => <option key={b}>{b}</option>)}
              </select>
            </label>
            <label className="field span-2">
              <span>Referring physician</span>
              <input value={form.physician} onChange={set('physician')} placeholder="Dr. …" />
            </label>
            <label className="field span-2">
              <span>Clinical history / indication</span>
              <textarea rows={3} value={form.clinical_notes} onChange={set('clinical_notes')} placeholder="Mechanism of injury, symptoms, point tenderness…" />
            </label>
          </div>
        </section>

        <section className="card">
          <h2 className="card-title">Radiograph</h2>
          <div
            className={`dropzone${dragOver ? ' over' : ''}${preview ? ' has-image' : ''}`}
            onClick={() => inputRef.current.click()}
            onDragOver={(e) => { e.preventDefault(); setDragOver(true) }}
            onDragLeave={() => setDragOver(false)}
            onDrop={(e) => { e.preventDefault(); setDragOver(false); pick(e.dataTransfer.files[0]) }}
            role="button"
            tabIndex={0}
            onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && inputRef.current.click()}
          >
            {preview ? (
              <>
                <img src={preview} alt="X-ray preview" />
                {busy && <div className="scanning"><div className="scan-line" /></div>}
              </>
            ) : (
              <div className="dz-empty">
                <UploadIcon width={36} height={36} />
                <strong>Drag & drop the X-ray here</strong>
                <span>or click to browse · JPG, PNG, TIFF up to 15 MB</span>
              </div>
            )}
            <input ref={inputRef} type="file" accept="image/*" hidden onChange={(e) => pick(e.target.files[0])} />
          </div>
          {file && <p className="file-meta">{file.name} · {(file.size / 1024 / 1024).toFixed(2)} MB</p>}

          {error && <div className="alert danger"><AlertIcon /> {error}</div>}

          <button className="btn primary lg block" disabled={busy}>
            {busy ? (
              <><span className="spinner" /> {progress < 100 ? `Uploading ${progress}%` : 'Analysing radiograph…'}</>
            ) : (
              <><ScanIcon /> Run fracture detection</>
            )}
          </button>
        </section>
      </form>
    </div>
  )
}
