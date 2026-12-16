export function formatCalories(calories: number): string {
  return calories.toLocaleString("id-ID", { maximumFractionDigits: 1 });
}
