export function formatMoney(
  value: number | null | undefined,
  currency = 'INR',
): string {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return '—';
  }
  const symbol = currency === 'INR' ? '₹' : `${currency} `;
  return (
    symbol +
    Number(value).toLocaleString('en-IN', {
      minimumFractionDigits: Number.isInteger(value) ? 0 : 2,
      maximumFractionDigits: 2,
    })
  );
}

export function formatCount(value: number | null | undefined): string {
  if (value === null || value === undefined) return '—';
  return Number(value).toLocaleString('en-IN');
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return 'Not listed';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString('en-IN', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function parseBudgetLimit(budgetLabel: string): number {
  if (budgetLabel.includes('Under')) return 1000;
  if (budgetLabel.includes('1,000')) return 3000;
  if (budgetLabel.includes('3,000')) return 5000;
  if (budgetLabel.includes('5,000')) return 10000;
  if (budgetLabel.includes('10,000')) return 25000;
  return 30000;
}
