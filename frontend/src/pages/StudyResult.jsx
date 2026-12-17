import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { fileUrl, getStudy } from '../api'
import CompareSlider from '../components/CompareSlider'
import { AlertIcon, CheckIcon, DownloadIcon, FileIcon, PrintIcon, ScanIcon, ShieldIcon, SparkIcon } from '../components/Icons'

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
  const so = study.second_opinion
  const anat = Object.fromEntries((report.sites || []).map((s) => [s.id, s]))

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

      <section className="summary-grid">
        <div className="card summary-card">
          <span className="eyebrow"><SparkIcon width={16} height={16} /> Summary for the treating physician</span>
          <p>{report.summary}</p>
          {report.body_part_identified && <small>Region identified on image: <b>{report.body_part_identified}</b></small>}
          {study.report_note && (
            <div className="alert warn"><AlertIcon /> AI narrative unavailable, so the structured template was used. {study.report_note}</div>
          )}
        </div>
        <div className={`card second-card ${so ? (so.agrees ? 'agree' : 'disagree') : ''}`}>
          <span className="eyebrow"><ShieldIcon width={16} height={16} /> Second opinion</span>
          {so ? (
            <>
              <div className="gauge">
                <strong>{(so.fracture_probability * 100).toFixed(0)}%</strong>
                <span>fracture probability</span>
              </div>
              <div className={`conf-bar ${so.fracture_probability >= 0.8 ? 'high' : so.fracture_probability >= 0.5 ? 'mid' : 'ok'}`}>
                <span style={{ width: `${so.fracture_probability * 100}%` }} />
              </div>
              <p className="agree-line">{so.agrees ? '✓ Agrees with the detector' : '⚠ Disagrees with the detector: review carefully'}</p>
              <small>{so.model}</small>
            </>
          ) : (
            <p className="muted">Medical classifier not available for this study (model still downloading or disabled).</p>
          )}
        </div>
      </section>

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
                    <strong>#{d.id} {/^fractur/i.test(d.label) ? 'Fracture' : `${d.label} fracture`}</strong>
                    <small>{anat[d.id]?.anatomical_location || d.location}</small>
                    {anat[d.id]?.description && <small className="desc">{anat[d.id].description}</small>}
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
            <small>{report_source_label(study)} · {study.engine}</small>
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

        {report.attention_areas?.length > 0 && (
          <>
            <h3>Areas requiring attention</h3>
            <div className="attention">
              {report.attention_areas.map((a) => (
                <div key={a.area} className="attention-item">
                  <AlertIcon width={18} height={18} />
                  <div><strong>{a.area}</strong><span>{a.reason}</span></div>
                </div>
              ))}
            </div>
          </>
        )}

        <h3>Recommendations for the physician</h3>
        <ul className="recs">{report.recommendations.map((r) => <li key={r}>{r}</li>)}</ul>

        <div className="two-col">
          {report.suggested_imaging?.length > 0 && (
            <div>
              <h3>Suggested further imaging</h3>
              <ul className="recs">{report.suggested_imaging.map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
          )}
          {report.red_flags?.length > 0 && (
            <div>
              <h3 className="red">Red flags to check</h3>
              <ul className="recs">{report.red_flags.map((r) => <li key={r}>{r}</li>)}</ul>
            </div>
          )}
        </div>

        <p className="disclaimer">
          This AI-generated report is for clinical decision support only and is not a diagnosis. Subtle or non-displaced
          fractures may be missed. All results must be confirmed by a qualified physician.
        </p>
      </section>
    </div>
  )
}

function report_source_label(study) {
  if (study.report_source === 'gemini') return `Drafted by Google Gemini (${study.llm_model})`
  if (study.report_source === 'openai' || study.report_source === 'llm') return `Drafted by OpenAI${study.llm_model ? ` (${study.llm_model})` : ''}`
  return 'Structured template narrative'
}
