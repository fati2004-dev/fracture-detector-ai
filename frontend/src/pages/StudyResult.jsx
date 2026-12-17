import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { fileUrl, getStudy } from '../api'
import CompareSlider from '../components/CompareSlider'
import { AlertIcon, CheckIcon, DownloadIcon, FileIcon, PrintIcon, ScanIcon } from '../components/Icons'

const VIEWS = [
  { key: 'slider', label: 'Comparison slider' },
  { key: 'side', label: 'Side by side' },
  { key: 'enhanced', label: 'Enhanced film' },
]

const confClass = (c) => (c >= 0.8 ? 'high' : c >= 0.6 ? 'mid' : 'low')

export default function StudyResult() {
  const { id } = useParams()
  const [study, setStudy] = useState(null)
  const [error, setError] = useState('')
  const [view, setView] = useState('slider')

  useEffect(() => {
    setStudy(null)
    getStudy(id).then(setStudy).catch((e) => setError(e.message))
  }, [id])

  if (error) return <div className="page"><div className="alert danger"><AlertIcon /> {error}</div></div>
  if (!study) return <div className="page center"><span className="spinner dark" /> Loading study…</div>

  const { patient, detections, report, files } = study
  const positive = study.fracture_detected

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <span className="eyebrow">Study {study.id}</span>
          <h1>{patient.name}</h1>
          <p>
            {[patient.age && `${patient.age} y`, patient.sex, patient.body_part, patient.patient_id && `MRN ${patient.patient_id}`]
              .filter(Boolean).join(' · ') || 'No demographics recorded'} · {study.created_display}
          </p>
        </div>
        <div className="head-actions no-print">
          <a className="btn primary" href={fileUrl(`${files.report}?download=1`)}><DownloadIcon /> Download PDF report</a>
          <button className="btn ghost" onClick={() => window.print()}><PrintIcon /> Print</button>
          <Link className="btn ghost" to="/analyze"><ScanIcon /> New analysis</Link>
        </div>
      </header>

      <div className={`verdict ${positive ? 'danger' : 'ok'}`}>
        {positive ? <AlertIcon width={28} height={28} /> : <CheckIcon width={28} height={28} />}
        <div>
          <strong>{positive ? `${detections.length} suspected fracture site${detections.length > 1 ? 's' : ''} detected` : 'No fracture detected'}</strong>
          <span>{positive ? 'Findings require physician review and clinical correlation.' : 'No region exceeded the detection threshold.'}</span>
        </div>
        <span className={`urgency ${report.urgency}`}>Priority: {report.urgency}</span>
      </div>

      <div className="result-grid">
        <section className="card viewer-card">
          <div className="tabs no-print" role="tablist">
            {VIEWS.map((v) => (
              <button key={v.key} role="tab" aria-selected={view === v.key} className={view === v.key ? 'active' : ''} onClick={() => setView(v.key)}>
                {v.label}
              </button>
            ))}
          </div>
          <div className="viewer">
            {view === 'slider' && <CompareSlider before={fileUrl(files.original)} after={fileUrl(files.annotated)} />}
            {view === 'side' && <img src={fileUrl(files.comparison)} alt="Original and AI analysis side by side" />}
            {view === 'enhanced' && <img src={fileUrl(files.enhanced)} alt="Contrast-enhanced radiograph" />}
          </div>
          <p className="hint no-print">Drag the handle to compare the original film with the AI-enhanced, annotated image.</p>
        </section>

        <aside className="card">
          <h2 className="card-title">Detected findings</h2>
          {positive ? (
            <ul className="findings">
              {detections.map((d) => (
                <li key={d.id}>
                  <img src={fileUrl(files.findings[d.id])} alt={`Finding ${d.id}`} />
                  <div>
                    <strong>#{d.id} {d.label} fracture</strong>
                    <small>{d.location}</small>
                    <div className="conf">
                      <div className={`conf-bar ${confClass(d.confidence)}`}><span style={{ width: `${d.confidence * 100}%` }} /></div>
                      <b>{(d.confidence * 100).toFixed(1)}%</b>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <div className="empty-ok"><CheckIcon width={40} height={40} /><p>The model did not identify any fracture on this radiograph.</p></div>
          )}
        </aside>
      </div>

      <section className="card report">
        <div className="report-head">
          <FileIcon width={24} height={24} />
          <div>
            <h2>Radiology report</h2>
            <small>{report_source_label(study.report_source)} · {study.engine}</small>
          </div>
        </div>

        <dl className="patient-table">
          <div><dt>Patient</dt><dd>{patient.name}</dd></div>
          <div><dt>Age / Sex</dt><dd>{patient.age || '–'} / {patient.sex || '–'}</dd></div>
          <div><dt>Region</dt><dd>{patient.body_part || '–'}</dd></div>
          <div><dt>Referring physician</dt><dd>{patient.physician || '–'}</dd></div>
          <div className="wide"><dt>Clinical history</dt><dd>{patient.clinical_notes || '–'}</dd></div>
        </dl>

        <h3>Findings</h3>
        <p>{report.findings}</p>
        <h3>Impression</h3>
        <p className="pre">{report.impression}</p>
        <h3>Recommendations</h3>
        <ul className="recs">{report.recommendations.map((r) => <li key={r}>{r}</li>)}</ul>

        <p className="disclaimer">
          This AI-generated report is for clinical decision support only and is not a diagnosis. Subtle or non-displaced
          fractures may be missed. All results must be confirmed by a qualified physician.
        </p>
      </section>
    </div>
  )
}

function report_source_label(src) {
  return src === 'llm' ? 'AI-drafted narrative' : 'Structured template narrative'
}
