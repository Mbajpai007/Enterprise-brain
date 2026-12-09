import React from 'react';
import { 
  Network, 
  Sparkles, 
  Users, 
  FolderKanban, 
  Building2, 
  LogOut, 
  User as UserIcon,
  Cpu,
  BookOpen,
  Bot
} from 'lucide-react';
import type { User } from '../api';

interface NavbarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
  currentUser: User | null;
  onLogout: () => void;
  onSwitchUser: () => void;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  setActiveTab,
  currentUser,
  onLogout,
  onSwitchUser,
}) => {
  const navItems = [
    { id: 'graph', label: 'Skill & Org Graph', icon: Network },
    { id: 'knowledge', label: 'Knowledge & RAG', icon: BookOpen },
    { id: 'agent', label: 'Coordinator Agent', icon: Bot },
    { id: 'talent', label: 'Talent Finder', icon: Sparkles },
    { id: 'employees', label: 'Employees', icon: Users },
    { id: 'projects', label: 'Projects', icon: FolderKanban },
    { id: 'departments', label: 'Departments', icon: Building2 },
  ];

  return (
    <header className="navbar-container">
      <div className="navbar-inner">
        {/* Brand */}
        <div className="brand-wrapper" onClick={() => setActiveTab('graph')}>
          <div className="brand-logo-glow">
            <Cpu className="brand-icon" size={24} />
          </div>
          <div>
            <div className="brand-title">
              Enterprise <span className="text-gradient">Brain</span>
            </div>
            <div className="brand-subtitle">
              <span className="pulse-dot"></span>
              Autonomous AI Knowledge Core
            </div>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav className="nav-menu">
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`nav-button ${isActive ? 'nav-button-active' : ''}`}
              >
                <Icon size={18} className={isActive ? 'text-accent' : ''} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        {/* User Pill / Actions */}
        <div className="user-section">
          {currentUser ? (
            <div className="user-profile-badge">
              <div className="user-avatar-circle">
                <UserIcon size={16} />
              </div>
              <div className="user-text-details">
                <span className="user-name">{currentUser.name}</span>
                <span className="user-role-tag">{currentUser.role}</span>
              </div>
              <button 
                onClick={onSwitchUser} 
                className="user-action-btn" 
                title="Switch persona"
              >
                Switch
              </button>
              <button 
                onClick={onLogout} 
                className="user-logout-btn" 
                title="Logout"
              >
                <LogOut size={15} />
              </button>
            </div>
          ) : (
            <button onClick={onSwitchUser} className="sign-in-pill">
              Sign In
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
