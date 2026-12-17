import { useOutletContext } from 'react-router-dom'
import { AlertIcon, ShieldIcon, SparkIcon } from '../components/Icons'

export default function About() {
  const { health } = useOutletContext()
  return (
    <div className="page narrow">
      <header className="page-head">
        <div>
          <h1>About & safety</h1>
          <p>How OsteoScan AI works and how its results should be used.</p>
        </div>
      </header>

      <section className="card prose">
        <h2><SparkIcon /> Pipeline</h2>
        <ol>
          <li><b>Pre-processing</b>: the radiograph is resized, denoised and contrast-equalised (CLAHE) with light sharpening so cortical lines stand out.</li>
          <li><b>Detection</b>: an object-detection model (YOLO, trained on fracture-type X-ray data) proposes regions.</li>
          <li><b>Filtering</b>: only fracture classes above the confidence threshold are kept; duplicate overlapping boxes are merged. Normal and healthy regions are never drawn.</li>
          <li><b>Reporting</b>: findings, impression, recommendations and priority are drafted in radiology style and exported as a PDF.</li>
        </ol>
        <dl className="kv">
          <div><dt>Engine</dt><dd>{health?.engine ?? '–'}</dd></div>
          <div><dt>Confidence threshold</dt><dd>{health ? `${Math.round(health.confidence_threshold * 100)}%` : '–'}</dd></div>
          <div><dt>Narrative</dt><dd>{health ? (health.llm ? 'LLM-assisted' : 'Structured template') : '–'}</dd></div>
        </dl>
      </section>

      <section className="card prose">
        <h2><ShieldIcon /> Intended use</h2>
        <p>This tool is a decision-support aid for trained healthcare professionals. It is not a certified medical device and does not replace a radiologist’s reading.</p>
        <div className="alert warn"><AlertIcon /> Small, non-displaced, stress or occult fractures may not be visible on plain film or may be missed by the model. When clinical suspicion is high, obtain further imaging.</div>
      </section>
    </div>
  )
}
