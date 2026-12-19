import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowDownLeft,
  ArrowUpRight,
  List,
  Loader2,
  Plus,
  RefreshCw,
  Target,
  Upload,
  Wallet,
  X,
} from "lucide-react";
import BudgetView from "../components/BudgetView.jsx";
import CategoryChart from "../components/CategoryChart.jsx";
import Navbar from "../components/Navbar.jsx";
import SpendingChart from "../components/SpendingChart.jsx";
import TransactionTable from "../components/TransactionTable.jsx";
import UploadStatement from "../components/UploadStatement.jsx";
import { useAuth } from "../context/AuthContext.jsx";
import {
  createAccount,
  getAccounts,
  getBudgets,
  getCategories,
  getSpendingSummary,
  getTransactions,
} from "../services/api.js";
import {
  formatINR,
  formatMonthLabel,
  getBankCardStyle,
  getMonthDateRange,
} from "../utils/format.js";

async function fetchAllTransactions(token, extraParams = {}) {
  const collected = [];
  const limit = 200;
  let offset = 0;

  for (let page = 0; page < 10; page += 1) {
    const batch = await getTransactions(
      { ...extraParams, limit, offset },
      token
    );
    collected.push(...batch);
    if (batch.length < limit) break;
    offset += limit;
  }
  return collected;
}

export default function Dashboard() {
  const { token, signOut } = useAuth();
  const now = new Date();

  const [activeTab, setActiveTab] = useState("overview");
  const [year, setYear] = useState(now.getFullYear());
  const [month, setMonth] = useState(now.getMonth() + 1);

  const [accounts, setAccounts] = useState([]);
  const [selectedAccountId, setSelectedAccountId] = useState(null);
  const [categories, setCategories] = useState([]);
  const [monthTransactions, setMonthTransactions] = useState([]);
  const [allTransactions, setAllTransactions] = useState([]);
  const [spendingSummary, setSpendingSummary] = useState(null);
  const [budgets, setBudgets] = useState([]);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [budgetError, setBudgetError] = useState("");

  const [showAccountModal, setShowAccountModal] = useState(false);
  const [accountName, setAccountName] = useState("");
  const [bankName, setBankName] = useState("");
  const [creatingAccount, setCreatingAccount] = useState(false);
  const [accountError, setAccountError] = useState("");

  const handleAuthError = useCallback(
    (err) => {
      if (err?.status === 401) {
        signOut();
        return true;
      }
      return false;
    },
    [signOut]
  );

  const loadDashboard = useCallback(
    async ({ silent = false, targetYear = year, targetMonth = month } = {}) => {
      if (silent) setRefreshing(true);
      else setLoading(true);
      setError("");
      setBudgetError("");

      const range = getMonthDateRange(targetYear, targetMonth);

      try {
        const [
          accountsData,
          categoriesData,
          monthTxData,
          allTxData,
          summaryData,
          budgetsData,
        ] = await Promise.all([
          getAccounts(token),
          getCategories(token),
          fetchAllTransactions(token, range),
          fetchAllTransactions(token),
          getSpendingSummary(targetYear, targetMonth, token),
          getBudgets(targetYear, targetMonth, token).catch((err) => {
            if (!handleAuthError(err)) {
              setBudgetError(err?.message || "Failed to load budgets.");
            }
            return [];
          }),
        ]);

        setAccounts(accountsData);
        setSelectedAccountId((prev) =>
          prev && accountsData.some((a) => a.id === prev)
            ? prev
            : accountsData[0]?.id ?? null
        );
        setCategories(categoriesData);
        setMonthTransactions(monthTxData);
        setAllTransactions(allTxData);
        setSpendingSummary(summaryData);
        setBudgets(budgetsData);
      } catch (err) {
        if (handleAuthError(err)) return;
        setError(err?.message || "Unable to load dashboard.");
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [token, year, month, handleAuthError]
  );

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const refreshAnalyticsAndBudgets = useCallback(async () => {
    try {
      const [summaryData, budgetsData] = await Promise.all([
        getSpendingSummary(year, month, token),
        getBudgets(year, month, token),
      ]);
      setSpendingSummary(summaryData);
      setBudgets(budgetsData);
      setBudgetError("");
    } catch (err) {
      if (handleAuthError(err)) return;
      setBudgetError(err?.message || "Failed to refresh analytics.");
    }
  }, [year, month, token, handleAuthError]);

  const handleTransactionUpdated = useCallback(
    (updatedTx) => {
      setMonthTransactions((prev) =>
        prev.map((tx) => (tx.id === updatedTx.id ? updatedTx : tx))
      );
      setAllTransactions((prev) =>
        prev.map((tx) => (tx.id === updatedTx.id ? updatedTx : tx))
      );
      refreshAnalyticsAndBudgets();
    },
    [refreshAnalyticsAndBudgets]
  );

  const handleCategoryCreated = useCallback((newCategory) => {
    setCategories((prev) =>
      prev.some((c) => c.id === newCategory.id) ? prev : [...prev, newCategory]
    );
  }, []);

  const handleUploadSuccess = useCallback(
    async (result) => {
      const imported = result?.transactions || [];
      const currentRange = getMonthDateRange(year, month);
      const hasCurrentMonthRows = imported.some(
        (tx) =>
          tx.booked_date >= currentRange.date_from &&
          tx.booked_date <= currentRange.date_to
      );

      if (!hasCurrentMonthRows && imported.length > 0) {
        const latest = [...imported].sort((a, b) =>
          b.booked_date.localeCompare(a.booked_date)
        )[0];
        const [y, m] = latest.booked_date.split("-").map(Number);
        const currentDate = new Date();
        const isNotFutureMonth =
          y < currentDate.getFullYear() ||
          (y === currentDate.getFullYear() && m <= currentDate.getMonth() + 1);
        if (y && m && isNotFutureMonth) {
          setYear(y);
          setMonth(m);
          await loadDashboard({ silent: true, targetYear: y, targetMonth: m });
          return;
        }
      }

      await loadDashboard({ silent: true });
    },
    [year, month, loadDashboard]
  );

  async function handleCreateAccount(event) {
    event.preventDefault();
    setAccountError("");
    if (!accountName.trim() || !bankName.trim()) {
      setAccountError("Enter account name and bank name.");
      return;
    }

    setCreatingAccount(true);
    try {
      const created = await createAccount(
        { name: accountName, bank_name: bankName },
        token
      );
      setAccounts((prev) => [...prev, created]);
      setSelectedAccountId(created.id);
      setAccountName("");
      setBankName("");
      setShowAccountModal(false);
    } catch (err) {
      if (handleAuthError(err)) return;
      setAccountError(err?.message || "Could not create account.");
    } finally {
      setCreatingAccount(false);
    }
  }

  function handlePrevMonth() {
    if (month === 1) {
      setYear((y) => y - 1);
      setMonth(12);
    } else {
      setMonth((m) => m - 1);
    }
  }

  function handleNextMonth() {
    const currentDate = new Date();
    const isAtOrBeyondCurrentMonth =
      year > currentDate.getFullYear() ||
      (year === currentDate.getFullYear() &&
        month >= currentDate.getMonth() + 1);
    if (isAtOrBeyondCurrentMonth) return;

    if (month === 12) {
      setYear((y) => y + 1);
      setMonth(1);
    } else {
      setMonth((m) => m + 1);
    }
  }

  const isCurrentMonth =
    year === now.getFullYear() && month === now.getMonth() + 1;

  const metrics = useMemo(() => {
    let withdrawalsPaise = 0;
    let depositsPaise = 0;
    let reviewCount = 0;
    for (const tx of monthTransactions) {
      if (tx.amount_paise < 0) withdrawalsPaise += Math.abs(tx.amount_paise);
      if (tx.amount_paise > 0) depositsPaise += tx.amount_paise;
      if (tx.needs_review) reviewCount += 1;
    }
    const spentPaise = spendingSummary?.total_spending ?? withdrawalsPaise;
    const netPaise = depositsPaise - spentPaise;
    const overspentCount = budgets.filter(
      (b) => b.overspent || b.remaining < 0
    ).length;

    return {
      spentPaise,
      depositsPaise,
      netPaise,
      txCount: monthTransactions.length,
      reviewCount,
      overspentCount,
    };
  }, [monthTransactions, spendingSummary, budgets]);

  return (
    <div className="app-shell">
      <Navbar
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        year={year}
        month={month}
        onPrevMonth={handlePrevMonth}
        onNextMonth={handleNextMonth}
        disableNextMonth={isCurrentMonth}
      />

      <main className="page-container">
        {error && (
          <div className="alert alert-error" role="alert">
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
            <span>{error}</span>
          </div>
        )}

        {/* Overview Tab */}
        {activeTab === "overview" && (
          <>
            {/* CRED balance block + GPay quick-action rail + PhonePe 2x2 tiles */}
            <section className="overview-top">
              <div className="balance-block">
                <div className="balance-top">
                  <div>
                    <span className="label-caps">
                      Spent in {formatMonthLabel(year, month)}
                    </span>
                    <div className="balance-amount">
                      {loading ? "—" : formatINR(metrics.spentPaise)}
                    </div>
                    <p className="balance-note">
                      {metrics.txCount} txn{metrics.txCount === 1 ? "" : "s"} •
                      Withdrawals only
                    </p>
                  </div>

                  <button
                    type="button"
                    className="icon-btn"
                    onClick={() => loadDashboard({ silent: true })}
                    disabled={refreshing || loading}
                    title="Refresh data"
                    aria-label="Refresh data"
                  >
                    <RefreshCw
                      size={15}
                      className={refreshing ? "spin" : ""}
                    />
                  </button>
                </div>

                {/* GPay-style circular quick actions */}
                <div className="quick-rail">
                  <button
                    type="button"
                    className="quick-action"
                    onClick={() => setActiveTab("upload")}
                  >
                    <div className="quick-action-circle">
                      <Upload size={18} />
                    </div>
                    <span>Import CSV</span>
                  </button>

                  <button
                    type="button"
                    className="quick-action"
                    onClick={() => setActiveTab("budgets")}
                  >
                    <div className="quick-action-circle">
                      <Target size={18} />
                    </div>
                    <span>Budgets</span>
                  </button>

                  <button
                    type="button"
                    className="quick-action"
                    onClick={() => {
                      setAccountError("");
                      setShowAccountModal(true);
                    }}
                  >
                    <div className="quick-action-circle">
                      <Plus size={18} />
                    </div>
                    <span>Add account</span>
                  </button>

                  <button
                    type="button"
                    className="quick-action"
                    onClick={() => setActiveTab("transactions")}
                  >
                    <div className="quick-action-circle">
                      <List size={18} />
                    </div>
                    <span>Activity</span>
                  </button>
                </div>
              </div>

              {/* PhonePe-style 2x2 snapshot grid */}
              <div className="snapshot-grid">
                <div className="snapshot-tile">
                  <div className="snapshot-tile-head">
                    <span className="label-caps">Money in</span>
                    <div className="snapshot-icon green">
                      <ArrowDownLeft size={16} />
                    </div>
                  </div>
                  <div className="snapshot-value pos">
                    {loading
                      ? "—"
                      : formatINR(metrics.depositsPaise, { compact: true })}
                  </div>
                </div>

                <div className="snapshot-tile">
                  <div className="snapshot-tile-head">
                    <span className="label-caps">Net flow</span>
                    <div className="snapshot-icon lilac">
                      <ArrowUpRight size={16} />
                    </div>
                  </div>
                  <div
                    className={`snapshot-value ${
                      metrics.netPaise >= 0 ? "pos" : "neg"
                    }`}
                  >
                    {loading
                      ? "—"
                      : formatINR(metrics.netPaise, {
                          compact: true,
                          signed: true,
                        })}
                  </div>
                </div>

                <div className="snapshot-tile">
                  <div className="snapshot-tile-head">
                    <span className="label-caps">To review</span>
                    <div className="snapshot-icon pink">
                      <Wallet size={16} />
                    </div>
                  </div>
                  <div className="snapshot-value">
                    {loading ? "—" : metrics.reviewCount}
                  </div>
                </div>

                <div className="snapshot-tile">
                  <div className="snapshot-tile-head">
                    <span className="label-caps">Overspent</span>
                    <div
                      className={`snapshot-icon ${
                        metrics.overspentCount > 0 ? "danger" : "green"
                      }`}
                    >
                      <AlertTriangle size={16} />
                    </div>
                  </div>
                  <div
                    className={`snapshot-value ${
                      metrics.overspentCount > 0 ? "neg" : ""
                    }`}
                  >
                    {loading ? "—" : metrics.overspentCount}
                  </div>
                </div>
              </div>
            </section>

            {/* CRED-style horizontal bank cards strip */}
            <section aria-label="Your accounts">
              <div className="section-bar">
                <span className="label-caps">
                  Accounts ({accounts.length})
                </span>
              </div>
              <div className="cards-strip">
                {accounts.map((acc, idx) => (
                  <button
                    key={acc.id}
                    type="button"
                    className={`bank-card ${getBankCardStyle(
                      acc.bank_name,
                      idx
                    )} ${selectedAccountId === acc.id ? "active" : ""}`}
                    onClick={() => setSelectedAccountId(acc.id)}
                  >
                    <div className="bank-card-top">
                      <div className="bank-chip" />
                      <span className="bank-card-bank">{acc.bank_name}</span>
                    </div>
                    <div className="bank-card-name">{acc.name}</div>
                  </button>
                ))}

                <button
                  type="button"
                  className="bank-card-add"
                  onClick={() => {
                    setAccountError("");
                    setShowAccountModal(true);
                  }}
                >
                  <Plus size={18} />
                  <span>Add account</span>
                </button>
              </div>
            </section>

            <section className="charts-grid">
              <SpendingChart
                transactions={monthTransactions}
                allTransactions={allTransactions}
                loading={loading}
              />
              <CategoryChart
                spendingSummary={spendingSummary}
                year={year}
                month={month}
                loading={loading}
              />
            </section>

            <BudgetView
              budgets={budgets}
              categories={categories}
              year={year}
              month={month}
              loading={loading}
              error={budgetError}
              onBudgetSaved={refreshAnalyticsAndBudgets}
            />

            <TransactionTable
              transactions={monthTransactions}
              categories={categories}
              loading={loading}
              error={error}
              onTransactionUpdated={handleTransactionUpdated}
              onCategoryCreated={handleCategoryCreated}
            />
          </>
        )}

        {/* Activity Tab */}
        {activeTab === "transactions" && (
          <TransactionTable
            transactions={monthTransactions}
            categories={categories}
            loading={loading}
            error={error}
            onTransactionUpdated={handleTransactionUpdated}
            onCategoryCreated={handleCategoryCreated}
          />
        )}

        {/* Budgets Tab */}
        {activeTab === "budgets" && (
          <>
            <BudgetView
              budgets={budgets}
              categories={categories}
              year={year}
              month={month}
              loading={loading}
              error={budgetError}
              onBudgetSaved={refreshAnalyticsAndBudgets}
            />
            <CategoryChart
              spendingSummary={spendingSummary}
              year={year}
              month={month}
              loading={loading}
            />
          </>
        )}

        {/* Import Tab */}
        {activeTab === "upload" && (
          <div className="split-grid">
            <UploadStatement
              accounts={accounts}
              selectedAccountId={selectedAccountId}
              onSelectAccount={setSelectedAccountId}
              onOpenNewAccount={() => setShowAccountModal(true)}
              onUploadSuccess={handleUploadSuccess}
            />

            <div className="panel import-panel">
              <div className="panel-head">
                <div>
                  <h3 className="panel-title">CSV mapping rules</h3>
                  <p className="panel-meta">
                    Matches your existing backend importer
                  </p>
                </div>
              </div>
              <div className="rule-list">
                <div className="rule-item">
                  <strong>Withdrawal vs Deposit</strong>
                  <span>
                    Withdrawals save as negative paise, deposits as positive.
                    Charts and budgets count withdrawals only.
                  </span>
                </div>
                <div className="rule-item">
                  <strong>Balance column stays separate</strong>
                  <span>
                    Running <code>balance</code> is saved in{" "}
                    <code>balance_paise</code> — never counted as an expense.
                  </span>
                </div>
                <div className="rule-item">
                  <strong>Automatic duplicate check</strong>
                  <span>
                    Re-uploading the same statement skips existing rows safely.
                  </span>
                </div>
              </div>
            </div>
          </div>
        )}
      </main>

      {/* Add Account Modal */}
      {showAccountModal && (
        <div
          className="modal-backdrop"
          role="dialog"
          aria-modal="true"
          aria-labelledby="create-account-title"
          onClick={() => !creatingAccount && setShowAccountModal(false)}
        >
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="panel-head" style={{ marginBottom: 14 }}>
              <div>
                <h3 className="panel-title" id="create-account-title">
                  Add bank account
                </h3>
                <p className="panel-meta">Appears in your cards strip</p>
              </div>
              <button
                type="button"
                className="icon-btn ghost"
                aria-label="Close modal"
                onClick={() => setShowAccountModal(false)}
                disabled={creatingAccount}
              >
                <X size={18} />
              </button>
            </div>

            <form
              onSubmit={handleCreateAccount}
              style={{ display: "flex", flexDirection: "column", gap: 13 }}
            >
              {accountError && (
                <div className="alert alert-error" role="alert">
                  <AlertCircle size={15} />
                  <span>{accountError}</span>
                </div>
              )}

              <div className="field">
                <label htmlFor="account-name">Account label</label>
                <input
                  id="account-name"
                  className="input"
                  placeholder="e.g. Salary Savings"
                  value={accountName}
                  onChange={(e) => setAccountName(e.target.value)}
                  disabled={creatingAccount}
                  required
                />
              </div>

              <div className="field">
                <label htmlFor="bank-name">Bank</label>
                <input
                  id="bank-name"
                  className="input"
                  placeholder="e.g. HDFC, ICICI, SBI, Axis"
                  value={bankName}
                  onChange={(e) => setBankName(e.target.value)}
                  disabled={creatingAccount}
                  required
                />
              </div>

              <div
                style={{
                  display: "flex",
                  justifyContent: "flex-end",
                  gap: 8,
                  marginTop: 6,
                }}
              >
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setShowAccountModal(false)}
                  disabled={creatingAccount}
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={creatingAccount}
                >
                  {creatingAccount ? (
                    <>
                      <Loader2 size={15} className="spin" /> Adding...
                    </>
                  ) : (
                    "Add account"
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
