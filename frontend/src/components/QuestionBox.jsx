import React, { useState, useRef, useEffect } from 'react';
import ReactMarkdown from 'react-markdown';
import './QuestionBox.css';
import { MessageSquare, Volume2, Mic, Square } from 'lucide-react';

function QuestionBox({ lectureId }) {
    const [messages, setMessages] = useState([
        { role: 'assistant', content: 'Hi! I understand this lecture now. What would you like to know or have explained simply?' }
    ]);
    const [input, setInput] = useState('');
    const [isTyping, setIsTyping] = useState(false);
    const [isListening, setIsListening] = useState(false);

    const messagesEndRef = useRef(null);
    const recognitionRef = useRef(null);

    // Auto-scroll to bottom of chat
    const scrollToBottom = () => {
        messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
    };
    useEffect(scrollToBottom, [messages, isTyping]);

    // Setup Speech Recognition
    useEffect(() => {
        if ('webkitSpeechRecognition' in window || 'SpeechRecognition' in window) {
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            recognitionRef.current = new SpeechRecognition();
            recognitionRef.current.continuous = false;
            recognitionRef.current.interimResults = false;
            recognitionRef.current.lang = 'en-US';

            recognitionRef.current.onstart = () => setIsListening(true);

            recognitionRef.current.onresult = (event) => {
                const transcript = event.results[0][0].transcript;
                setInput(transcript);
                // Automatically send after speaking
                handleSend(transcript);
            };

            recognitionRef.current.onerror = (event) => {
                console.error("Speech recognition error", event.error);
                setIsListening(false);
            };

            recognitionRef.current.onend = () => setIsListening(false);
        }

        return () => {
            if (recognitionRef.current) recognitionRef.current.abort();
        };
    }, [lectureId]);

    const toggleListening = () => {
        if (isListening) {
            recognitionRef.current.stop();
        } else {
            if (recognitionRef.current) {
                recognitionRef.current.start();
            } else {
                alert("Speech recognition is not supported in this browser.");
            }
        }
    };

    const speakText = (text) => {
        if ('speechSynthesis' in window) {
            // Basic text cleanup for speech
            const cleanText = text.replace(/[\\#\\*\\`]/g, '');
            const utterance = new SpeechSynthesisUtterance(cleanText);
            utterance.rate = 1.0;
            utterance.pitch = 1.0;
            window.speechSynthesis.speak(utterance);
        }
    };

    const handleSend = async (textToSubmit = input) => {
        if (!textToSubmit.trim()) return;

        const userMessage = textToSubmit;
        setInput('');
        setMessages(prev => [...prev, { role: 'user', content: userMessage }]);
        setIsTyping(true);

        try {
            // Check if it's a request for a simple explanation
            const isSimpleExplanation = userMessage.toLowerCase().includes("explain simply") ||
                userMessage.toLowerCase().includes("explain like i'm 5") ||
                userMessage.toLowerCase().includes("eli5");

            const endpoint = isSimpleExplanation ? '/api/explain' : '/api/ask';
            const body = isSimpleExplanation
                ? { lecture_id: lectureId, concept: userMessage }
                : { lecture_id: lectureId, question: userMessage };

            const response = await fetch(`http://localhost:8000${endpoint}`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(body)
            });

            const data = await response.json();
            if (!response.ok) throw new Error(data.detail || "Failed to get answer");

            setMessages(prev => [...prev, { role: 'assistant', content: data.answer }]);

            // If the user spoke the question, speak the answer back
            if (isListening || document.visibilityState === 'visible') {
                // Optionally speak answer back automatically. Let's do it if they used voice.
                speakText(data.answer);
            }

        } catch (err) {
            setMessages(prev => [...prev, {
                role: 'assistant',
                content: `Sorry, I encountered an error: ${err.message}`
            }]);
        } finally {
            setIsTyping(false);
        }
    };

    return (
        <div className="chat-container glass-panel">
            <div className="chat-header">
                <h3 style={{ display: 'flex', alignItems: 'center', gap: '8px' }}><MessageSquare size={22} color="#6366f1" /> Ask Questions</h3>
                <p className="chat-subtitle">Nova will answer based only on the lecture.</p>
            </div>

            <div className="messages-area">
                {messages.map((msg, idx) => (
                    <div key={idx} className={`message-wrapper ${msg.role}`}>
                        <div className="message-bubble">
                            {msg.role === 'assistant' ? (
                                <div className="markdown-content">
                                    <ReactMarkdown>{msg.content}</ReactMarkdown>
                                </div>
                            ) : (
                                msg.content
                            )}
                        </div>
                        {msg.role === 'assistant' && idx === messages.length - 1 && idx > 0 && (
                            <button
                                className="speak-btn"
                                onClick={() => speakText(msg.content)}
                                title="Read aloud"
                            >
                                <Volume2 size={16} />
                            </button>
                        )}
                    </div>
                ))}

                {isTyping && (
                    <div className="message-wrapper assistant">
                        <div className="message-bubble typing-bubble">
                            <span className="dot"></span><span className="dot"></span><span className="dot"></span>
                        </div>
                    </div>
                )}
                <div ref={messagesEndRef} />
            </div>

            <div className="input-area">
                <form
                    onSubmit={(e) => { e.preventDefault(); handleSend(); }}
                    className="chat-form"
                >
                    <button
                        type="button"
                        className={`mic-btn ${isListening ? 'recording' : ''}`}
                        onClick={toggleListening}
                        title="Ask with voice"
                    >
                        {isListening ? <Square size={20} /> : <Mic size={20} />}
                    </button>

                    <input
                        type="text"
                        className="input-field chat-input"
                        placeholder={isListening ? 'Listening...' : "Ask a question or say 'Explain simply...'"}
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        disabled={isTyping}
                    />

                    <button
                        type="submit"
                        className="btn btn-primary send-btn"
                        disabled={!input.trim() || isTyping}
                    >
                        Send
                    </button>
                </form>
            </div>
        </div>
    );
}

export default QuestionBox;
