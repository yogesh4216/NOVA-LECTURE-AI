import React from 'react';
import ReactMarkdown from 'react-markdown';
import './LectureSummary.css';
import { FileText } from 'lucide-react';

function LectureSummary({ status, summary, transcript }) {
    const [showTranscript, setShowTranscript] = React.useState(false);

    // Dynamic loading messages based on backend status
    const getLoadingMessage = () => {
        switch (status) {
            case 'transcribing': return 'Transcribing audio...';
            case 'summarizing': return 'Summarizing with Amazon Nova...';
            default: return 'Analyzing lecture with Amazon Nova 2 Lite...';
        }
    };

    // Fallback while loading
    if (!summary && !transcript) {
        return (
            <div className="summary-container glass-panel loading-state">
                <div className="spinner"></div>
                <p>{getLoadingMessage()}</p>
                <p className="loading-hint">This takes about 10-20 seconds now (optimized).</p>
            </div>
        );
    }

    return (
        <div className="summary-container glass-panel">
            <div className="summary-header">
                <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px' }}><FileText size={22} color="#6366f1" /> AI Lecture Summary</h3>
                <span className="model-badge">Amazon Nova 2 Lite</span>
            </div>

            <div className="markdown-content summary-content">
                <ReactMarkdown>{summary}</ReactMarkdown>
            </div>

            <div className="transcript-section">
                <button
                    className="transcript-toggle"
                    onClick={() => setShowTranscript(!showTranscript)}
                >
                    {showTranscript ? 'Hide Full Transcript' : 'Show Full Transcript'}
                </button>

                {showTranscript && (
                    <div className="transcript-content">
                        {transcript || "No transcript available."}
                    </div>
                )}
            </div>
        </div>
    );
}

export default LectureSummary;
