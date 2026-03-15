import React from 'react';
import './Header.css';
import { Rocket } from 'lucide-react';

function Header() {
    return (
        <header className="app-header glass-panel">
            <div className="header-content">
                <div className="logo-area">
                    <div className="logo-icon"><Rocket size={28} color="#6366f1" /></div>
                    <div className="logo-text">
                        <span className="logo-brand gradient-text">NovaLecture</span>
                        <span className="logo-suffix">AI</span>
                    </div>
                </div>
                <div className="badge">
                    <span className="badge-dot"></span>
                    Powered by Amazon Nova
                </div>
            </div>
        </header>
    );
}

export default Header;
