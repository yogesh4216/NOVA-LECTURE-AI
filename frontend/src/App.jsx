import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import VideoUpload from './components/VideoUpload';
import VideoPlayer from './components/VideoPlayer';
import LectureSummary from './components/LectureSummary';
import QuestionBox from './components/QuestionBox';
import StudyMaterials from './components/StudyMaterials';
import './App.css';

function App() {
  const [lectureData, setLectureData] = useState(null); // { id, url, type }
  const [lectureContext, setLectureContext] = useState(null); // { status, transcript, summary }
  const [materials, setMaterials] = useState(null);
  const [isGeneratingMaterials, setIsGeneratingMaterials] = useState(false);
  const [visualKitStatus, setVisualKitStatus] = useState(null);
  const [visualKitUrls, setVisualKitUrls] = useState(null);
  const [videoStatus, setVideoStatus] = useState(null);
  const [videoUrl, setVideoUrl] = useState(null);
  const [error, setError] = useState(null);

  // Poll for lecture processing status
  useEffect(() => {
    if (!lectureData?.id) return;

    // Reset states for a new upload
    setLectureContext(null);
    setMaterials(null);
    setVisualKitStatus(null);
    setVisualKitUrls(null);
    setVideoStatus(null);
    setVideoUrl(null);

    const pollInterval = setInterval(async () => {
      try {
        const res = await fetch(`http://localhost:8000/api/lecture/${lectureData.id}`);
        if (!res.ok) throw new Error("Failed to fetch lecture status");

        const data = await res.json();
        
        // Update context with latest status/data even if not completed
        setLectureContext(data);

        if (data.status === 'completed' || data.status === 'failed') {
          clearInterval(pollInterval);
          if (data.status === 'failed') {
            setError(data.error || "Failed to process lecture");
          }
        }
      } catch (err) {
        console.error("Polling error:", err);
      }
    }, 2000);

    return () => clearInterval(pollInterval);
  }, [lectureData?.id]);

  const handleUploadStart = ({ type, url }) => {
    setError(null);
    setLectureData({ type, url });
    // ID will be set by handleUploadComplete
  };

  const handleUploadComplete = (lectureId) => {
    setLectureData(prev => ({ ...prev, id: lectureId }));
  };

  const handleGenerateMaterials = async () => {
    if (!lectureData?.id) return;

    setIsGeneratingMaterials(true);
    try {
      const res = await fetch('http://localhost:8000/api/study-materials', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lecture_id: lectureData.id })
      });

      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Generation failed");

      const parsedMaterials = JSON.parse(data.materials);
      setMaterials(parsedMaterials);
    } catch (err) {
      console.error(err);
      setError("Failed to generate study materials.");
    } finally {
      setIsGeneratingMaterials(false);
    }
  };

  const handleGenerateVisuals = async () => {
    if (!lectureData?.id) return;

    // Always reset to processing to clear old error/result state on retry
    setVisualKitStatus('processing');
    setVisualKitUrls(null);
    try {
      const res = await fetch('http://localhost:8000/api/generate-visual-kit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ lecture_id: lectureData.id })
      });

      // 400 = lecture_id not found in server memory (server was restarted)
      if (res.status === 400) {
        setVisualKitStatus('server_restarted');
        return;
      }
      if (!res.ok) throw new Error("Trigger failed");

      // Setup a manual local poller just for the visual kit
      const visualPoller = setInterval(async () => {
        try {
          const checkRes = await fetch(`http://localhost:8000/api/lecture/${lectureData.id}`);
          if (checkRes.ok) {
            const checkData = await checkRes.json();
            if (checkData.visual_kit_status === 'completed' || checkData.visual_kit_status === 'failed') {
              clearInterval(visualPoller);
              setVisualKitStatus(checkData.visual_kit_status);
              if (checkData.visual_kit_status === 'completed') {
                setVisualKitUrls(checkData.visual_kit_urls);
              }
            }
          } else if (checkRes.status === 404) {
            // Lecture gone (server restart), stop polling
            clearInterval(visualPoller);
            setVisualKitStatus('server_restarted');
          }
        } catch (err) { }
      }, 3000);

    } catch (err) {
      console.error(err);
      setVisualKitStatus('failed');
    }
  };

  const handleGenerateVideo = async () => {
    if (!lectureData?.id || !lectureContext?.transcript) return;

    setVideoStatus('processing');
    setVideoUrl(null);
    try {
      const res = await fetch('http://localhost:8001/api/generate-video', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          lecture_id: lectureData.id,
          transcript: lectureContext.transcript
        })
      });

      if (!res.ok) throw new Error("Video trigger failed");

      const videoPoller = setInterval(async () => {
        try {
          const checkRes = await fetch(`http://localhost:8001/api/video-status/${lectureData.id}`);
          if (checkRes.ok) {
            const checkData = await checkRes.json();
            if (checkData.status === 'completed' || checkData.status === 'failed') {
              clearInterval(videoPoller);
              setVideoStatus(checkData.status);
              if (checkData.status === 'completed') {
                setVideoUrl(checkData.url);
              }
            }
          } else if (checkRes.status === 404) {
            clearInterval(videoPoller);
            setVideoStatus('failed');
          }
        } catch (err) { }
      }, 3000);

    } catch (err) {
      console.error(err);
      setVideoStatus('failed');
    }
  };

  const resetApp = () => {
    setLectureData(null);
    setLectureContext(null);
    setMaterials(null);
    setVisualKitStatus(null);
    setVisualKitUrls(null);
    setVideoStatus(null);
    setVideoUrl(null);
    setError(null);
  };

  return (
    <div className="app-container">
      <Header />

      <main className="main-content">
        {error && (
          <div style={{ color: '#ef4444', padding: '1rem', background: 'rgba(239, 68, 68, 0.1)', borderRadius: '8px', textAlign: 'center', marginBottom: '2rem' }}>
            {error}
            <br /><button onClick={resetApp} style={{ marginTop: '1rem', background: 'transparent', border: '1px solid #ef4444', color: '#ef4444', padding: '0.5rem 1rem', borderRadius: '4px', cursor: 'pointer' }}>Reset</button>
          </div>
        )}

        {/* State 1: Upload */}
        {!lectureData && !error && (
          <div className="upload-view">
            <VideoUpload
              onUploadStart={handleUploadStart}
              onUploadComplete={handleUploadComplete}
            />
          </div>
        )}

        {/* State 2: Processing & Player */}
        {lectureData && !error && (
          <div className="lecture-view">
            <button onClick={resetApp} className="back-btn">
              ← Upload New Video
            </button>

            <VideoPlayer lecture={lectureData} />

            <div className="dashboard-split">
              {/* Left Column: Summary */}
              <div className="column">
                <LectureSummary
                  status={lectureContext?.status}
                  summary={lectureContext?.summary}
                  transcript={lectureContext?.transcript}
                />
              </div>

              {/* Right Column: Q&A and Study Materials */}
              <div className="column interactions-column">
                {/* Always show StudyMaterials component (it handles empty state internally) */}
                <StudyMaterials
                  lectureId={lectureData.id}
                  isGenerating={isGeneratingMaterials}
                  materials={materials}
                  onGenerate={handleGenerateMaterials}
                  onGenerateVisuals={handleGenerateVisuals}
                  onGenerateVideo={handleGenerateVideo}
                  visualKitStatus={visualKitStatus}
                  visualKitUrls={visualKitUrls}
                  videoStatus={videoStatus}
                  videoUrl={videoUrl}
                />

                {/* Only show Q&A once processing is complete */}
                {lectureContext && (
                  <QuestionBox lectureId={lectureData.id} />
                )}
              </div>
            </div>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
