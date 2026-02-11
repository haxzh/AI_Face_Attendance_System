import React, { useState } from "react";
import API from "../services/api";
import "./Auth.css";

function AdminLogin({ onLogin, onBack, onForgotPassword }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);

    if (!username.trim() || !password.trim()) {
      setError("Please enter both username and password");
      setLoading(false);
      return;
    }

    try {
      const res = await API.post("students/admin/login/", {
        username: username.trim(),
        password,
      });

      // Store admin data
      const adminData = {
        id: res.data.id,
        username: res.data.username,
        email: res.data.email,
        is_staff: res.data.is_staff,
        is_superuser: res.data.is_superuser
      };
      
      localStorage.setItem("admin", JSON.stringify(adminData));
      onLogin(adminData);
    } catch (err) {
      setError(
        err.response?.data?.error || "Login failed. Please check your credentials."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-container">
      <div className="auth-box">
        <h2>Admin Login</h2>
        <p className="auth-subtitle">Admin access required</p>

        <form onSubmit={handleLogin}>
          <div className="form-group">
            <label htmlFor="username">Username</label>
            <input
              id="username"
              type="text"
              placeholder="Enter admin username"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              disabled={loading}
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              placeholder="Enter admin password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              disabled={loading}
            />
          </div>

          {error && <div className="error-message">{error}</div>}

          <button type="submit" className="btn btn-primary" disabled={loading}>
            {loading ? "Logging in..." : "Login"}
          </button>
        </form>

        <div className="auth-links">
          <span onClick={onForgotPassword} className="link">
            Forgot Password?
          </span>
        </div>

        <button className="btn btn-secondary" onClick={onBack} disabled={loading}>
          Back to Role Selection
        </button>

        <div className="demo-hint">
          <p>Admin credentials (superuser only)</p>
          <p>Create via: <code>python manage.py createsuperuser</code></p>
        </div>
      </div>
    </div>
  );
}

export default AdminLogin;
