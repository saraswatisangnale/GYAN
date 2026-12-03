// Mirrors backend/app/schemas.py. Keep in sync when contracts change.

export interface User {
  id: string;
  email: string;
  created_at: string;
}

export interface Project {
  id: string;
  name: string;
  created_at: string;
}

export interface Conversation {
  id: string;
  project_id: string;
  title: string;
  created_at: string;
  updated_at: string;
}

export type MessageStatus = "complete" | "streaming" | "cancelled" | "error";

export interface Message {
  id: string;
  seq: number;
  role: "user" | "assistant";
  content: string;
  status: MessageStatus;
  provider?: string | null;
  model?: string | null;
  stop_reason?: string | null;
  error_code?: string | null;
  error_message?: string | null;
  input_tokens?: number | null;
  output_tokens?: number | null;
  created_at: string;
  completed_at?: string | null;
  edited_at?: string | null;
}

export interface ConversationDetail extends Conversation {
  messages: Message[];
}

export interface SearchHit {
  conversation_id: string;
  conversation_title: string;
  message_id: string | null;
  snippet: string;
  updated_at: string;
}

export interface Meta {
  provider: string;
  model: string;
  is_language_model: boolean;
  provider_note: string;
  max_message_chars: number;
  phase: string;
}

/** Server-sent events emitted by the streaming endpoints. */
export type StreamEvent =
  | { event: "user_message"; data: { message: Message } }
  | {
      event: "assistant_started";
      data: {
        message_id: string;
        provider: string;
        model: string;
        is_language_model: boolean;
        history_truncated: boolean;
      };
    }
  | { event: "delta"; data: { text: string } }
  | { event: "done"; data: { message: Message; served_by_fallback?: boolean } }
  | { event: "error"; data: { code: string; message: string; message_id?: string } };
