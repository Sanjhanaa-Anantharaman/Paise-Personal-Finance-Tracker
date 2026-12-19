import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import { PieChart as PieChartIcon } from "lucide-react";
import { formatINR, formatMonthLabel, getCategoryColor, paiseToRupees } from "../utils/format.js";

function CategoryTooltip({ active, payload }) {
  if (!active || !payload?.length) return null;
  const item = payload[0].payload;
  return (
    <div className="chart-tooltip">
      <div className="chart-tooltip-label">{item.category}</div>
      <div className="chart-tooltip-value">{formatINR(item.amountPaise)}</div>
      <div style={{ fontSize: "0.75rem", color: "var(--ink-3)", marginTop: 2 }}>
        {item.percent.toFixed(1)}% of spending
        {item.transactionCount != null ? ` • ${item.transactionCount} txns` : ""}
      </div>
    </div>
  );
}

export default function CategoryChart({
  spendingSummary,
  year,
  month,
  loading,
}) {
  const rawCategories = spendingSummary?.categories ?? [];
  const totalPaise = spendingSummary?.total_spending ?? 0;

  const data = [...rawCategories]
    .filter((entry) => entry.amount > 0)
    .sort((a, b) => b.amount - a.amount)
    .map((entry, index) => ({
      category: entry.category,
      amountPaise: entry.amount,
      value: paiseToRupees(entry.amount),
      transactionCount: entry.transaction_count,
      percent: totalPaise > 0 ? (entry.amount / totalPaise) * 100 : 0,
      color: getCategoryColor(entry.category, index),
    }));

  return (
    <div className="panel">
      <div className="panel-head">
        <div>
          <h3 className="panel-title">By category</h3>
          <p className="panel-meta">
            Withdrawals • {formatMonthLabel(year, month)}
          </p>
        </div>
      </div>

      {loading ? (
        <div style={{ display: "grid", gap: 12, padding: "24px 0" }}>
          <div className="skeleton" style={{ height: 180, borderRadius: 20 }} />
          <div className="skeleton" style={{ width: "60%" }} />
        </div>
      ) : data.length === 0 ? (
        <div className="empty-state">
          <div className="empty-icon">
            <PieChartIcon size={22} />
          </div>
          <h4>No spending recorded</h4>
          <p>
            Upload a statement or pick another month to see category-wise
            withdrawals here.
          </p>
        </div>
      ) : (
        <div className="donut-layout">
          <div className="donut-wrap">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data}
                  dataKey="value"
                  nameKey="category"
                  cx="50%"
                  cy="50%"
                  innerRadius="62%"
                  outerRadius="88%"
                  paddingAngle={2.5}
                  stroke="var(--surface)"
                  strokeWidth={2}
                >
                  {data.map((entry) => (
                    <Cell key={entry.category} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip content={<CategoryTooltip />} />
              </PieChart>
            </ResponsiveContainer>
            <div className="donut-center">
              <span className="label-caps">Total</span>
              <span className="donut-center-value">
                {formatINR(totalPaise, { compact: true })}
              </span>
            </div>
          </div>

          <div className="legend-list">
            {data.map((item) => (
              <div key={item.category} className="legend-item">
                <div className="legend-left">
                  <span
                    className="legend-dot"
                    style={{ background: item.color }}
                  />
                  <span className="legend-name" title={item.category}>
                    {item.category}
                  </span>
                </div>
                <span className="legend-value">
                  {formatINR(item.amountPaise, { compact: true })}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
