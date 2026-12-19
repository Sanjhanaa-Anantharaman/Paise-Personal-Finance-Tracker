import { useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  Moon,
  Sun,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { useTheme } from "../context/ThemeContext.jsx";
import { login, register } from "../services/api.js";

const SAMPLE_FEED = [
  {
    name: "Swiggy",
    meta: "Food • Dec 01",
    amount: "-₹450",
    bg: "#FAEDF0",
    fg: "#8F505D",
    initials: "SW",
    pos: false,
  },
  {
    name: "Uber",
    meta: "Transport • Dec 02",
    amount: "-₹250",
    bg: "#F7EFEA",
    fg: "#76544B",
    initials: "UB",
    pos: false,
  },
  {
    name: "Salary",
    meta: "Income • Dec 03",
    amount: "+₹30,000",
    bg: "#F1E5E8",
    fg: "#75505A",
    initials: "SA",
    pos: true,
  },
];

export default function Login() {
  const navigate = useNavigate();
  const { signIn } = useAuth();
  const { isDark, toggleTheme } = useTheme();

  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setInfo("");

    if (!email.trim() || !password) {
      setError("Enter both email and password.");
      return;
    }

    if (mode === "register") {
      if (password.length < 8) {
        setError("Password must be at least 8 characters.");
        return;
      }
      if (!confirmPassword) {
        setError("Please confirm your password.");
        return;
      }
      if (password !== confirmPassword) {
        setError("Passwords do not match.");
        return;
      }
    }

    setLoading(true);
    try {
      const activePassword = mode === "register" ? confirmPassword : password;
      if (mode === "register") {
        await register(email.trim(), confirmPassword);
        setInfo("Account created. Signing in...");
      }
      const result = await login(email.trim(), activePassword);
      signIn(result.access_token, email.trim());
      navigate("/dashboard", { replace: true });
    } catch (err) {
      if (mode === "register" && err?.status === 409) {
        setMode("login");
        setConfirmPassword("");
        setError(
          "An account with this email already exists — switched you to Sign in. Enter your password to continue."
        );
      } else {
        setError(err?.message || "Invalid email or password.");
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <button
        type="button"
        className="icon-btn auth-theme-toggle"
        onClick={toggleTheme}
        aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
        title={isDark ? "Light mode" : "Dark mode"}
      >
        {isDark ? <Sun size={16} /> : <Moon size={16} />}
      </button>

      <section className="auth-left">
        <div className="wordmark">
          paise<span className="wordmark-dot">.</span>
        </div>

        <div className="auth-copy">
          <span className="label-caps">Bank statements, sorted</span>
          <h1>Every rupee, finally readable.</h1>
          <p>
            Drop in your bank CSV, auto-tag merchants, spot overspent budgets,
            and keep running balances out of your spending math.
          </p>
        </div>

        <div className="auth-mini-feed" aria-hidden="true">
          <div className="auth-mini-head">
            <span>Recent activity</span>
            <span>INR</span>
          </div>
          {SAMPLE_FEED.map((item) => (
            <div className="auth-mini-row" key={item.name}>
              <div className="merchant-cell">
                <div
                  className="merchant-avatar"
                  style={{ background: item.bg, color: item.fg }}
                >
                  {item.initials}
                </div>
                <div>
                  <div style={{ fontWeight: 700, fontSize: "0.88rem" }}>
                    {item.name}
                  </div>
                  <div style={{ fontSize: "0.74rem", color: "var(--ink-3)" }}>
                    {item.meta}
                  </div>
                </div>
              </div>
              <span
                className="tabular font-display"
                style={{
                  fontWeight: 700,
                  fontSize: "0.92rem",
                  color: item.pos ? "var(--success)" : "var(--ink)",
                }}
              >
                {item.amount}
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="auth-right">
        <div className="auth-box">
          <div className="auth-tabs" role="tablist" aria-label="Authentication mode">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              className={`auth-tab ${mode === "login" ? "active" : ""}`}
              onClick={() => {
                setMode("login");
                setConfirmPassword("");
                setError("");
                setInfo("");
              }}
            >
              Sign in
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "register"}
              className={`auth-tab ${mode === "register" ? "active" : ""}`}
              onClick={() => {
                setMode("register");
                setConfirmPassword("");
                setError("");
                setInfo("");
              }}
            >
              Sign up
            </button>
          </div>

          <h2>{mode === "login" ? "Sign in" : "Create account"}</h2>
          <p className="auth-box-sub">
            {mode === "login"
              ? "Use your email and password to open paise."
              : "Pick an email and an 8+ character password."}
          </p>

          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            {error && (
              <div className="alert alert-error" role="alert">
                <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                <span>{error}</span>
              </div>
            )}

            {info && (
              <div className="alert alert-success" role="status">
                <CheckCircle2 size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                <span>{info}</span>
              </div>
            )}

            <div className="field">
              <label htmlFor="auth-email">Email</label>
              <div className="input-with-icon">
                <Mail size={15} className="input-icon" />
                <input
                  id="auth-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  className="input"
                  placeholder="you@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  disabled={loading}
                  required
                />
              </div>
            </div>

            <div className="field">
              <label htmlFor="auth-password">Password</label>
              <div className="input-with-icon">
                <Lock size={15} className="input-icon" />
                <input
                  id="auth-password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete={
                    mode === "login" ? "current-password" : "new-password"
                  }
                  className="input"
                  style={{ paddingRight: 40 }}
                  placeholder={
                    mode === "login" ? "Enter password" : "Min 8 characters"
                  }
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  disabled={loading}
                  required
                />
                <button
                  type="button"
                  className="input-trailing"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                >
                  {showPassword ? <EyeOff size={15} /> : <Eye size={15} />}
                </button>
              </div>
            </div>

            {mode === "register" && (
              <div className="field">
                <label htmlFor="auth-confirm-password">Confirm password</label>
                <div className="input-with-icon">
                  <Lock size={15} className="input-icon" />
                  <input
                    id="auth-confirm-password"
                    name="confirm_password"
                    type={showConfirmPassword ? "text" : "password"}
                    autoComplete="new-password"
                    className="input"
                    style={{ paddingRight: 40 }}
                    placeholder="Re-enter password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    disabled={loading}
                    required
                  />
                  <button
                    type="button"
                    className="input-trailing"
                    onClick={() => setShowConfirmPassword((prev) => !prev)}
                    aria-label={
                      showConfirmPassword
                        ? "Hide confirm password"
                        : "Show confirm password"
                    }
                  >
                    {showConfirmPassword ? (
                      <EyeOff size={15} />
                    ) : (
                      <Eye size={15} />
                    )}
                  </button>
                </div>
                {confirmPassword && password !== confirmPassword && (
                  <span
                    style={{
                      fontSize: "0.75rem",
                      color: "var(--danger)",
                      fontWeight: 600,
                    }}
                  >
                    Passwords do not match
                  </span>
                )}
              </div>
            )}

            <button
              type="submit"
              className="btn btn-primary btn-full"
              disabled={loading}
              style={{ marginTop: 4 }}
            >
              {loading ? (
                <>
                  <Loader2 size={15} className="spin" />
                  {mode === "login" ? "Signing in..." : "Creating..."}
                </>
              ) : (
                <>
                  {mode === "login" ? "Continue" : "Create account"}
                  <ArrowRight size={15} />
                </>
              )}
            </button>
          </form>
        </div>
      </section>
    </div>
  );
}
