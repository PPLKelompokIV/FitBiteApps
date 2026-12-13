import { useState, type ReactElement } from "react";
import { Calendar, ChevronDown } from "lucide-react";
import { formatWibDate, isValidDateKey, shiftDateKey } from "../utils/date";

interface DateNavigatorProps {
  date: string;
  today: string;
  onChange: (date: string) => void;
}

export const DateNavigator = ({
  date,
  today,
  onChange,
}: DateNavigatorProps): ReactElement => {
  const [isOpen, setIsOpen] = useState(false);

  const selectDate = (nextDate: string) => {
    if (!isValidDateKey(nextDate) || nextDate > today) return;
    if (nextDate === date) {
      setIsOpen(false);
      return;
    }
    onChange(nextDate);
    setIsOpen(false);
  };

  return (
    <div className="relative inline-flex items-center gap-1.5">
      <button
        type="button"
        aria-label="Hari sebelumnya"
        onClick={() => selectDate(shiftDateKey(date, -1))}
        className="flex h-11 w-9 items-center justify-center rounded-[10px] border border-[#e1e7df] bg-white text-lg text-[#203d32] transition-colors hover:bg-[#eaf3e9] hover:text-[#167653]"
      >
        ‹
      </button>
      <button
        type="button"
        aria-label="Pilih tanggal"
        aria-expanded={isOpen}
        onClick={() => setIsOpen((open) => !open)}
        className="flex min-h-11 items-center gap-2 rounded-[10px] border border-[#167653]/40 bg-white px-4 py-[11px] text-sm font-semibold text-[#167653] shadow-sm hover:bg-[#eaf3e9]"
      >
        <Calendar className="h-[17px] w-[17px]" />
        <span>
          {formatWibDate(date, {
            day: "numeric",
            month: "short",
            year: "numeric",
          })}
        </span>
        <ChevronDown className="h-4 w-4 text-[#728078]" />
      </button>
      <button
        type="button"
        aria-label="Hari berikutnya"
        disabled={date >= today}
        onClick={() => selectDate(shiftDateKey(date, 1))}
        className="flex h-11 w-9 items-center justify-center rounded-[10px] border border-[#e1e7df] bg-white text-lg text-[#203d32] transition-colors hover:bg-[#eaf3e9] hover:text-[#167653] disabled:cursor-not-allowed disabled:opacity-40"
      >
        ›
      </button>
      {isOpen && (
        <div className="absolute right-0 top-[52px] z-40 flex w-[260px] flex-col gap-2 rounded-[14px] border border-[#e1e7df] bg-white p-3.5 shadow-lg">
          <label className="flex flex-col gap-1 text-[11px] font-semibold text-[#728078]">
            Pilih tanggal
            <input
              type="date"
              value={date}
              max={today}
              onChange={(event) => selectDate(event.target.value)}
              className="rounded-lg border border-[#e1e7df] bg-[#f8faf6] px-2.5 py-1.5 text-xs font-medium text-[#203d32] outline-none focus:border-[#167653]"
            />
          </label>
          <button
            type="button"
            onClick={() => selectDate(today)}
            className="rounded-lg bg-[#f8faf6] px-3 py-2 text-left text-xs text-[#203d32] hover:bg-[#eaf3e9]"
          >
            Hari ini • {today}
          </button>
        </div>
      )}
    </div>
  );
};
