import React, { useState } from 'react';
import axios from 'axios';

const PredictScreen = () => {
  const [image, setImage] = useState(null);
  const [preview, setPreview] = useState(null);
  const [prediction, setPrediction] = useState(null);
  const [loading, setLoading] = useState(false);

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!image) return;

    const formData = new FormData();
    formData.append('image', image);

    try {
      setLoading(true);
      const res = await axios.post('http://localhost:5000/predict', formData);
      setPrediction(res.data);
    } catch (err) {
      console.error(err);
      setPrediction({ error: 'Prediction failed' });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div >
      <h2>🦴 Bone Fracture Detector</h2>

      <form onSubmit={handleUpload} style={{ marginBottom: '1rem' }}>
        <input
          type="file"
          accept="image/*"
          onChange={(e) => {
            const file = e.target.files[0];
            setImage(file);
            setPreview(URL.createObjectURL(file));
          }}
          required
        />
        <button type="submit" disabled={loading} style={{ marginLeft: '10px' }}>
          {loading ? 'Detecting...' : 'Upload & Analyze'}
        </button>
      </form>

      {preview && (
        <div style={{ marginBottom: '1rem' }}>
          <h4>📤 Uploaded Image Preview</h4>
          <img
            src={preview}
            alt="Uploaded preview"
            style={{ maxWidth: '100%', border: '1px solid #ddd', borderRadius: '8px' }}
          />
        </div>
      )}

      {prediction?.error && (
        <p style={{ color: 'red' }}>❌ {prediction.error}</p>
      )}

      {prediction?.image_url && (
        <div>
          <h3> ❌Annotated Result</h3>
          <img
            src={`http://localhost:5000${prediction.image_url}`}
            alt="Prediction result"
            style={{ maxWidth: '100%', border: '2px solid #4CAF50', borderRadius: '8px' }}
          />
          <div style={{ marginTop: '1rem' }}>
            <a
              href={`http://localhost:5000${prediction.report_url}`}
              download="fracture_report.pdf"
              style={{
                padding: '0.5rem 1rem',
                background: '#0077cc',
                color: 'white',
                textDecoration: 'none',
                borderRadius: '4px',
              }}
            >
              📄 Download Medical Report (PDF)
            </a>
          </div>
        </div>
      )}
    </div>
  );
};

export default PredictScreen;
