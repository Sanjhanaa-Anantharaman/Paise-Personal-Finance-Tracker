import {
  ChevronLeft,
  ChevronRight,
  Home,
  List,
  LogOut,
  Moon,
  Sun,
  Target,
  Upload,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { useTheme } from "../context/ThemeContext.jsx";
import { formatMonthLabel } from "../utils/format.js";

const NAV_ITEMS = [
  { id: "overview", label: "Home", icon: Home },
  { id: "transactions", label: "Activity", icon: List },
  { id: "budgets", label: "Budgets", icon: Target },
  { id: "upload", label: "Import", icon: Upload },
];

export default function Navbar({
  activeTab,
  onSelectTab,
  year,
  month,
  onPrevMonth,
  onNextMonth,
  disableNextMonth,
}) {
  const { email, signOut } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const initial = (email?.[0] || "U").toUpperCase();

  return (
    <header className="navbar">
      <div className="navbar-inner">
        <button
          type="button"
          className="wordmark"
          onClick={() => onSelectTab("overview")}
          style={{ border: "none", background: "transparent", padding: 0, cursor: "pointer" }}
        >
          paise<span className="wordmark-dot">.</span>
        </button>

        <nav className="nav-tabs" aria-label="Dashboard sections">
          {NAV_ITEMS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              className={`nav-tab ${activeTab === id ? "active" : ""}`}
              onClick={() => onSelectTab(id)}
            >
              <Icon size={15} />
              <span>{label}</span>
            </button>
          ))}
        </nav>

        <div className="nav-actions">
          <div className="month-pill" aria-label="Select month">
            <button
              type="button"
              className="icon-btn ghost"
              onClick={onPrevMonth}
              aria-label="Previous month"
            >
              <ChevronLeft size={14} />
            </button>
            <span className="month-pill-label">
              {formatMonthLabel(year, month).replace(" ", " '").slice(0, -4) +
                formatMonthLabel(year, month).slice(-2)}
            </span>
            <button
              type="button"
              className="icon-btn ghost"
              onClick={onNextMonth}
              disabled={disableNextMonth}
              aria-label="Next month"
              title={disableNextMonth ? "Current month" : "Next month"}
            >
              <ChevronRight size={14} />
            </button>
          </div>

          <button
            type="button"
            className="icon-btn"
            onClick={toggleTheme}
            aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
            title={isDark ? "Light mode" : "Dark mode"}
          >
            {isDark ? <Sun size={15} /> : <Moon size={15} />}
          </button>

          {email && (
            <div className="profile-chip" title={email}>
              {initial}
            </div>
          )}

          <button
            type="button"
            className="icon-btn"
            onClick={signOut}
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={15} />
          </button>
        </div>
      </div>
    </header>
  );
}
