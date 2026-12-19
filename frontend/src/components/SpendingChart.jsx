import { useMemo, useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { TrendingUp } from "lucide-react";
import { formatINR, formatShortDate, paiseToRupees } from "../utils/format.js";

function SpendingTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  const amountPaise = payload[0].payload.amountPaise;
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip-label">{label}</div>
      <div className="chart-tooltip-value">{formatINR(amountPaise)}</div>
      <div style={{ fontSize: "0.75rem", color: "var(--ink-3)", marginTop: 2 }}>
        Withdrawals only
      </div>
    </div>
  );
}

function formatAxisRupees(value) {
  if (value >= 100000) return `₹${(value / 100000).toFixed(1)}L`;
  if (value >= 1000) return `₹${(value / 1000).toFixed(0)}k`;
  return `₹${value}`;
}

function formatMonthKey(key) {
  const [y, m] = key.split("-").map(Number);
  const d = new Date(y, m - 1, 1);
  return d.toLocaleDateString("en-IN", { month: "short", year: "2-digit" });
}

export default function SpendingChart({
  transactions,
  allTransactions,
  loading,
}) {
  const [granularity, setGranularity] = useState("daily");

  const series = useMemo(() => {
    const source = granularity === "daily" ? transactions : allTransactions;
    const buckets = new Map();

    for (const tx of source) {
      // Strictly include withdrawals only (negative amount_paise)
      if (tx.amount_paise >= 0) continue;
      const key =
        granularity === "daily" ? tx.booked_date : tx.booked_date.slice(0, 7);
      buckets.set(key, (buckets.get(key) || 0) + Math.abs(tx.amount_paise));
    }

    return [...buckets.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([key, amountPaise]) => ({
        key,
        label:
          granularity === "daily" ? formatShortDate(key) : formatMonthKey(key),
        amountPaise,
        value: paiseToRupees(amountPaise),
      }));
  }, [granularity, transactions, allTransactions]);

  return (
    <div className="panel">
      <div className="panel-head">
        <div>
          <h3 className="panel-title">Spending trend</h3>
          <p className="panel-meta">Withdrawals only, deposits excluded</p>
        </div>

        <div className="segmented" role="group" aria-label="Chart granularity">
          <button
            type="button"
            className={granularity === "daily" ? "active" : ""}
            onClick={() => setGranularity("daily")}
          >
            Daily
          </button>
          <button
            type="button"
            className={granularity === "monthly" ? "active" : ""}
            onClick={() => setGranularity("monthly")}
          >
            Monthly
          </button>
        </div>
      </div>

      {loading ? (
        <div style={{ display: "grid", gap: 12, padding: "24px 0" }}>
          <div className="skeleton" style={{ height: 220, borderRadius: 20 }} />
        </div>
      ) : series.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">
            <TrendingUp size={22} />
          </div>
          <h4>Nothing to plot yet</h4>
          <p>
            Once withdrawals appear for this{" "}
            {granularity === "daily" ? "month" : "account"}, your trend line
            will render here.
          </p>
        </div>
      ) : (
        <div className="chart-body">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart
              data={series}
              margin={{ top: 12, right: 12, left: 0, bottom: 4 }}
            >
              <defs>
                <linearGradient id="paiseAreaFill" x1="0" y1="0" x2="0" y2="1">
                  <stop
                    offset="0%"
                    stopColor="var(--chart-fill-top)"
                    stopOpacity={1}
                  />
                  <stop
                    offset="100%"
                    stopColor="var(--chart-fill-bottom)"
                    stopOpacity={1}
                  />
                </linearGradient>
              </defs>
              <CartesianGrid
                stroke="var(--chart-grid)"
                strokeDasharray="4 4"
                vertical={false}
              />
              <XAxis
                dataKey="label"
                tick={{ fill: "var(--chart-axis)", fontSize: 12 }}
                tickLine={false}
                axisLine={false}
                minTickGap={18}
              />
              <YAxis
                tickFormatter={formatAxisRupees}
                tick={{ fill: "var(--chart-axis)", fontSize: 12 }}
                tickLine={false}
                axisLine={false}
                width={58}
              />
              <Tooltip content={<SpendingTooltip />} />
              <Area
                type="monotone"
                dataKey="value"
                stroke="var(--chart-line)"
                strokeWidth={2.5}
                fill="url(#paiseAreaFill)"
                dot={{
                  r: 3,
                  fill: "var(--surface)",
                  stroke: "var(--chart-line)",
                  strokeWidth: 2,
                }}
                activeDot={{
                  r: 5.5,
                  fill: "var(--pink)",
                  stroke: "var(--surface)",
                  strokeWidth: 2,
                }}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  );
}
