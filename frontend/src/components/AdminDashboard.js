import React, { useState } from "react";
import API from "../services/api";
import "./Dashboard.css";

function AdminDashboard({ admin, onLogout }) {
  const [activeTab, setActiveTab] = useState("add-student");
  const [form, setForm] = useState({
    username: "",
    password: "",
    name: "",
    email: "",
  });
  const [face, setFace] = useState(null);
  const [message, setMessage] = useState({ type: "", text: "" });
  const [loading, setLoading] = useState(false);
  const [previewImage, setPreviewImage] = useState(null);

  const handleInputChange = (field, value) => {
    setForm({ ...form, [field]: value });
  };

  const handleImageSelect = (e) => {
    const file = e.target.files[0];
    if (file) {
      setFace(file);
      // Create preview
      const reader = new FileReader();
      reader.onload = (event) => {
        setPreviewImage(event.target.result);
      };
      reader.readAsDataURL(file);
    }
  };

  const validateForm = () => {
    if (!form.username.trim()) return "Username is required";
    if (!form.password.trim()) return "Password is required";
    if (!form.name.trim()) return "Name is required";
    if (!form.email.trim()) return "Email is required";
    if (!form.email.includes("@")) return "Invalid email address";
    if (!face) return "Face image is required";
    return null;
  };

  const handleAddStudent = async (e) => {
    e.preventDefault();
    setMessage({ type: "", text: "" });

    const validationError = validateForm();
    if (validationError) {
      setMessage({ type: "error", text: validationError });
      return;
    }

    setLoading(true);

    try {
      const data = new FormData();
      data.append("username", form.username.trim());
      data.append("password", form.password);
      data.append("name", form.name.trim());
      data.append("email", form.email.trim());
      data.append("face_image", face);

      const res = await API.post("students/admin/create-student/", data);

      setMessage({
        type: "success",
        text: `✓ Student "${form.username}" created successfully!`,
      });

      // Reset form
      setForm({
        username: "",
        password: "",
        name: "",
        email: "",
      });
      setFace(null);
      setPreviewImage(null);
    } catch (err) {
      const errorData = err.response?.data || {};
      const errorMsg =
        errorData.error ||
        errorData.detail ||
        "Error creating student. Please try again.";
      setMessage({
        type: "error",
        text:
          typeof errorMsg === "string"
            ? errorMsg
            : JSON.stringify(errorMsg),
      });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="dashboard-container">
      <header className="dashboard-header">
        <div className="header-content">
          <h1>Admin Dashboard</h1>
          <div className="header-actions">
            <span className="user-info">👨‍💼 {admin.username}</span>
            <button className="btn btn-danger" onClick={onLogout}>
              Logout
            </button>
          </div>
        </div>
      </header>

      <div className="dashboard-body">
        <div className="tabs">
          <button
            className={`tab ${activeTab === "add-student" ? "active" : ""}`}
            onClick={() => setActiveTab("add-student")}
          >
            ➕ Add Student
          </button>
        </div>

        <div className="tab-content">
          {activeTab === "add-student" && (
            <div className="add-student-section">
              <h2>Register New Student</h2>
              <p className="instructions">
                Fill in the student details and upload a clear face image for face recognition.
              </p>

              <form onSubmit={handleAddStudent} className="student-form">
                <div className="form-row">
                  <div className="form-group full-width">
                    <label htmlFor="username">Username *</label>
                    <input
                      id="username"
                      type="text"
                      placeholder="Unique username"
                      value={form.username}
                      onChange={(e) => handleInputChange("username", e.target.value)}
                      disabled={loading}
                    />
                  </div>
                </div>

                <div className="form-row">
                  <div className="form-group">
                    <label htmlFor="password">Password *</label>
                    <input
                      id="password"
                      type="password"
                      placeholder="Secure password"
                      value={form.password}
                      onChange={(e) => handleInputChange("password", e.target.value)}
                      disabled={loading}
                    />
                  </div>
                  <div className="form-group">
                    <label htmlFor="name">Full Name *</label>
                    <input
                      id="name"
                      type="text"
                      placeholder="Student's full name"
                      value={form.name}
                      onChange={(e) => handleInputChange("name", e.target.value)}
                      disabled={loading}
                    />
                  </div>
                </div>

                <div className="form-row">
                  <div className="form-group full-width">
                    <label htmlFor="email">Email *</label>
                    <input
                      id="email"
                      type="email"
                      placeholder="student@example.com"
                      value={form.email}
                      onChange={(e) => handleInputChange("email", e.target.value)}
                      disabled={loading}
                    />
                  </div>
                </div>

                <div className="form-row">
                  <div className="form-group full-width">
                    <label htmlFor="face_image">Face Image *</label>
                    <input
                      id="face_image"
                      type="file"
                      accept="image/*"
                      onChange={handleImageSelect}
                      disabled={loading}
                    />
                    <p className="form-hint">
                      Upload a clear face image (JPG, PNG). Image must contain exactly one face.
                    </p>
                  </div>
                </div>

                {previewImage && (
                  <div className="image-preview">
                    <h4>Face Preview</h4>
                    <img src={previewImage} alt="Face preview" />
                  </div>
                )}

                {message.text && (
                  <div className={`message ${message.type}`}>
                    {message.text}
                  </div>
                )}

                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={loading}
                >
                  {loading ? "Creating Student..." : "✓ Register Student"}
                </button>
              </form>

              <div className="guidelines">
                <h3>Guidelines for Face Image</h3>
                <ul>
                  <li>Image must contain exactly ONE clear face</li>
                  <li>Face should be visible and well-lit</li>
                  <li>Face should be facing forward (frontal view)</li>
                  <li>No sunglasses or heavy makeup</li>
                  <li>Recommended image size: 400x500 pixels or larger</li>
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default AdminDashboard;
