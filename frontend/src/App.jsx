import React, { useState, useRef } from 'react';
import { Upload, Mic, AlertCircle, Loader2 } from 'lucide-react';
import Results from './Results';

function App() {
  const [file, setFile] = useState(null);
  const [referenceText, setReferenceText] = useState('');
  const [consent, setConsent] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [results, setResults] = useState(null);

  const fileInputRef = useRef(null);

  const checkAudioDuration = (audioFile) => {
    return new Promise((resolve, reject) => {
      const audioContext = new (window.AudioContext || window.webkitAudioContext)();
      const reader = new FileReader();

      reader.onload = function (e) {
        audioContext.decodeAudioData(e.target.result)
          .then((buffer) => {
            const duration = buffer.duration;
            if (duration < 30 || duration > 45) {
              reject(new Error(`Audio duration is ${duration.toFixed(1)}s. Must be between 30 and 45 seconds.`));
            } else {
              resolve(true);
            }
          })
          .catch((err) => {
            reject(new Error('Failed to decode audio file. Make sure it is a valid audio format.'));
          });
      };

      reader.onerror = () => {
        reject(new Error('Failed to read file.'));
      };

      reader.readAsArrayBuffer(audioFile);
    });
  };

  const handleFileChange = async (e) => {
    const selectedFile = e.target.files[0];
    if (!selectedFile) return;

    setError(null);
    setResults(null);

    if (!selectedFile.type.startsWith('audio/')) {
      setError('Please select a valid audio file (wav, mp3, m4a).');
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
      return;
    }

    try {
      await checkAudioDuration(selectedFile);
      setFile(selectedFile);
    } catch (err) {
      setError(err.message);
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!file) {
      setError('Please upload an audio file.');
      return;
    }

    if (!consent) {
      setError('You must provide consent to process your audio.');
      return;
    }

    setLoading(true);
    setError(null);
    setResults(null);

    const formData = new FormData();
    formData.append('audio', file);
    formData.append('consent', consent.toString());
    if (referenceText.trim()) {
      formData.append('reference_text', referenceText.trim());
    }

    try {
      const response = await fetch('/api/assess', {
        method: 'POST',
        body: formData,
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail?.message || data.detail || 'An error occurred during assessment.');
      }

      setResults(data);
    } catch (err) {
      setError(err.message || 'Failed to connect to the server.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container">
      <div className="header">
        <h1>Pronunciation AI</h1>
        <p>Get instant feedback on your spoken English</p>
      </div>

      <div className="panel">
        <form onSubmit={handleSubmit}>

          {error && (
            <div className="error-message">
              <AlertCircle size={18} style={{ display: 'inline', marginRight: '0.5rem', verticalAlign: 'middle' }} />
              {error}
            </div>
          )}

          <div className="form-group">
            <label className="form-label">Upload Recording (30-45s)</label>
            <input
              type="file"
              accept="audio/*"
              onChange={handleFileChange}
              ref={fileInputRef}
              className="form-input-file"
              disabled={loading}
            />
            {file && <p style={{ marginTop: '0.5rem', fontSize: '0.9rem', color: 'var(--color-good)' }}>✓ Selected: {file.name}</p>}
          </div>

          <div className="form-group">
            <label className="form-label">Reference Text (Optional)</label>
            <textarea
              className="form-textarea"
              placeholder="If you are reading a specific script, paste it here to enable precise omission and insertion tracking..."
              value={referenceText}
              onChange={(e) => setReferenceText(e.target.value)}
              disabled={loading}
            ></textarea>
          </div>

          <div className="checkbox-group">
            <input
              type="checkbox"
              id="consent"
              checked={consent}
              onChange={(e) => setConsent(e.target.checked)}
              disabled={loading}
            />
            <label htmlFor="consent" className="checkbox-label">
              I consent to my audio being processed for pronunciation assessment. I understand that my recording is not stored permanently.
            </label>
          </div>

          <div style={{ marginTop: '2rem' }}>
            <button
              type="submit"
              className="btn"
              disabled={!file || !consent || loading}
            >
              {loading ? (
                <>
                  <Loader2 className="animate-spin" size={20} style={{ animation: 'spin 1s linear infinite' }} />
                  Processing Audio... (This takes a few seconds)
                </>
              ) : (
                <>
                  <Mic size={20} />
                  Analyze Pronunciation
                </>
              )}
            </button>
          </div>
        </form>
      </div>

      {results && <Results data={results} />}

      <style>{`
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </div>
  );
}

export default App;
