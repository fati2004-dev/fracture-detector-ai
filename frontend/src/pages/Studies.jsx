import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { deleteStudy, fileUrl, listStudies } from '../api'
import { AlertIcon, DownloadIcon, ScanIcon, SearchIcon, TrashIcon } from '../components/Icons'

export default function Studies() {
  const [studies, setStudies] = useState(null)
  const [error, setError] = useState('')
  const [query, setQuery] = useState('')
  const [filter, setFilter] = useState('all')

  useEffect(() => {
    listStudies().then(setStudies).catch((e) => setError(e.message))
  }, [])

  const shown = useMemo(() => {
    const q = query.trim().toLowerCase()
    return (studies || []).filter((s) => {
      if (filter === 'positive' && !s.fracture_detected) return false
      if (filter === 'negative' && s.fracture_detected) return false
      return !q || [s.patient.name, s.patient.patient_id, s.patient.body_part, s.id].some((v) => v?.toLowerCase().includes(q))
    })
  }, [studies, query, filter])

  const remove = async (s) => {
    if (!window.confirm(`Delete the study for ${s.patient.name}? This cannot be undone.`)) return
    await deleteStudy(s.id)
    setStudies((list) => list.filter((x) => x.id !== s.id))
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Patient studies</h1>
          <p>All analysed radiographs and their reports.</p>
        </div>
        <Link to="/analyze" className="btn primary"><ScanIcon /> New analysis</Link>
      </header>

      <div className="toolbar">
        <label className="search">
          <SearchIcon />
          <input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search by name, MRN, region…" />
        </label>
        <div className="segmented">
          {[['all', 'All'], ['positive', 'Fracture'], ['negative', 'No fracture']].map(([k, l]) => (
            <button key={k} className={filter === k ? 'active' : ''} onClick={() => setFilter(k)}>{l}</button>
          ))}
        </div>
      </div>

      {error && <div className="alert danger"><AlertIcon /> {error}</div>}
      {!studies && !error && <div className="center"><span className="spinner dark" /> Loading…</div>}

      {studies && (
        shown.length === 0 ? (
          <div className="card empty">
            <p>{studies.length ? 'No studies match your search.' : 'No studies yet. Run your first analysis.'}</p>
          </div>
        ) : (
          <div className="card table-card">
            <table className="table">
              <thead>
                <tr><th>Patient</th><th>Region</th><th>Date</th><th>Result</th><th>Priority</th><th /></tr>
              </thead>
              <tbody>
                {shown.map((s) => (
                  <tr key={s.id}>
                    <td>
                      <Link to={`/studies/${s.id}`} className="patient-cell">
                        <img src={fileUrl(s.files.annotated)} alt="" />
                        <span><strong>{s.patient.name}</strong><small>{s.patient.patient_id || s.id}</small></span>
                      </Link>
                    </td>
                    <td>{s.patient.body_part || '–'}</td>
                    <td>{s.created_display}</td>
                    <td><span className={`pill ${s.fracture_detected ? 'danger' : 'ok'}`}>{s.fracture_detected ? `${s.detections.length} site(s)` : 'Negative'}</span></td>
                    <td><span className={`urgency small ${s.report.urgency}`}>{s.report.urgency}</span></td>
                    <td className="row-actions">
                      <a className="icon-btn" title="Download report" href={fileUrl(`${s.files.report}?download=1`)}><DownloadIcon /></a>
                      <button className="icon-btn danger" title="Delete study" onClick={() => remove(s)}><TrashIcon /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
    </div>
  )
}
