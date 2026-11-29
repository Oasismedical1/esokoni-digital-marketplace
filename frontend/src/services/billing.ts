import { api } from "./api";

/**
 * Packages, promotions and payments. Paid services are switched on by Django only after it has
 * verified the payment with Pesapal/Flutterwave - never because the browser came back from checkout.
 */
export const billingService = {
  plans: () => api.get<unknown[]>("billing/plans/"),
  promotionTypes: () => api.get<unknown[]>("billing/promotion-types/"),
  subscription: () => api.get<unknown>("billing/subscription/"),
  subscribe: (plan: string, business?: number) => api.post<{ number: string }>("billing/subscribe/", { plan, business }),
  invoices: () => api.get<unknown>("billing/invoices/"),
  invoice: (number: string) => api.get<unknown>(`billing/invoices/${number}/`),
  paymentMethods: () => api.get<unknown>("billing/payment-methods/"),
  pay: (number: string, method?: string) => api.post<{ redirect_url?: string }>(`billing/invoices/${number}/pay/`, { method }),
  check: (number: string) => api.post<{ status: string }>(`billing/invoices/${number}/check/`),
};
