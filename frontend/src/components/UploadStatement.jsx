import { useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  FileSpreadsheet,
  Info,
  Loader2,
  Plus,
  UploadCloud,
} from "lucide-react";
import { useAuth } from "../context/AuthContext.jsx";
import { uploadStatement } from "../services/api.js";

export default function UploadStatement({
  accounts,
  selectedAccountId,
  onSelectAccount,
  onOpenNewAccount,
  onUploadSuccess,
  compact = false,
}) {
  const { token, signOut } = useAuth();
  const inputRef = useRef(null);

  const [file, setFile] = useState(null);
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [status, setStatus] = useState(null); // { type: 'success'|'error', message, details? }

  function pickFile(selected) {
    if (!selected) return;
    setStatus(null);
    if (!selected.name.toLowerCase().endsWith(".csv")) {
      setFile(null);
      setStatus({
        type: "error",
        message: "Please choose a .csv bank statement file.",
      });
      return;
    }
    setFile(selected);
  }

  function handleDrop(event) {
    event.preventDefault();
    setDragActive(false);
    const dropped = event.dataTransfer?.files?.[0];
    pickFile(dropped);
  }

  async function handleUpload() {
    if (!selectedAccountId) {
      setStatus({
        type: "error",
        message: "Create or select a bank account before uploading.",
      });
      return;
    }
    if (!file) {
      setStatus({
        type: "error",
        message: "Select a .csv statement file first.",
      });
      return;
    }

    setUploading(true);
    setStatus(null);
    try {
      const result = await uploadStatement(selectedAccountId, file, token);
      setStatus({
        type: "success",
        message: `Imported ${result.rows_added} new transaction${
          result.rows_added === 1 ? "" : "s"
        } (${result.rows_skipped} skipped as duplicates out of ${
          result.rows_total
        } rows).`,
      });
      setFile(null);
      if (inputRef.current) {
        inputRef.current.value = "";
      }
      if (onUploadSuccess) {
        await onUploadSuccess(result);
      }
    } catch (err) {
      if (err?.status === 401) {
        signOut();
        return;
      }
      const rawMessage = err?.message || "Statement upload failed.";
      const missingBalanceHint =
        rawMessage.toLowerCase().includes("balance") &&
        rawMessage.toLowerCase().includes("missing required headers")
          ? " Tip: If your CSV names the running balance column 'Amount', rename that header to 'Balance' — balance is stored separately and never counted as a transaction amount."
          : "";
      const rowErrors = Array.isArray(err?.detail?.errors)
        ? err.detail.errors
        : [];
      setStatus({
        type: "error",
        message: rawMessage + missingBalanceHint,
        details: rowErrors,
      });
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="panel import-panel">
      <div className="panel-head">
        <div>
          <h3 className="panel-title">Import CSV statement</h3>
          <p className="panel-meta">
            Headers: Date, Particulars, Withdrawal(s), Deposit, Balance
          </p>
        </div>
        {accounts.length === 0 && (
          <button
            type="button"
            className="btn btn-soft btn-sm"
            onClick={onOpenNewAccount}
          >
            <Plus size={14} /> Add account
          </button>
        )}
      </div>

      <div
        className={`dropzone ${dragActive ? "drag-active" : ""}`}
        role="button"
        tabIndex={0}
        onClick={() => inputRef.current?.click()}
        onKeyDown={(e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            inputRef.current?.click();
          }
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setDragActive(true);
        }}
        onDragLeave={() => setDragActive(false)}
        onDrop={handleDrop}
        style={compact ? { padding: "20px 16px" } : undefined}
      >
        <input
          ref={inputRef}
          type="file"
          accept=".csv,text/csv"
          style={{ display: "none" }}
          onChange={(e) => pickFile(e.target.files?.[0])}
        />
        <div className="dropzone-icon">
          {file ? <FileSpreadsheet size={22} /> : <UploadCloud size={22} />}
        </div>
        {file ? (
          <>
            <strong style={{ fontSize: "0.92rem" }}>{file.name}</strong>
            <span style={{ fontSize: "0.78rem", color: "var(--ink-3)" }}>
              {(file.size / 1024).toFixed(1)} KB • Click to replace
            </span>
          </>
        ) : (
          <>
            <strong style={{ fontSize: "0.92rem" }}>
              Drop your bank CSV here, or click to browse
            </strong>
            <span style={{ fontSize: "0.78rem", color: "var(--ink-3)" }}>
              DD-MM-YYYY dates • Max 5 MB • Duplicates skipped automatically
            </span>
          </>
        )}
      </div>

      <div className="upload-controls">
        <div className="field">
          <label htmlFor="upload-account">Target account</label>
          <select
            id="upload-account"
            className="select"
            value={selectedAccountId ?? ""}
            onChange={(e) =>
              onSelectAccount(e.target.value ? Number(e.target.value) : null)
            }
            disabled={accounts.length === 0 || uploading}
          >
            {accounts.length === 0 ? (
              <option value="">No accounts yet — create one first</option>
            ) : (
              accounts.map((acc) => (
                <option key={acc.id} value={acc.id}>
                  {acc.name} — {acc.bank_name}
                </option>
              ))
            )}
          </select>
        </div>

        <button
          type="button"
          className="btn btn-primary"
          onClick={handleUpload}
          disabled={uploading || !file || !selectedAccountId}
        >
          {uploading ? (
            <>
              <Loader2 size={16} className="spin" />
              Uploading...
            </>
          ) : (
            <>
              <UploadCloud size={16} />
              Upload statement
            </>
          )}
        </button>
      </div>

      <div className="alert alert-info" style={{ alignItems: "center" }}>
        <Info size={16} style={{ flexShrink: 0 }} />
        <span style={{ fontSize: "0.82rem" }}>
          Running balance is preserved separately in the backend and is never
          treated as a transaction amount.
        </span>
      </div>

      {status && (
        <div
          className={`alert ${
            status.type === "success" ? "alert-success" : "alert-error"
          }`}
          role={status.type === "error" ? "alert" : "status"}
        >
          {status.type === "success" ? (
            <CheckCircle2 size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          ) : (
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
          )}
          <div>
            <div>{status.message}</div>
            {status.details?.length > 0 && (
              <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                {status.details.slice(0, 5).map((item, idx) => (
                  <li key={`${item.row}-${idx}`}>
                    Row {item.row}: {item.message}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
