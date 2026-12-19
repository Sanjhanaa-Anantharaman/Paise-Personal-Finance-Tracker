import { useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Plus,
  Target,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { upsertBudget } from "../services/api.js";
import {
  formatINR,
  formatMonthLabel,
  getCategoryColor,
} from "../utils/format.js";

export default function BudgetView({
  budgets,
  categories,
  year,
  month,
  loading,
  error,
  onBudgetSaved,
}) {
  const { token, signOut } = useAuth();

  const [showForm, setShowForm] = useState(false);
  const [categoryName, setCategoryName] = useState("");
  const [limitRupees, setLimitRupees] = useState("");
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  async function handleSaveBudget(event) {
    event.preventDefault();
    setFormError("");

    const trimmed = categoryName.trim();
    const numericLimit = Number(limitRupees);
    if (!trimmed) {
      setFormError("Please enter or select a category.");
      return;
    }
    if (!Number.isFinite(numericLimit) || numericLimit < 0) {
      setFormError("Enter a valid non-negative budget amount in ₹.");
      return;
    }

    setSaving(true);
    try {
      await upsertBudget(
        {
          category: trimmed,
          monthly_limit: Math.round(numericLimit * 100),
        },
        token
      );
      setCategoryName("");
      setLimitRupees("");
      setShowForm(false);
      if (onBudgetSaved) {
        await onBudgetSaved();
      }
    } catch (err) {
      if (err?.status === 401) {
        signOut();
        return;
      }
      setFormError(err?.message || "Could not save budget.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="panel">
      <div className="panel-head">
        <div>
          <h3 className="panel-title">Budgets</h3>
          <p className="panel-meta">{formatMonthLabel(year, month)}</p>
        </div>

        <button
          type="button"
          className="btn btn-soft btn-sm"
          onClick={() => {
            setShowForm((prev) => !prev);
            setFormError("");
          }}
        >
          <Plus size={14} /> {showForm ? "Close" : "Set budget"}
        </button>
      </div>

      {showForm && (
        <form className="budget-form" onSubmit={handleSaveBudget}>
          <div className="field">
            <label htmlFor="budget-category">Category</label>
            <input
              id="budget-category"
              list="budget-category-options"
              className="input"
              placeholder="e.g. Food, Shopping, Transport"
              value={categoryName}
              onChange={(e) => setCategoryName(e.target.value)}
              disabled={saving}
              required
            />
            <datalist id="budget-category-options">
              {categories.map((cat) => (
                <option key={cat.id} value={cat.name} />
              ))}
            </datalist>
          </div>

          <div className="field">
            <label htmlFor="budget-limit">Monthly limit (₹)</label>
            <input
              id="budget-limit"
              type="number"
              min="0"
              step="1"
              className="input tabular"
              placeholder="5000"
              value={limitRupees}
              onChange={(e) => setLimitRupees(e.target.value)}
              disabled={saving}
              required
            />
          </div>

          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? (
              <>
                <Loader2 size={15} className="spin" /> Saving...
              </>
            ) : (
              "Save budget"
            )}
          </button>

          {formError && (
            <div
              className="alert alert-error"
              style={{ gridColumn: "1 / -1" }}
              role="alert"
            >
              <AlertCircle size={15} />
              <span>{formError}</span>
            </div>
          )}
        </form>
      )}

      {error && (
        <div
          className="alert alert-error"
          role="alert"
          style={{ marginBottom: 14 }}
        >
          <AlertCircle size={16} />
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <div className="budget-grid">
          {[0, 1, 2].map((idx) => (
            <div
              key={idx}
              className="skeleton"
              style={{ height: 152, borderRadius: 20 }}
            />
          ))}
        </div>
      ) : budgets.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">
            <Target size={22} />
          </div>
          <h4>No budgets configured yet</h4>
          <p>
            Set a monthly limit for Food, Travel, Shopping, or any category to
            track live remaining balance and overspending.
          </p>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            onClick={() => setShowForm(true)}
            style={{ marginTop: 6 }}
          >
            <Plus size={14} /> Create first budget
          </button>
        </div>
      ) : (
        <div className="budget-grid">
          {budgets.map((item, idx) => {
            const pct =
              item.budget > 0
                ? (item.spent / item.budget) * 100
                : item.spent > 0
                ? 100
                : 0;
            const barWidth = Math.min(100, Math.max(0, pct));
            const isOverspent = item.overspent || item.remaining < 0;
            const dotColor = getCategoryColor(item.category, idx);

            return (
              <div
                key={item.category}
                className={`budget-card ${isOverspent ? "overspent" : ""}`}
              >
                <div className="budget-card-top">
                  <span className="budget-cat-name">
                    <span
                      className="legend-dot"
                      style={{
                        background: isOverspent ? "var(--danger)" : dotColor,
                        width: 10,
                        height: 10,
                      }}
                    />
                    {item.category}
                  </span>

                  {isOverspent ? (
                    <span className="badge badge-danger">
                      <AlertTriangle size={12} /> Overspent
                    </span>
                  ) : (
                    <span className="badge badge-success">
                      <CheckCircle2 size={12} /> {Math.round(pct)}%
                    </span>
                  )}
                </div>

                <div className="progress-track" aria-label={`${item.category} progress`}>
                  <div
                    className={`progress-fill ${
                      isOverspent
                        ? "overspent"
                        : pct <= 75
                        ? "healthy"
                        : ""
                    }`}
                    style={{ width: `${barWidth}%` }}
                  />
                </div>

                <div className="budget-numbers">
                  <div>
                    <div className="budget-metric-label">Budget</div>
                    <div className="budget-metric-value">
                      {formatINR(item.budget, { compact: true })}
                    </div>
                  </div>
                  <div>
                    <div className="budget-metric-label">Spent</div>
                    <div className="budget-metric-value">
                      {formatINR(item.spent, { compact: true })}
                    </div>
                  </div>
                  <div>
                    <div className="budget-metric-label">Remaining</div>
                    <div
                      className={`budget-metric-value ${
                        isOverspent ? "danger" : "ok"
                      }`}
                    >
                      {formatINR(item.remaining, { compact: true })}
                    </div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
