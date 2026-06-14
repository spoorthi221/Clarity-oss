import { useState } from "react";

interface ShareDialogProps {
  cardType: string;
  onClose: () => void;
}

const CARD_LABELS: Record<string, string> = {
  tax_readiness: "Tax Readiness Score",
  net_worth: "Net Worth Summary",
  financial_health: "Financial Health Score",
};

export function ShareDialog({ cardType, onClose }: ShareDialogProps) {
  const [pin, setPin] = useState("");
  const [shareUrl, setShareUrl] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [copied, setCopied] = useState(false);

  const handleCreate = async () => {
    if (pin.length < 4 || !/^\d+$/.test(pin)) {
      setError("Enter a 4-6 digit PIN");
      return;
    }
    setLoading(true);
    setError("");
    try {
      const token = localStorage.getItem("token") || "";
      const res = await fetch("/api/share/create", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ card_type: cardType, pin }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to create share link");
      setShareUrl(window.location.origin + data.share_url);
    } catch (e: any) {
      setError(e.message || "Something went wrong");
    }
    setLoading(false);
  };

  const handleCopy = async () => {
    await navigator.clipboard.writeText(shareUrl);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm" onClick={onClose}>
      <div
        className="bg-[#1a1a2e] rounded-2xl p-6 w-[90%] max-w-md shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <h3 className="text-lg font-semibold text-white mb-1">
          Share {CARD_LABELS[cardType] || cardType}
        </h3>
        <p className="text-sm text-gray-400 mb-6">
          Anyone with the link sees your score. Full details require the PIN.
        </p>

        {!shareUrl ? (
          <>
            <label className="text-xs text-gray-500 uppercase tracking-wide">Set a PIN for details</label>
            <input
              type="password"
              inputMode="numeric"
              maxLength={6}
              placeholder="4-6 digit PIN"
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              className="w-full mt-2 px-4 py-3 bg-[#0d0d1a] border border-[#2a2a4a] rounded-xl text-white text-center text-xl tracking-[0.3em] outline-none focus:border-indigo-500"
              autoFocus
            />
            {error && <p className="text-red-400 text-sm mt-2">{error}</p>}
            <button
              onClick={handleCreate}
              disabled={loading}
              className="w-full mt-4 py-3 rounded-xl bg-gradient-to-r from-indigo-500 to-purple-600 text-white font-semibold disabled:opacity-50"
            >
              {loading ? "Generating..." : "Generate Share Link"}
            </button>
          </>
        ) : (
          <>
            <div className="flex items-center gap-2 mt-2 p-3 bg-[#0d0d1a] rounded-xl border border-[#2a2a4a]">
              <input
                readOnly
                value={shareUrl}
                className="flex-1 bg-transparent text-white text-sm outline-none truncate"
              />
              <button
                onClick={handleCopy}
                className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-medium hover:bg-indigo-500 transition-colors whitespace-nowrap"
              >
                {copied ? "Copied!" : "Copy"}
              </button>
            </div>
            <p className="text-xs text-gray-500 mt-3 text-center">
              Link expires in 30 days. Share the PIN separately.
            </p>
          </>
        )}

        <button
          onClick={onClose}
          className="w-full mt-4 py-2 text-gray-500 text-sm hover:text-gray-300 transition-colors"
        >
          Close
        </button>
      </div>
    </div>
  );
}
