import { useCallback, useEffect, useRef, useState } from "react";
import type { Dispatch, ReactElement, SetStateAction } from "react";
import { useNavigate } from "react-router-dom";
import {
  Bell,
  BellOff,
  CheckCircle2,
  ClipboardCheck,
  GlassWater,
  RotateCcw,
  Trash2,
  Utensils,
  Volume2,
  VolumeX,
} from "lucide-react";
import { getAuthUser, getAuthUserInitials, getAuthUserName, getNumericUserId } from "../utils/auth";

const API_BASE_URL = "http://127.0.0.1:8000";

export type MemberNotification = {
  id_notification: number;
  id_user: number;
  kategori: string;
  judul: string;
  pesan: string;
  waktu_kirim: string;
  tautan_tujuan: string;
  sudah_dibaca: boolean;
};

export type MemberNotificationController = {
  notifications: MemberNotification[];
  setNotifications: Dispatch<SetStateAction<MemberNotification[]>>;
  unreadCount: number;
  isBellDropdownOpen: boolean;
  setIsBellDropdownOpen: Dispatch<SetStateAction<boolean>>;
  fetchNotifications: (autoSeed?: boolean) => Promise<void>;
  handleNotificationClick: (item: MemberNotification) => Promise<void>;
  handleMarkAllAsRead: () => Promise<void>;
  handleClearNotifications: () => Promise<void>;
  handleResetNotifications: () => Promise<void>;
};

export const useMemberNotifications = (
  enabled = true,
  onSyncResult?: (success: boolean) => void,
): MemberNotificationController => {
  const navigate = useNavigate();
  const numericUserId = getNumericUserId(getAuthUser());
  const onSyncResultRef = useRef(onSyncResult);
  onSyncResultRef.current = onSyncResult;
  const [notifications, setNotifications] = useState<MemberNotification[]>([]);
  const [isBellDropdownOpen, setIsBellDropdownOpen] = useState(false);
  const unreadCount = notifications.filter((item) => !item.sudah_dibaca).length;

  const fetchNotifications = useCallback(
    async (autoSeed = false): Promise<void> => {
      try {
        const response = await fetch(
          `${API_BASE_URL}/api/notifications/${numericUserId}?auto_seed=${autoSeed}`,
        );
        if (!response.ok) {
          throw new Error(`Gagal memuat notifikasi (${response.status}).`);
        }
        const result = await response.json();
        if (Array.isArray(result.data)) setNotifications(result.data);
        onSyncResultRef.current?.(true);
      } catch (error) {
        onSyncResultRef.current?.(false);
        console.warn("Gagal memuat notifikasi:", error);
      }
    },
    [numericUserId],
  );

  useEffect(() => {
    if (enabled) void fetchNotifications(false);
  }, [enabled, fetchNotifications]);

  const handleNotificationClick = useCallback(
    async (item: MemberNotification): Promise<void> => {
      setNotifications((current) =>
        current.map((notification) =>
          notification.id_notification === item.id_notification
            ? { ...notification, sudah_dibaca: true }
            : notification,
        ),
      );
      try {
        const response = await fetch(
          `${API_BASE_URL}/api/notifications/${item.id_notification}/read`,
          { method: "PATCH" },
        );
        if (!response.ok) {
          throw new Error(`Gagal menandai notifikasi (${response.status}).`);
        }
      } catch (error) {
        console.warn("Gagal memperbarui status baca notifikasi:", error);
      }
      setIsBellDropdownOpen(false);
      if (item.tautan_tujuan) navigate(item.tautan_tujuan);
    },
    [navigate],
  );

  const handleMarkAllAsRead = useCallback(async (): Promise<void> => {
    setNotifications((current) =>
      current.map((item) => ({ ...item, sudah_dibaca: true })),
    );
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/notifications/user/${numericUserId}/read-all`,
        { method: "PATCH" },
      );
      if (!response.ok) {
        throw new Error(`Gagal menandai notifikasi (${response.status}).`);
      }
    } catch (error) {
      console.warn("Gagal menandai semua notifikasi telah dibaca:", error);
    }
  }, [numericUserId]);

  const handleClearNotifications = useCallback(async (): Promise<void> => {
    setNotifications([]);
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/notifications/user/${numericUserId}/clear`,
        { method: "DELETE" },
      );
      if (!response.ok) {
        throw new Error(`Gagal menghapus notifikasi (${response.status}).`);
      }
    } catch (error) {
      console.warn("Gagal menghapus notifikasi:", error);
    }
  }, [numericUserId]);

  const handleResetNotifications = useCallback(async (): Promise<void> => {
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/notifications/user/${numericUserId}/reset`,
        { method: "POST" },
      );
      if (!response.ok) {
        throw new Error(`Gagal mereset notifikasi (${response.status}).`);
      }
      const result = await response.json();
      setNotifications(Array.isArray(result.data) ? result.data : []);
    } catch (error) {
      console.warn("Gagal mereset notifikasi:", error);
      setNotifications([]);
    }
  }, [numericUserId]);

  return {
    notifications,
    setNotifications,
    unreadCount,
    isBellDropdownOpen,
    setIsBellDropdownOpen,
    fetchNotifications,
    handleNotificationClick,
    handleMarkAllAsRead,
    handleClearNotifications,
    handleResetNotifications,
  };
};

type MemberHeaderActionsProps = {
  notificationController?: MemberNotificationController;
  soundEnabled?: boolean;
  onToggleSound?: () => void;
  onTestSound?: () => void;
  onMarkAllAsRead?: () => void | Promise<void>;
  onResetNotifications?: () => void | Promise<void>;
  className?: string;
};

const notificationIcon = (category: string): ReactElement => {
  switch (category) {
    case "minum_air":
      return <GlassWater className="h-[18px] w-[18px]" />;
    case "body_check":
      return <CheckCircle2 className="h-[18px] w-[18px]" />;
    case "evaluasi_malam":
      return <ClipboardCheck className="h-[18px] w-[18px]" />;
    default:
      return <Utensils className="h-[18px] w-[18px]" />;
  }
};

export const MemberHeaderActions = ({
  notificationController,
  soundEnabled,
  onToggleSound,
  onTestSound,
  onMarkAllAsRead,
  onResetNotifications,
  className = "",
}: MemberHeaderActionsProps): ReactElement => {
  const navigate = useNavigate();
  const internalNotifications = useMemberNotifications(!notificationController);
  const actions = notificationController ?? internalNotifications;
  const dropdownRef = useRef<HTMLDivElement | null>(null);
  const authUser = getAuthUser();
  const initials = getAuthUserInitials(authUser);
  const userName = getAuthUserName(authUser);

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent): void => {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target as Node)
      ) {
        actions.setIsBellDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [actions.setIsBellDropdownOpen]);

  const markAllAsRead = onMarkAllAsRead ?? actions.handleMarkAllAsRead;
  const resetNotifications = onResetNotifications ?? actions.handleResetNotifications;

  return (
    <div className={`inline-flex items-center gap-4 ${className}`}>
      <div ref={dropdownRef} className="relative">
        <button
          type="button"
          aria-label="Notifikasi"
          aria-expanded={actions.isBellDropdownOpen}
          onClick={() =>
            actions.setIsBellDropdownOpen((current) => !current)
          }
          className="relative flex h-9 w-9 cursor-pointer items-center justify-center rounded-full transition-colors hover:bg-[#e8ece3]"
        >
          <Bell className="h-[18px] w-[18px] text-[#203d32]" />
          {actions.unreadCount > 0 && (
            <span
              data-testid="notification-badge"
              className="absolute -right-0.5 -top-0.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-[#167653] px-1 text-[10px] font-bold leading-none text-white ring-2 ring-white"
            >
              {actions.unreadCount}
            </span>
          )}
        </button>

        {actions.isBellDropdownOpen && (
          <div
            role="region"
            aria-label="Dropdown daftar notifikasi"
            className="absolute right-0 top-[46px] z-50 flex w-[min(380px,calc(100vw-2rem))] flex-col gap-3 rounded-[16px] border border-[#e1e7df] bg-white p-4 shadow-[0_12px_32px_rgba(32,61,50,0.14)]"
          >
            <div className="flex items-center justify-between border-b border-[#edf1eb] pb-2.5">
              <div className="flex items-center gap-2">
                <h3 className="text-sm font-bold text-[#203d32]">Notifikasi</h3>
                <span className="rounded-full bg-[#eaf3e9] px-2 py-0.5 text-[10px] font-semibold text-[#167653]">
                  {actions.unreadCount} belum dibaca
                </span>
              </div>
              <div className="flex items-center gap-2">
                {onToggleSound && (
                  <button
                    type="button"
                    onClick={onToggleSound}
                    title={
                      soundEnabled
                        ? "Suara notifikasi aktif (klik untuk bisukan)"
                        : "Suara notifikasi dibisukan (klik untuk aktifkan)"
                    }
                    className="cursor-pointer rounded-md p-1 text-[#167653] transition-colors hover:bg-[#eaf3e9]"
                  >
                    {soundEnabled ? (
                      <Volume2 className="h-3.5 w-3.5" />
                    ) : (
                      <VolumeX className="h-3.5 w-3.5 text-[#728078]" />
                    )}
                  </button>
                )}
                {actions.unreadCount > 0 && (
                  <button
                    type="button"
                    onClick={() => void markAllAsRead()}
                    className="cursor-pointer text-[11px] font-semibold text-[#167653] hover:underline"
                  >
                    Tandai Semua Telah Dibaca
                  </button>
                )}
              </div>
            </div>

            {actions.notifications.length === 0 ? (
              <div className="flex flex-col items-center justify-center gap-2 py-6 text-center">
                <BellOff className="h-6 w-6 text-[#728078]" />
                <p className="text-xs font-semibold text-[#203d32]">
                  Daftar notifikasi masih kosong
                </p>
                <p className="text-[11px] text-[#728078]">
                  Belum ada riwayat pemberitahuan untuk saat ini.
                </p>
                <button
                  type="button"
                  onClick={() => void resetNotifications()}
                  className="mt-1 inline-flex cursor-pointer items-center gap-1 rounded-lg bg-[#eaf3e9] px-3 py-1.5 text-[11px] font-semibold text-[#167653] transition-colors hover:bg-[#dcebb2]"
                >
                  <RotateCcw className="h-3 w-3" />
                  <span>Muat ulang contoh</span>
                </button>
              </div>
            ) : (
              <div className="flex max-h-[320px] flex-col gap-2 overflow-y-auto pr-0.5">
                {actions.notifications.map((notification) => (
                  <button
                    key={notification.id_notification}
                    type="button"
                    onClick={() => void actions.handleNotificationClick(notification)}
                    className={`flex w-full cursor-pointer items-start gap-3 rounded-xl p-3 text-left transition-colors ${
                      !notification.sudah_dibaca
                        ? "bg-[#eaf3e9] hover:bg-[#dfeee0]"
                        : "bg-white hover:bg-[#f6f7f2]"
                    }`}
                  >
                    <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-white text-[#167653] shadow-2xs">
                      {notificationIcon(notification.kategori)}
                    </div>
                    <div className="min-w-0 flex-1">
                      <p className="text-xs font-semibold text-[#203d32]">
                        {notification.judul}
                      </p>
                      <p className="mt-0.5 text-[11px] leading-[15px] text-[#5c6b62]">
                        {notification.pesan}
                      </p>
                      <p className="mt-1 text-[10px] text-[#728078]">
                        {notification.waktu_kirim}
                      </p>
                    </div>
                    {!notification.sudah_dibaca && (
                      <span
                        aria-label="Belum dibaca"
                        className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-[#167653]"
                      />
                    )}
                  </button>
                ))}
              </div>
            )}

            <div className="flex items-center justify-between gap-2 border-t border-[#edf1eb] pt-2 text-[10px] text-[#728078]">
              <span className="truncate">Klik item ke halaman log</span>
              <div className="flex shrink-0 items-center gap-2.5 whitespace-nowrap">
                {onTestSound && (
                  <button
                    type="button"
                    onClick={onTestSound}
                    className="inline-flex cursor-pointer items-center gap-1 font-medium text-[#167653] hover:underline"
                  >
                    <Volume2 className="h-3 w-3" />
                    <span>Tes suara</span>
                  </button>
                )}
                {actions.notifications.length > 0 && (
                  <button
                    type="button"
                    onClick={() => void actions.handleClearNotifications()}
                    className="inline-flex cursor-pointer items-center gap-1 text-[#b15348] hover:underline"
                  >
                    <Trash2 className="h-3 w-3" />
                    <span>Kosongkan</span>
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => void resetNotifications()}
                  className="inline-flex cursor-pointer items-center gap-1 text-[#167653] hover:underline"
                >
                  <RotateCcw className="h-3 w-3" />
                  <span>Reset</span>
                </button>
              </div>
            </div>
          </div>
        )}
      </div>

      <button
        type="button"
        onClick={() => {
          actions.setIsBellDropdownOpen(false);
          navigate("/profil-pengingat");
        }}
        aria-label={`Profil ${userName}`}
        className="flex h-8 w-8 cursor-pointer items-center justify-center rounded-full bg-[#dcebb2] text-[11px] font-bold text-[#203d32]"
      >
        {initials}
      </button>
    </div>
  );
};
