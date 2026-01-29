import React, { useState, useEffect } from "react";
import StudentLogin from "./components/StudentLogin";
import AdminLogin from "./components/AdminLogin";
import AdminDashboard from "./components/AdminDashboard";
import StudentDashboard from "./components/StudentDashboard";
import "./App.css";

function App() {
  const [authMode, setAuthMode] = useState("role-select"); // role-select, student-login, admin-login, student-dash, admin-dash
  const [student, setStudent] = useState(() => {
    const saved = localStorage.getItem("student");
    return saved ? JSON.parse(saved) : null;
  });
  const [admin, setAdmin] = useState(() => {
    const saved = localStorage.getItem("admin");
    return saved ? JSON.parse(saved) : null;
  });

  // Auto-load previous session if exists
  useEffect(() => {
    if (student) {
      setAuthMode("student-dash");
    } else if (admin) {
      setAuthMode("admin-dash");
    } else {
      setAuthMode("role-select");
    }
  }, []);

  const handleStudentLogin = (studentData) => {
    localStorage.setItem("student", JSON.stringify(studentData));
    setStudent(studentData);
    setAuthMode("student-dash");
  };

  const handleAdminLogin = (adminData) => {
    localStorage.setItem("admin", JSON.stringify(adminData));
    setAdmin(adminData);
    setAuthMode("admin-dash");
  };

  const handleLogout = (type) => {
    if (type === "student") {
      localStorage.removeItem("student");
      setStudent(null);
      setAuthMode("role-select");
    } else if (type === "admin") {
      localStorage.removeItem("admin");
      setAdmin(null);
      setAuthMode("role-select");
    }
  };

  // Role Selection Screen
  if (authMode === "role-select") {
    return (
      <div className="auth-container">
        <div className="role-select">
          <h1>AI Face Recognition Attendance System</h1>
          <p className="subtitle">Choose your role to continue</p>
          
          <div className="role-buttons">
            <button
              className="role-btn student-btn"
              onClick={() => setAuthMode("student-login")}
            >
              👤 Student Login
            </button>
            <button
              className="role-btn admin-btn"
              onClick={() => setAuthMode("admin-login")}
            >
              👨‍💼 Admin Login
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Student Login
  if (authMode === "student-login") {
    return (
      <StudentLogin
        onLogin={handleStudentLogin}
        onBack={() => setAuthMode("role-select")}
      />
    );
  }

  // Admin Login
  if (authMode === "admin-login") {
    return (
      <AdminLogin
        onLogin={handleAdminLogin}
        onBack={() => setAuthMode("role-select")}
      />
    );
  }

  // Student Dashboard
  if (authMode === "student-dash" && student) {
    return (
      <StudentDashboard
        student={student}
        onLogout={() => handleLogout("student")}
      />
    );
  }

  // Admin Dashboard
  if (authMode === "admin-dash" && admin) {
    return (
      <AdminDashboard
        admin={admin}
        onLogout={() => handleLogout("admin")}
      />
    );
  }

  return null;
}

export default App;

