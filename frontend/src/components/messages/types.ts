import type { ChatOrder } from "@/components/orders/types";

export type ConversationRow = {
  id: number;
  subject: string;
  listing: { public_reference: string; title: string; price: string | null; currency: string; status: string } | null;
  role: "buyer" | "seller";
  other_party: { id: number; name: string; business_id?: number };
  unread: boolean;
  archived: boolean;
  last_message: { body: string; mine: boolean; created_at: string } | null;
  last_message_at: string | null;
  created_at: string;
};

export type ChatMessage = { id: number; body: string; images: string[]; sender_name: string; mine: boolean; created_at: string; order?: ChatOrder | null };
export type Conversation = ConversationRow & { messages: ChatMessage[] };
