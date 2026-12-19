const inrFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 2,
  minimumFractionDigits: 0,
});

const inrCompactFormatter = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

export function paiseToRupees(paise) {
  return (Number(paise) || 0) / 100;
}

export function formatINR(paise, { compact = false, signed = false } = {}) {
  const value = paiseToRupees(paise);
  const absValue = Math.abs(value);
  const formatted = (compact ? inrCompactFormatter : inrFormatter).format(
    absValue
  );
  if (value < 0) {
    return `-${formatted}`;
  }
  if (signed && value > 0) {
    return `+${formatted}`;
  }
  return formatted;
}

export function formatRupees(rupees) {
  return inrFormatter.format(Number(rupees) || 0);
}

export function formatShortDate(isoDate) {
  if (!isoDate) return "-";
  const parsed = new Date(`${isoDate}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return isoDate;
  return parsed.toLocaleDateString("en-IN", {
    month: "short",
    day: "2-digit",
  });
}

export function formatMonthLabel(year, month) {
  const parsed = new Date(year, month - 1, 1);
  return parsed.toLocaleDateString("en-IN", {
    month: "long",
    year: "numeric",
  });
}

export function getMonthDateRange(year, month) {
  const lastDay = new Date(year, month, 0).getDate();
  const mm = String(month).padStart(2, "0");
  const dd = String(lastDay).padStart(2, "0");
  return {
    date_from: `${year}-${mm}-01`,
    date_to: `${year}-${mm}-${dd}`,
  };
}

// Muted browns, rose, and mauve keep categories distinct without overpowering the UI.
export const PASTEL_PALETTE = [
  "#9A6D61",
  "#C47F88",
  "#A98572",
  "#B99AA0",
  "#80645C",
  "#D4A3A0",
  "#9B7C83",
  "#C69A8F",
  "#A99A96",
  "#B97970",
  "#8D7569",
  "#D2B6B1",
];

const CATEGORY_COLOR_MAP = {
  food: "#C47F88",
  "food & dining": "#C47F88",
  shopping: "#9A6D61",
  transport: "#A98572",
  entertainment: "#9B7C83",
  groceries: "#80645C",
  "housing & utilities": "#B18A70",
  healthcare: "#B99AA0",
  education: "#A18A94",
  "financial charges": "#B97970",
  transfers: "#8D7569",
  income: "#8A6858",
  other: "#988985",
  uncategorized: "#B4A7A5",
};

export function getCategoryColor(category, fallbackIndex = 0) {
  const key = String(category || "uncategorized").trim().toLowerCase();
  return (
    CATEGORY_COLOR_MAP[key] ||
    PASTEL_PALETTE[fallbackIndex % PASTEL_PALETTE.length]
  );
}

// Soft GPay-style merchant avatar tint pairs (background + foreground ink)
const AVATAR_TONES = [
  { bg: "#FAEDF0", fg: "#8F505D" },
  { bg: "#F7EFEA", fg: "#76544B" },
  { bg: "#F1E5E8", fg: "#75505A" },
  { bg: "#F4ECE6", fg: "#795B4F" },
  { bg: "#F9E8ED", fg: "#994F63" },
  { bg: "#F0E9E8", fg: "#625250" },
];

export function getMerchantAvatar(label) {
  const clean = String(label || "T").trim();
  const letters = clean
    .replace(/[^a-zA-Z0-9\s]/g, " ")
    .split(/\s+/)
    .filter(Boolean);
  const initials =
    letters.length >= 2
      ? (letters[0][0] + letters[1][0]).toUpperCase()
      : (letters[0] || "P").slice(0, 2).toUpperCase();

  let hash = 0;
  for (let i = 0; i < clean.length; i += 1) {
    hash = (hash * 31 + clean.charCodeAt(i)) | 0;
  }
  const tone = AVATAR_TONES[Math.abs(hash) % AVATAR_TONES.length];
  return { initials, bg: tone.bg, fg: tone.fg };
}

export function getBankCardStyle(bankName = "", index = 0) {
  const name = bankName.toLowerCase();
  if (name.includes("hdfc")) return "bank-card-lilac";
  if (name.includes("icici")) return "bank-card-blush";
  if (name.includes("sbi")) return "bank-card-periwinkle";
  if (name.includes("axis")) return "bank-card-plum";
  const styles = [
    "bank-card-lilac",
    "bank-card-blush",
    "bank-card-periwinkle",
    "bank-card-plum",
  ];
  return styles[index % styles.length];
}

