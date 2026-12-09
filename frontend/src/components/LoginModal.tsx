import { useState } from 'react';
import { api } from '../api';
import type { User } from '../api';
import { X, Lock } from 'lucide-react';

interface LoginModalProps {
  onSuccess: (user: User) => void;
  onClose: () => void;
}

export const LoginModal: React.FC<LoginModalProps> = ({ onSuccess, onClose }) => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const quickPersonas = [
    {
      role: 'Admin',
      name: 'System Administrator',
      email: 'admin@enterprisebrain.com',
      password: 'Admin@1234',
      badgeClass: 'badge-admin',
    },
    {
      role: 'Manager',
      name: 'Manjari Bajpai',
      email: 'manjari.bajpai@enterprisebrain.com',
      password: 'Manager@1234',
      badgeClass: 'badge-manager',
    },
    {
      role: 'Employee',
      name: 'Aarav Sharma',
      email: 'aarav.sharma@enterprisebrain.com',
      password: 'Employee@1234',
      badgeClass: 'badge-employee',
    },
  ];

  const handleLogin = async (e?: React.FormEvent, customEmail?: string, customPass?: string) => {
    if (e) e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const emailToUse = customEmail || email;
      const passToUse = customPass || password;
      await api.login(emailToUse, passToUse);
      const user = await api.getMe();
      onSuccess(user);
    } catch (err: any) {
      setError('Login failed. Please check credentials.');
      console.error('Login error:', err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="login-modal-card glass-panel" onClick={(e) => e.stopPropagation()}>
        <div className="login-modal-header">
          <div className="brand-logo-glow">
            <Lock className="brand-icon" size={20} />
          </div>
          <h3>Enterprise Brain Access</h3>
          <button onClick={onClose} className="modal-close-btn">
            <X size={18} />
          </button>
        </div>

        <p className="login-subtext">
          Select a demo persona for instant access, or sign in with your enterprise account.
        </p>

        {error && <div className="login-error-banner">{error}</div>}

        {/* Quick Demo Personas */}
        <div className="demo-personas-section">
          <span className="demo-personas-title">Quick Demo Logins</span>
          <div className="demo-personas-grid">
            {quickPersonas.map((p) => (
              <div
                key={p.email}
                onClick={() => handleLogin(undefined, p.email, p.password)}
                className="demo-persona-card"
              >
                <div className="persona-top">
                  <span className={`persona-role-badge ${p.badgeClass}`}>{p.role}</span>
                  <span className="persona-click-tip">Click to login</span>
                </div>
                <div className="persona-name">{p.name}</div>
                <div className="persona-email">{p.email}</div>
              </div>
            ))}
          </div>
        </div>

        <div className="login-divider">
          <span>or enter credentials</span>
        </div>

        {/* Form */}
        <form onSubmit={handleLogin} className="login-form">
          <div className="form-group">
            <label>Work Email</label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="e.g. name@enterprisebrain.com"
              required
              className="login-input"
            />
          </div>

          <div className="form-group">
            <label>Password</label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              required
              className="login-input"
            />
          </div>

          <button type="submit" disabled={loading} className="login-submit-btn">
            {loading ? 'Authenticating...' : 'Sign In'}
          </button>
        </form>
      </div>
    </div>
  );
};
