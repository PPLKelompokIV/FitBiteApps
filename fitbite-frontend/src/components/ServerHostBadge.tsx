import { useEffect, useState } from "react";

type ServerInfo = {
  server_label: string;
  hostname: string;
  private_ip: string;
};

/**
 * Menampilkan identitas server backend yang melayani permintaan saat ini
 * untuk memverifikasi distribusi trafik Application Load Balancer (Round Robin).
 */
export function ServerHostBadge() {
  const [info, setInfo] = useState<ServerInfo | null>(null);

  useEffect(() => {
    let active = true;
    fetch("/api/server-info", { cache: "no-store" })
      .then((res) => (res.ok ? res.json() : null))
      .then((data: ServerInfo | null) => {
        if (active && data?.hostname) {
          setInfo(data);
        }
      })
      .catch(() => {
        // Abaikan senyap jika endpoint info server belum tersedia
      });
    return () => {
      active = false;
    };
  }, []);

  if (!info) return null;

  const displayName =
    info.server_label && info.server_label !== info.hostname
      ? `${info.server_label} (${info.hostname})`
      : info.hostname;

  return (
    <div
      data-testid="server-host-badge"
      className="fixed bottom-3 right-3 z-[60] flex items-center gap-2 rounded-full border border-emerald-200 bg-white/95 px-3 py-1.5 text-[11px] font-medium text-slate-700 shadow-sm backdrop-blur"
    >
      <span className="h-2 w-2 rounded-full bg-emerald-500" aria-hidden="true" />
      <span>
        Dilayani oleh Server:{" "}
        <strong className="font-semibold text-emerald-800">{displayName}</strong>
        {info.private_ip && info.private_ip !== "unknown"
          ? ` • ${info.private_ip}`
          : ""}
      </span>
    </div>
  );
}
