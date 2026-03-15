import React, { useRef } from 'react';

function VideoPlayer({ lecture }) {
    const videoRef = useRef(null);

    if (!lecture || !lecture.url) {
        return null;
    }

    // Basic styling for the player container
    const containerStyle = {
        width: '100%',
        borderRadius: '12px',
        overflow: 'hidden',
        boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)',
        backgroundColor: '#000',
        marginBottom: '2rem',
        border: '1px solid rgba(255, 255, 255, 0.1)',
    };

    const iframeStyle = {
        width: '100%',
        aspectRatio: '16/9',
        border: 'none',
    };

    const videoStyle = {
        width: '100%',
        aspectRatio: '16/9',
        display: 'block',
    };

    // If it's a YouTube URL, extract the ID and embed
    if (lecture.type === 'youtube') {
        const getYouTubeId = (url) => {
            const regExp = /^.*(youtu.be\/|v\/|u\/\w\/|embed\/|watch\?v=|&v=)([^#&?]*).*/;
            const match = url.match(regExp);
            return (match && match[2].length === 11) ? match[2] : null;
        };

        const videoId = getYouTubeId(lecture.url);

        if (videoId) {
            return (
                <div style={containerStyle}>
                    <iframe
                        style={iframeStyle}
                        src={`https://www.youtube.com/embed/${videoId}`}
                        title="YouTube video player"
                        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                        allowFullScreen
                    ></iframe>
                </div>
            );
        }
    }

    // If it's a local file upload (blob URL)
    return (
        <div style={containerStyle}>
            <video
                ref={videoRef}
                style={videoStyle}
                controls
                src={lecture.url}
            >
                Your browser does not support the video tag.
            </video>
        </div>
    );
}

export default VideoPlayer;
