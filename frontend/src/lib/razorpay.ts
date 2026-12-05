import type { CheckoutResponse } from "@/lib/types"

interface RazorpaySuccess {
  razorpay_order_id: string
  razorpay_payment_id: string
  razorpay_signature: string
}

interface RazorpayOptions {
  key: string
  amount: number
  currency: string
  name: string
  description: string
  order_id: string
  prefill: Record<string, string>
  handler: (response: RazorpaySuccess) => void
  modal: { ondismiss: () => void }
  theme: { color: string }
}

interface RazorpayInstance {
  open: () => void
}

declare global {
  interface Window {
    Razorpay?: new (options: RazorpayOptions) => RazorpayInstance
  }
}

const SCRIPT_ID = "razorpay-checkout-script"

export function loadRazorpayScript(): Promise<void> {
  if (window.Razorpay) return Promise.resolve()
  return new Promise((resolve, reject) => {
    const existing = document.getElementById(SCRIPT_ID) as HTMLScriptElement | null
    if (existing) {
      existing.addEventListener("load", () => resolve(), { once: true })
      existing.addEventListener("error", () => reject(new Error("Unable to load Razorpay checkout")), { once: true })
      return
    }
    const script = document.createElement("script")
    script.id = SCRIPT_ID
    script.src = "https://checkout.razorpay.com/v1/checkout.js"
    script.async = true
    script.onload = () => resolve()
    script.onerror = () => reject(new Error("Unable to load Razorpay checkout"))
    document.body.appendChild(script)
  })
}

export async function openRazorpayCheckout(
  checkout: CheckoutResponse,
  onSuccess: (response: RazorpaySuccess) => void | Promise<void>,
  onDismiss?: () => void,
): Promise<void> {
  await loadRazorpayScript()
  if (!window.Razorpay) throw new Error("Razorpay checkout is unavailable")
  const instance = new window.Razorpay({
    key: checkout.key_id,
    amount: Math.round(checkout.amount * 100),
    currency: checkout.currency,
    name: checkout.name,
    description: checkout.description,
    order_id: checkout.order_id,
    prefill: checkout.prefill,
    handler: (response) => {
      void onSuccess(response)
    },
    modal: { ondismiss: () => onDismiss?.() },
    theme: { color: "#087653" },
  })
  instance.open()
}
