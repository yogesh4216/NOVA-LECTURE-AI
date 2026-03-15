import React, { useState } from 'react';
import './VideoUpload.css';
import { Film, UploadCloud } from 'lucide-react';

function VideoUpload({ onUploadStart, onUploadComplete }) {
    const [activeTab, setActiveTab] = useState('url');
    const [url, setUrl] = useState('');
    const [file, setFile] = useState(null);
    const [isProcessing, setIsProcessing] = useState(false);
    const [error, setError] = useState(null);

    const handleSubmit = async (e) => {
        e.preventDefault();
        setError(null);
        setIsProcessing(true);

        try {
            let response;
            if (activeTab === 'url') {
                if (!url) throw new Error("Please enter a YouTube URL");

                onUploadStart({ type: 'youtube', url });

                response = await fetch('http://localhost:8000/api/upload/youtube', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ url })
                });
            } else {
                if (!file) throw new Error("Please select a video file");

                const fileUrl = URL.createObjectURL(file);
                onUploadStart({ type: 'file', url: fileUrl, file });

                const formData = new FormData();
                formData.append('file', file);

                response = await fetch('http://localhost:8000/api/upload/file', {
                    method: 'POST',
                    body: formData
                });
            }

            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Upload failed");

            // Pass the lecture_id to the parent to start polling
            onUploadComplete(data.lecture_id);

        } catch (err) {
            setError(err.message);
            setIsProcessing(false);
        }
    };

    return (
        <div className="upload-container glass-panel">
            <h2>Upload Lecture Video</h2>
            <p className="subtitle">Amazon Nova 2 Lite will analyze the video to help you learn faster.</p>

            <div className="tabs">
                <button
                    className={`tab ${activeTab === 'url' ? 'active' : ''}`}
                    onClick={() => setActiveTab('url')}
                >
                    YouTube Link
                </button>
                <button
                    className={`tab ${activeTab === 'file' ? 'active' : ''}`}
                    onClick={() => setActiveTab('file')}
                >
                    Upload Local File
                </button>
            </div>

            <form onSubmit={handleSubmit} className="upload-form">
                {activeTab === 'url' ? (
                    <div className="input-group">
                        <input
                            type="text"
                            className="input-field"
                            placeholder="Paste YouTube URL here (e.g. https://youtube.com/watch...)"
                            value={url}
                            onChange={(e) => setUrl(e.target.value)}
                            disabled={isProcessing}
                        />
                    </div>
                ) : (
                    <div className="file-drop-area">
                        <input
                            type="file"
                            accept="video/*, audio/*"
                            onChange={(e) => setFile(e.target.files[0])}
                            className="file-input"
                            disabled={isProcessing}
                        />
                        <div className="file-drop-content">
                            {file ? (
                                <div className="file-selected">
                                    <span className="file-icon"><Film size={28} color="#6366f1" /></span>
                                    <span className="file-name">{file.name}</span>
                                </div>
                            ) : (
                                <>
                                    <span className="drop-icon"><UploadCloud size={48} color="#6366f1" /></span>
                                    <span className="drop-text">Click to browse or drag video here</span>
                                    <span className="drop-hint">Supports MP4, WebM, MP3, WAV</span>
                                </>
                            )}
                        </div>
                    </div>
                )}

                {error && <div className="error-message">{error}</div>}

                <button
                    type="submit"
                    className="btn btn-primary submit-btn"
                    disabled={isProcessing || (activeTab === 'url' && !url) || (activeTab === 'file' && !file)}
                >
                    {isProcessing ? 'Processing (this may take a minute)...' : 'Analyze Lecture'}
                </button>
            </form>
        </div>
    );
}

export default VideoUpload;
