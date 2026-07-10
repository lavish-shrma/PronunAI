import React from 'react';
const Results = ({ data }) => {
  if (!data) return null;

  const { overall_scores, words, mode } = data;

  const getScoreClass = (score) => {
    if (score >= 80) return 'excellent';
    if (score >= 60) return 'good';
    return 'poor';
  };

  const getHighlightClass = (highlight) => {
    return highlight || 'good';
  };

  return (
    <div className="panel results-panel">
      <div className="header" style={{ marginBottom: '2rem' }}>
        <h2>Assessment Results</h2>
        <p>Mode: {mode === 'reference' ? 'Reference Text' : 'Free-form'}</p>
      </div>

      <div className="results-grid">
        <div className="score-card">
          <div className={`score-value ${getScoreClass(overall_scores.pronunciation_score)}`}>
            {overall_scores.pronunciation_score}
          </div>
          <div className="score-label">Overall Pronunciation</div>
        </div>

        <div className="score-card">
          <div className={`score-value ${getScoreClass(overall_scores.accuracy_score)}`}>
            {overall_scores.accuracy_score}
          </div>
          <div className="score-label">Accuracy</div>
        </div>

        <div className="score-card">
          <div className={`score-value ${getScoreClass(overall_scores.fluency_score)}`}>
            {overall_scores.fluency_score}
          </div>
          <div className="score-label">Fluency</div>
        </div>

        {overall_scores.completeness_score !== null && (
          <div className="score-card">
            <div className={`score-value ${getScoreClass(overall_scores.completeness_score)}`}>
              {overall_scores.completeness_score}
            </div>
            <div className="score-label">Completeness</div>
          </div>
        )}
      </div>

      <div className="transcript-section">
        <h3>Transcript Analysis</h3>
        <div className="transcript-box">
          {words.map((w, i) => (
            <span
              key={i}
              className={`word ${getHighlightClass(w.highlight)}`}
              data-expected={w.expected || undefined}
            >
              {w.word}
            </span>
          ))}
        </div>

        <div className="legend">
          <div className="legend-item">
            <div className="legend-color" style={{ background: 'var(--text-main)' }}></div>
            Good
          </div>
          <div className="legend-item">
            <div className="legend-color" style={{ background: 'var(--color-acceptable)' }}></div>
            Acceptable
          </div>
          <div className="legend-item">
            <div className="legend-color" style={{ borderBottom: '2px dotted var(--color-unclear)' }}></div>
            Unclear
          </div>
          <div className="legend-item">
            <div className="legend-color" style={{ background: 'rgba(239, 68, 68, 0.3)' }}></div>
            Mispronunciation
          </div>
          {mode === 'reference' && (
            <>
              <div className="legend-item">
                <div className="legend-color" style={{ background: 'rgba(139, 92, 246, 0.3)' }}></div>
                Insertion
              </div>
              <div className="legend-item">
                <div className="legend-color" style={{ background: 'var(--color-omission)' }}></div>
                Omission
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};

export default Results;
