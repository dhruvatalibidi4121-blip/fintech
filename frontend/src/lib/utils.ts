import { clsx, type ClassValue } from "clsx"
import { twMerge } from "tailwind-merge"

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}

export function inr(value: number | null | undefined, compact = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—"
  if (compact && Math.abs(value) >= 10000000) return `₹${(value / 10000000).toFixed(2)} Cr`
  if (compact && Math.abs(value) >= 100000) return `₹${(value / 100000).toFixed(2)} L`
  if (compact && Math.abs(value) >= 1000) return `₹${(value / 1000).toFixed(1)} K`
  return `₹${Math.round(value).toLocaleString("en-IN")}`
}

export function num(value: number | null | undefined): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "—"
  return Math.round(value).toLocaleString("en-IN")
}

export function pct(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—"
  return `${value.toFixed(1)}%`
}

export function formatDate(iso: string | null | undefined): string {
  if (!iso) return "—"
  try {
    return new Date(iso).toLocaleDateString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
    })
  } catch {
    return iso
  }
}

export function initials(name: string | null | undefined): string {
  if (!name) return "GS"
  return name
    .split(" ")
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase() ?? "")
    .join("")
}

export function titleCase(s: string): string {
  return s
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase())
}

export function clamp(n: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, n))
}

export function scoreColor(score: number): string {
  if (score >= 70) return "text-forest-600"
  if (score >= 45) return "text-gold-soft"
  return "text-[#C0392B]"
}
