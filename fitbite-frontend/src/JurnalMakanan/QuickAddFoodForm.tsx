import type { FormEvent } from "react";
import { CheckCircle2, ChevronDown, Loader2, Plus, Zap } from "lucide-react";

export type QuickAddMealOption = {
  value: string;
  label: string;
};

export const QUICK_ADD_MEAL_OPTIONS: QuickAddMealOption[] = [
  { value: "Sarapan", label: "Sarapan" },
  { value: "Makan siang", label: "Makan Siang" },
  { value: "Makan malam", label: "Makan Malam" },
  { value: "Camilan", label: "Camilan / Snack" },
];

type QuickAddFieldProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  type?: string;
  min?: string | number;
  step?: string | number;
  unit?: string;
  required?: boolean;
  testId?: string;
  ariaLabel?: string;
};

function QuickAddField({
  label,
  value,
  onChange,
  placeholder,
  type = "text",
  min,
  step,
  unit,
  required = false,
  testId,
  ariaLabel,
}: QuickAddFieldProps) {
  return (
    <label className="flex min-w-0 flex-1 flex-col items-start gap-1.5">
      <span className="[font-family:'Inter-SemiBold',Helvetica] font-semibold text-xs leading-[18px] text-[#203d32]">
        {label}
      </span>
      <span className="flex min-h-[44px] w-full items-center gap-2 rounded-[10px] border border-solid border-[#e1e7df] bg-white px-3 py-2 focus-within:border-[#167653] transition-colors">
        <input
          type={type}
          min={min}
          step={step}
          value={value}
          required={required}
          placeholder={placeholder}
          data-testid={testId}
          aria-label={ariaLabel || label}
          onChange={(event) => onChange(event.target.value)}
          className="min-w-0 flex-1 bg-transparent [font-family:'Inter-Regular',Helvetica] font-normal text-sm leading-[21px] text-[#203d32] outline-none placeholder:text-[#a0aba4]"
        />
        {unit && (
          <span className="whitespace-nowrap [font-family:'Inter-Regular',Helvetica] font-normal text-xs leading-[18px] text-[#728078]">
            {unit}
          </span>
        )}
      </span>
    </label>
  );
}

export type QuickAddFoodFormProps = {
  variant?: "tab" | "card";
  name: string;
  onNameChange: (value: string) => void;
  portion: string;
  onPortionChange: (value: string) => void;
  calories: string;
  onCaloriesChange: (value: string) => void;
  mealType: string;
  onMealTypeChange: (value: string) => void;
  protein: string;
  onProteinChange: (value: string) => void;
  carb: string;
  onCarbChange: (value: string) => void;
  fat: string;
  onFatChange: (value: string) => void;
  errorMessage: string;
  successMessage?: string;
  savingLoading: boolean;
  onSubmit: () => void | Promise<void>;
};

/**
 * Form Quick Add / New Food Entry (FIT-145) berisi input nama makanan,
 * kalori, makro opsional (protein, karbohidrat, lemak), porsi opsional,
 * dan dropdown Meal Type untuk pencatatan makanan cepat ke food_log.
 */
export function QuickAddFoodForm({
  variant = "tab",
  name,
  onNameChange,
  portion,
  onPortionChange,
  calories,
  onCaloriesChange,
  mealType,
  onMealTypeChange,
  protein,
  onProteinChange,
  carb,
  onCarbChange,
  fat,
  onFatChange,
  errorMessage,
  successMessage,
  savingLoading,
  onSubmit,
}: QuickAddFoodFormProps) {
  const isTab = variant === "tab";
  const prefix = isTab ? "quick-add" : "quick-add-card";

  const handleFormSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    void onSubmit();
  };

  return (
    <form
      noValidate
      data-testid={isTab ? "form-quick-add" : "form-quick-add-card"}
      onSubmit={handleFormSubmit}
      className="flex w-full flex-col items-start gap-3.5"
    >
      {isTab ? (
        <div className="flex w-full items-start justify-between gap-2 rounded-[12px] border border-[#dcebb2] bg-[#f4f8f1] p-3.5">
          <div className="flex items-start gap-2.5">
            <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-[#eaf3e9] text-[#167653]">
              <Zap className="h-4 w-4" />
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="[font-family:'Inter-SemiBold',Helvetica] font-semibold text-[13px] leading-[19.5px] text-[#203d32]">
                Quick Add / New Food Entry
              </span>
              <p className="[font-family:'Inter-Regular',Helvetica] font-normal text-[11px] leading-[16.5px] text-[#728078]">
                Catat makanan baru secara cepat dengan nama makanan, kalori,
                makro opsional, dan pilihan Meal Type.
              </p>
            </div>
          </div>
        </div>
      ) : (
        <div className="flex w-full items-center justify-between gap-2">
          <h3 className="[font-family:'Inter-Bold',Helvetica] font-bold text-sm leading-[21px] text-[#203d32]">
            Quick Add / New Food Entry
          </h3>
          <span className="rounded-full bg-[#f0f3ec] px-2.5 py-0.5 [font-family:'Inter-SemiBold',Helvetica] font-semibold text-[10px] text-[#167653]">
            Entry cepat
          </span>
        </div>
      )}

      <div className="flex w-full flex-col gap-3">
        <QuickAddField
          label="Nama makanan *"
          value={name}
          onChange={onNameChange}
          required
          testId={`input-${prefix}-nama`}
          placeholder={
            isTab
              ? "cth. Jus alpukat, Pisang goreng, Kopi latte"
              : "cth. Jus jambu tanpa gula"
          }
        />

        <div className="grid w-full grid-cols-1 sm:grid-cols-2 gap-3">
          <label className="flex min-w-0 flex-col items-start gap-1.5">
            <span className="[font-family:'Inter-SemiBold',Helvetica] font-semibold text-xs leading-[18px] text-[#203d32]">
              Meal Type / Waktu makan *
            </span>
            <span className="relative flex min-h-[44px] w-full items-center rounded-[10px] border border-solid border-[#e1e7df] bg-white px-3 focus-within:border-[#167653] transition-colors">
              <select
                value={mealType}
                onChange={(event) => onMealTypeChange(event.target.value)}
                data-testid={`select-${prefix}-meal-type`}
                aria-label={isTab ? "Meal Type" : "Meal Type (Quick Add)"}
                className="w-full appearance-none bg-transparent pr-6 [font-family:'Inter-SemiBold',Helvetica] font-semibold text-sm leading-[21px] text-[#203d32] outline-none cursor-pointer"
              >
                {QUICK_ADD_MEAL_OPTIONS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
              <ChevronDown className="pointer-events-none absolute right-3 h-4 w-4 text-[#728078]" />
            </span>
          </label>

          <QuickAddField
            label="Kalori *"
            value={calories}
            onChange={onCaloriesChange}
            type="number"
            min="0"
            step="any"
            unit="kkal"
            required
            testId={`input-${prefix}-kalori`}
            placeholder={isTab ? "150" : "90"}
          />
        </div>

        {isTab && (
          <QuickAddField
            label="Porsi / Takaran (opsional)"
            value={portion}
            onChange={onPortionChange}
            testId={`input-${prefix}-porsi`}
            placeholder="cth. 1 gelas, 1 porsi, 150 g"
          />
        )}

        <div className="flex w-full flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <span className="[font-family:'Inter-SemiBold',Helvetica] font-semibold text-xs leading-[18px] text-[#203d32]">
              Makronutrien (opsional)
            </span>
            <span className="[font-family:'Inter-Regular',Helvetica] font-normal text-[10px] text-[#728078]">
              Kosongkan jika hanya mencatat kalori
            </span>
          </div>
          <div className="grid w-full grid-cols-3 gap-2.5">
            <QuickAddField
              label="Protein"
              value={protein}
              onChange={onProteinChange}
              type="number"
              min="0"
              step="any"
              unit="g"
              testId={`input-${prefix}-protein`}
              ariaLabel="Protein (opsional)"
              placeholder="0"
            />
            <QuickAddField
              label="Karbo"
              value={carb}
              onChange={onCarbChange}
              type="number"
              min="0"
              step="any"
              unit="g"
              testId={`input-${prefix}-karbo`}
              ariaLabel="Karbohidrat (opsional)"
              placeholder="0"
            />
            <QuickAddField
              label="Lemak"
              value={fat}
              onChange={onFatChange}
              type="number"
              min="0"
              step="any"
              unit="g"
              testId={`input-${prefix}-lemak`}
              ariaLabel="Lemak (opsional)"
              placeholder="0"
            />
          </div>
        </div>
      </div>

      {errorMessage && (
        <p
          role="alert"
          data-testid={`error-${prefix}`}
          className="text-xs text-red-600 font-medium"
        >
          {errorMessage}
        </p>
      )}

      {successMessage && (
        <div
          role="status"
          aria-live="polite"
          data-testid={`success-${prefix}`}
          className="flex w-full items-center gap-2 rounded-[10px] border border-[#cce1d8] bg-[#eaf3e9] px-3 py-2 text-xs font-semibold text-[#167653]"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-[#167653]" />
          <span>{successMessage}</span>
        </div>
      )}

      <button
        type="submit"
        disabled={savingLoading}
        data-testid={`btn-submit-${prefix}`}
        className={
          isTab
            ? "flex min-h-11 w-full items-center justify-center gap-2 rounded-[10px] bg-[#167653] px-[18px] py-[11px] [font-family:'Inter-SemiBold',Helvetica] font-semibold text-sm leading-[21px] text-white transition-colors hover:bg-[#125f43] disabled:opacity-60 cursor-pointer"
            : "flex min-h-11 w-full items-center justify-center gap-2 rounded-[10px] border border-solid border-[#167653] bg-white px-[18px] py-[11px] [font-family:'Inter-SemiBold',Helvetica] font-semibold text-sm text-[#167653] transition-colors hover:bg-[#eaf3e9] disabled:opacity-60 cursor-pointer"
        }
      >
        {savingLoading ? (
          <>
            <Loader2 className="h-[17px] w-[17px] animate-spin" />
            <span>Menyimpan...</span>
          </>
        ) : (
          <>
            <Plus className="h-[17px] w-[17px]" />
            <span>
              {isTab ? `Tambah ke ${mealType}` : `Catat manual ke ${mealType}`}
            </span>
          </>
        )}
      </button>
    </form>
  );
}
