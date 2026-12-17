import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { listStudies } from '../api'
import { ArrowIcon, FileIcon, ScanIcon, ShieldIcon, SparkIcon, UploadIcon, UserIcon } from '../components/Icons'

const STEPS = [
  { icon: UserIcon, title: 'Register patient', text: 'Enter the patient’s details and clinical history.' },
  { icon: UploadIcon, title: 'Upload radiograph', text: 'Drop in an X-ray image (JPG, PNG, TIFF).' },
  { icon: SparkIcon, title: 'AI detection', text: 'The model enhances the film and flags fracture sites only.' },
  { icon: FileIcon, title: 'Clinical report', text: 'Review the comparison and download the signed-ready PDF.' },
]

export default function Home() {
  const [studies, setStudies] = useState([])

  useEffect(() => {
    listStudies().then(setStudies).catch(() => {})
  }, [])

  const positive = studies.filter((s) => s.fracture_detected).length

  return (
    <div className="page">
      <section className="hero">
        <div>
          <span className="eyebrow"><ShieldIcon width={16} height={16} /> AI-assisted radiology</span>
          <h1>Fracture detection on X-rays, with a report ready for the clinician.</h1>
          <p>Upload a radiograph, and OsteoScan AI enhances the image, marks suspected fracture sites and drafts a structured musculoskeletal report for physician review.</p>
          <div className="hero-actions">
            <Link to="/analyze" className="btn primary lg"><ScanIcon /> Start new analysis</Link>
            <Link to="/studies" className="btn ghost lg">View patient studies</Link>
          </div>
        </div>
        <div className="hero-visual" aria-hidden="true">
          <div className="scan-card">
            <div className="scan-line" />
            <svg viewBox="0 0 200 260" className="xray-art">
              <path d="M88 20c-10 0-14 12-8 20l6 70-6 70c-6 8-2 20 8 20s14-10 10-18l-2-72 2-72c4-8 0-18-10-18z" />
              <path d="M118 30c-9 0-12 10-7 17l5 62-5 64c-5 7-2 17 7 17s12-9 8-16l-2-65 2-62c4-7 1-17-8-17z" />
              <rect x="70" y="95" width="40" height="34" rx="4" className="hit" />
            </svg>
            <div className="scan-badge">Oblique fracture · 87%</div>
          </div>
        </div>
      </section>

      <section className="stats">
        <div className="stat"><small>Total studies</small><strong>{studies.length}</strong></div>
        <div className="stat danger"><small>Fracture positive</small><strong>{positive}</strong></div>
        <div className="stat ok"><small>No fracture</small><strong>{studies.length - positive}</strong></div>
      </section>

      <section>
        <h2 className="section-title">How it works</h2>
        <div className="steps">
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <div className="step card" key={title}>
              <span className="step-num">{i + 1}</span>
              <Icon width={26} height={26} />
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
          ))}
        </div>
      </section>

      {studies.length > 0 && (
        <section>
          <div className="section-head">
            <h2 className="section-title">Recent studies</h2>
            <Link to="/studies" className="link">See all <ArrowIcon width={16} height={16} /></Link>
          </div>
          <div className="recent">
            {studies.slice(0, 4).map((s) => (
              <Link to={`/studies/${s.id}`} key={s.id} className="card recent-item">
                <strong>{s.patient.name}</strong>
                <small>{s.patient.body_part || 'Radiograph'} · {s.created_display}</small>
                <span className={`pill ${s.fracture_detected ? 'danger' : 'ok'}`}>
                  {s.fracture_detected ? `${s.detections.length} fracture site(s)` : 'No fracture'}
                </span>
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
