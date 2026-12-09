import { useState, useEffect } from 'react';
import { Navbar } from './components/Navbar';
import { GraphView } from './components/GraphView';
import { TalentFinder } from './components/TalentFinder';
import { EmployeeDirectory } from './components/EmployeeDirectory';
import { ProjectsView } from './components/ProjectsView';
import { DepartmentsView } from './components/DepartmentsView';
import { KnowledgeBaseView } from './components/KnowledgeBaseView';
import { CoordinatorAgentView } from './components/CoordinatorAgentView';
import { FloatingChatWidget } from './components/FloatingChatWidget';
import { LoginModal } from './components/LoginModal';
import { api, clearToken } from './api';
import type { User } from './api';
import './App.css';

export function App() {
  const [activeTab, setActiveTab] = useState<string>('graph');
  const [currentUser, setCurrentUser] = useState<User | null>(null);
  const [isLoginModalOpen, setIsLoginModalOpen] = useState<boolean>(false);
  const [graphFocus, setGraphFocus] = useState<{ id: string; type: 'User' | 'Skill' } | null>(null);
  const [initialLoading, setInitialLoading] = useState<boolean>(true);

  // Initialize session: auto-login as Admin if no active session
  useEffect(() => {
    const initAuth = async () => {
      try {
        const user = await api.getMe();
        setCurrentUser(user);
      } catch (err) {
        // Auto-login as default Admin for seamless out-of-the-box demo experience
        try {
          await api.login('admin@enterprisebrain.com', 'Admin@1234');
          const user = await api.getMe();
          setCurrentUser(user);
        } catch (loginErr) {
          console.warn('Auto-login failed; please sign in manually.', loginErr);
        }
      } finally {
        setInitialLoading(false);
      }
    };

    initAuth();
  }, []);

  const handleLogout = () => {
    clearToken();
    setCurrentUser(null);
    setIsLoginModalOpen(true);
  };

  const handleSelectEmployeeForGraph = (userId: string) => {
    setGraphFocus({ id: userId, type: 'User' });
    setActiveTab('graph');
  };

  const handleSelectSkillForGraph = (skillId: string) => {
    setGraphFocus({ id: skillId, type: 'Skill' });
    setActiveTab('graph');
  };

  return (
    <div className="app-container">
      <Navbar
        activeTab={activeTab}
        setActiveTab={(tab) => {
          if (tab === 'graph') {
            // Keep current focus if already set, or switch
          } else {
            setGraphFocus(null);
          }
          setActiveTab(tab);
        }}
        currentUser={currentUser}
        onLogout={handleLogout}
        onSwitchUser={() => setIsLoginModalOpen(true)}
      />

      <main className="main-content">
        {initialLoading ? (
          <div className="graph-loading-overlay">
            <div className="loading-spinner"></div>
            <span>Connecting to Enterprise Brain Knowledge Core...</span>
          </div>
        ) : (
          <>
            {activeTab === 'graph' && (
              <GraphView
                key={`${currentUser?.id || 'guest'}-${graphFocus ? `${graphFocus.type}-${graphFocus.id}` : 'overview'}`}
                initialFocusNodeId={graphFocus?.id}
                initialFocusType={graphFocus?.type}
              />
            )}

            {activeTab === 'knowledge' && (
              <KnowledgeBaseView />
            )}

            {activeTab === 'agent' && (
              <CoordinatorAgentView currentUser={currentUser} />
            )}

            {activeTab === 'talent' && (
              <TalentFinder
                onSelectEmployeeForGraph={handleSelectEmployeeForGraph}
                onSelectSkillForGraph={handleSelectSkillForGraph}
              />
            )}

            {activeTab === 'employees' && (
              <EmployeeDirectory
                onSelectEmployeeForGraph={handleSelectEmployeeForGraph}
              />
            )}

            {activeTab === 'projects' && (
              <ProjectsView
                onSelectEmployeeForGraph={handleSelectEmployeeForGraph}
              />
            )}

            {activeTab === 'departments' && (
              <DepartmentsView
                onSelectEmployeeForGraph={handleSelectEmployeeForGraph}
              />
            )}
          </>
        )}
      </main>

      {isLoginModalOpen && (
        <LoginModal
          onSuccess={(user) => {
            setCurrentUser(user);
            setIsLoginModalOpen(false);
          }}
          onClose={() => setIsLoginModalOpen(false)}
        />
      )}

      {/* Floating AI Chat Widget - Omnipresent Assistant across all views */}
      <FloatingChatWidget
        currentUser={currentUser}
        onNavigateToTab={(tab) => {
          const targetTab = tab === 'coordinator' ? 'agent' : tab;
          setActiveTab(targetTab);
        }}
      />
    </div>
  );
}

export default App;
