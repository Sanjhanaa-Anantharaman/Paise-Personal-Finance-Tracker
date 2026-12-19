import { useMemo, useState } from "react";
import {
  AlertCircle,
  Car,
  Check,
  ChevronLeft,
  ChevronRight,
  Film,
  GraduationCap,
  HeartPulse,
  Home,
  Loader2,
  ReceiptText,
  Repeat,
  Search,
  ShoppingBag,
  ShoppingBasket,
  Tag,
  Utensils,
  Wallet,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { createCategory, updateCategory } from "../services/api.js";
import {
  formatINR,
  formatShortDate,
  getCategoryColor,
  getMerchantAvatar,
} from "../utils/format.js";

const PAGE_SIZE = 15;

function CategoryIcon({ name, size = 12 }) {
  const key = String(name || "").toLowerCase();
  if (key.includes("food")) return <Utensils size={size} />;
  if (key.includes("shop")) return <ShoppingBag size={size} />;
  if (key.includes("transport") || key.includes("travel")) return <Car size={size} />;
  if (key.includes("grocer")) return <ShoppingBasket size={size} />;
  if (key.includes("entertain")) return <Film size={size} />;
  if (key.includes("housing") || key.includes("util")) return <Home size={size} />;
  if (key.includes("health")) return <HeartPulse size={size} />;
  if (key.includes("edu")) return <GraduationCap size={size} />;
  if (key.includes("transfer")) return <Repeat size={size} />;
  if (key.includes("income")) return <Wallet size={size} />;
  return <Tag size={size} />;
}

export default function TransactionTable({
  transactions,
  categories,
  loading,
  error,
  onTransactionUpdated,
  onCategoryCreated,
}) {
  const { token, signOut } = useAuth();

  const [search, setSearch] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("all");
  const [savingId, setSavingId] = useState(null);
  const [savedId, setSavedId] = useState(null);
  const [rowError, setRowError] = useState("");
  const [page, setPage] = useState(0);

  const categoryOptions = useMemo(
    () => [...categories].sort((a, b) => a.name.localeCompare(b.name)),
    [categories]
  );

  // Only show quick-filter chips for categories present in the current list
  const chipNames = useMemo(() => {
    const names = new Set();
    for (const tx of transactions) {
      names.add(tx.category || "Uncategorized");
    }
    return [...names].sort((a, b) => a.localeCompare(b));
  }, [transactions]);

  const filtered = useMemo(() => {
    const query = search.trim().toLowerCase();
    return transactions.filter((tx) => {
      if (categoryFilter !== "all") {
        const eff = tx.category || "Uncategorized";
        if (eff.toLowerCase() !== categoryFilter.toLowerCase()) return false;
      }
      if (!query) return true;
      const hay = `${tx.particulars || ""} ${tx.merchant_clean || ""} ${
        tx.category || ""
      }`.toLowerCase();
      return hay.includes(query);
    });
  }, [transactions, search, categoryFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages - 1);
  const visibleRows = filtered.slice(
    safePage * PAGE_SIZE,
    safePage * PAGE_SIZE + PAGE_SIZE
  );

  function resolveSelectValue(tx) {
    if (tx.category_id != null) {
      return String(tx.category_id);
    }
    const effectiveName = tx.category;
    if (!effectiveName || effectiveName === "Uncategorized") {
      return "";
    }
    const match = categoryOptions.find(
      (cat) => cat.name.toLowerCase() === effectiveName.toLowerCase()
    );
    return match ? `name:${match.name}` : `name:${effectiveName}`;
  }

  async function handleCategoryChange(tx, rawValue) {
    setRowError("");
    setSavingId(tx.id);

    try {
      let nextCategoryId = null;

      if (rawValue === "") {
        nextCategoryId = null;
      } else if (rawValue.startsWith("name:")) {
        const name = rawValue.slice(5);
        const created = await createCategory(name, token);
        nextCategoryId = created.id;
        if (onCategoryCreated) {
          onCategoryCreated(created);
        }
      } else {
        nextCategoryId = Number(rawValue);
      }

      // Persist to backend first, then update frontend state on success
      const updated = await updateCategory(tx.id, nextCategoryId, token);
      if (onTransactionUpdated) {
        onTransactionUpdated(updated);
      }
      setSavedId(tx.id);
      window.setTimeout(() => {
        setSavedId((prev) => (prev === tx.id ? null : prev));
      }, 1500);
    } catch (err) {
      if (err?.status === 401) {
        signOut();
        return;
      }
      setRowError(
        `Could not save category for "${
          tx.merchant_clean || tx.particulars
        }": ${err?.message || "Server error"}`
      );
    } finally {
      setSavingId(null);
    }
  }

  return (
    <div className="panel">
      <div className="panel-head">
        <div>
          <h3 className="panel-title">Transactions</h3>
          <p className="panel-meta">
            {filtered.length} row{filtered.length === 1 ? "" : "s"} • Edit
            category inline to save
          </p>
        </div>

        <div className="input-with-icon table-search">
          <Search size={14} className="input-icon" />
          <input
            type="search"
            className="input"
            placeholder="Search merchant..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(0);
            }}
            style={{ paddingTop: 8, paddingBottom: 8, fontSize: "0.83rem" }}
          />
        </div>
      </div>

      {/* GPay-style horizontal filter chips */}
      {chipNames.length > 0 && (
        <div className="chip-rail" role="tablist" aria-label="Filter by category">
          <button
            type="button"
            className={`filter-chip ${categoryFilter === "all" ? "active" : ""}`}
            onClick={() => {
              setCategoryFilter("all");
              setPage(0);
            }}
          >
            All ({transactions.length})
          </button>
          {chipNames.map((name) => (
            <button
              key={name}
              type="button"
              className={`filter-chip ${
                categoryFilter.toLowerCase() === name.toLowerCase()
                  ? "active"
                  : ""
              }`}
              onClick={() => {
                setCategoryFilter(name);
                setPage(0);
              }}
            >
              <CategoryIcon name={name} size={12} />
              <span>{name}</span>
            </button>
          ))}
        </div>
      )}

      {(error || rowError) && (
        <div
          className="alert alert-error"
          role="alert"
          style={{ marginBottom: 12 }}
        >
          <AlertCircle size={15} style={{ flexShrink: 0, marginTop: 2 }} />
          <span>{rowError || error}</span>
        </div>
      )}

      {loading ? (
        <div style={{ display: "grid", gap: 8 }}>
          {[0, 1, 2, 3, 4].map((idx) => (
            <div key={idx} className="skeleton" style={{ height: 46 }} />
          ))}
        </div>
      ) : visibleRows.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">
            <ReceiptText size={20} />
          </div>
          <h4>No transactions</h4>
          <p>
            {transactions.length === 0
              ? "Import a bank statement CSV to populate this month."
              : "Clear your search or filter to see more rows."}
          </p>
        </div>
      ) : (
        <>
          <div className="table-scroll">
            <table className="tx-table">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Particulars</th>
                  <th className="num">Withdrawal</th>
                  <th className="num">Deposit</th>
                  <th>Category</th>
                </tr>
              </thead>
              <tbody>
                {visibleRows.map((tx) => {
                  const isWithdrawal = tx.amount_paise < 0;
                  const isDeposit = tx.amount_paise > 0;
                  const label = tx.merchant_clean || tx.particulars;
                  const avatar = getMerchantAvatar(label);
                  const effectiveCategory = tx.category || "Uncategorized";
                  const selectValue = resolveSelectValue(tx);
                  const isSaving = savingId === tx.id;
                  const isSaved = savedId === tx.id;

                  return (
                    <tr key={tx.id}>
                      <td className="tx-date">
                        {formatShortDate(tx.booked_date)}
                      </td>
                      <td>
                        <div className="merchant-cell">
                          <div
                            className="merchant-avatar"
                            style={{ background: avatar.bg, color: avatar.fg }}
                            aria-hidden="true"
                          >
                            {avatar.initials}
                          </div>
                          <div className="tx-particulars">
                            <span className="tx-merchant" title={label}>
                              {label}
                            </span>
                            {tx.merchant_clean &&
                              tx.merchant_clean !== tx.particulars && (
                                <span className="tx-raw" title={tx.particulars}>
                                  {tx.particulars}
                                </span>
                              )}
                          </div>
                        </div>
                      </td>
                      <td className="num">
                        {isWithdrawal ? (
                          <span className="tx-withdrawal">
                            {formatINR(Math.abs(tx.amount_paise))}
                          </span>
                        ) : (
                          <span className="tx-dash">-</span>
                        )}
                      </td>
                      <td className="num">
                        {isDeposit ? (
                          <span className="tx-deposit">
                            {formatINR(tx.amount_paise)}
                          </span>
                        ) : (
                          <span className="tx-dash">-</span>
                        )}
                      </td>
                      <td>
                        <div className="cat-select-wrap">
                          <span
                            className="cat-dot"
                            style={{
                              background: getCategoryColor(effectiveCategory),
                            }}
                          />
                          <select
                            className="cat-select"
                            aria-label={`Category for ${label}`}
                            value={selectValue}
                            disabled={isSaving}
                            onChange={(e) =>
                              handleCategoryChange(tx, e.target.value)
                            }
                          >
                            <option value="">Uncategorized</option>
                            {selectValue.startsWith("name:") &&
                              !categoryOptions.some(
                                (c) =>
                                  c.name.toLowerCase() ===
                                  selectValue.slice(5).toLowerCase()
                              ) && (
                                <option value={selectValue}>
                                  {selectValue.slice(5)}
                                </option>
                              )}
                            {categoryOptions.map((cat) => (
                              <option key={cat.id} value={String(cat.id)}>
                                {cat.name}
                              </option>
                            ))}
                          </select>

                          {isSaving && (
                            <Loader2
                              size={13}
                              className="spin"
                              style={{ color: "var(--lilac)" }}
                            />
                          )}
                          {!isSaving && isSaved && (
                            <Check
                              size={14}
                              style={{ color: "var(--success)" }}
                            />
                          )}
                          {!isSaving && !isSaved && tx.needs_review && (
                            <span
                              className="badge badge-warning"
                              title="Low confidence prediction — review category"
                            >
                              Review
                            </span>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {totalPages > 1 && (
            <div className="pagination">
              <span>
                Page {safePage + 1} of {totalPages}
              </span>
              <div style={{ display: "flex", gap: 6 }}>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={safePage === 0}
                  onClick={() => setPage((p) => Math.max(0, p - 1))}
                >
                  <ChevronLeft size={14} /> Prev
                </button>
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  disabled={safePage >= totalPages - 1}
                  onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                >
                  Next <ChevronRight size={14} />
                </button>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
