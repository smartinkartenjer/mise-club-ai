export type Format = "heat" | "kit";
export type Plan = "solo" | "two" | "family";

export type Recipe = {
  id: number;
  slug: string;
  name: string;
  description: string;
  cuisine: string;
  protein: string;
  minutes: number;
  spice: number;
  premium: boolean;
  allergens: string[];
  tags: string[];
  image: string;
  price_per_serve: Record<Format, number>;
  dinner_price: Record<Format, number>;
};

export type MenuRecipe = Recipe & {
  slot: "meat" | "fish" | "veg" | "family";
  slot_label: string;
  is_new: boolean;
  blocked_reason: string | null;
};

export type DinnerStatus =
  | "upcoming"
  | "chosen"
  | "skipped"
  | "held"
  | "locked"
  | "packed"
  | "out_for_delivery"
  | "delivered";

export type Dinner = {
  id: number;
  order_number: string;
  date: string;
  state: string;
  status: DinnerStatus;
  status_label: string;
  skip_reason: "member" | "paused" | null;
  extra: boolean;
  chef_choice: boolean;
  editable: boolean;
  format: Format;
  format_label: string;
  plan: Plan;
  serves: number;
  recipe: Recipe | null;
  price_cents: number | null;
  cutoff: string;
};

export type Member = {
  id: number;
  first_name: string;
  last_name: string;
  email: string;
  initial: string;
  plan: Plan;
  serves: number;
  default_format: Format;
  delivery_days: number[];
  address_line: string;
  suburb: string;
  postcode: string;
  zone: string;
  leave_at: string;
  allergens: string[];
  diet: "none" | "vegetarian";
  status: "active" | "paused" | "cancelled";
  paused_until: string | null;
};

export type Session = {
  member: Member | null;
  now: string;
  clock_presets: { value: string; label: string }[];
};

export type Reference = {
  allergens: Record<string, string>;
  zones: Record<string, { suburb: string; postcode: string }[]>;
  plans: Record<Plan, { name: string; serves: number }>;
  formats: Record<Format, { name: string; price_per_serve: number }>;
  premium_extra: number;
  min_nights: number;
  weekdays: string[];
  slots: Record<string, string>;
  filters: Record<string, string>;
  contact_topics: Record<string, string>;
  cancel_reasons: string[];
};

export type MenuResponse = {
  date: string | null;
  is_open: boolean;
  cutoff: string;
  dates: { date: string; is_open: boolean; mine: DinnerStatus | null }[];
  items: MenuRecipe[];
  total_items: number;
  dinner: Dinner | null;
  can_add: boolean;
};

export type Night = {
  date: string;
  regular: boolean;
  dinner: Dinner | null;
  can_add: boolean;
  menu_live: boolean;
  menu_live_at: string;
  cutoff: string;
};

export type OrderStep = { label: string; at: string; done: boolean; current: boolean };

// ================================================================ v2: chat, profile, staff

export type ChatCard =
  | { type: "proposal"; action_id: number; status: "pending" | "confirmed" | "cancelled"; items: { label: string; reason?: string; image?: string | null }[] }
  | { type: "rate"; dinners: { dinner_id: number; date: string; name: string; image: string }[] }
  | { type: "handoff"; category: string }
  | { type: "offer_handoff" }
  | { type: "profile_saved" }
  | { type: "concluded"; summary: string | null };

/** A dinner shown big on the left of the chat lightbox. */
export type ShowcaseItem = {
  recipe_id: number;
  name: string;
  image: string;
  night: string | null; // ISO date "2027-01-06"
  slot: string | null;
  cuisine: string;
  minutes: number;
  spice: number; // 0..3
  tags: string[];
  allergens: string[];
  blocked: string | null;
  reasons: string[];
  format: "heat" | "kit" | null;
};

/** What the dinners panel beside the chat shows: dinners to browse, dinners to confirm, or confirmed ones. */
export type Showcase = { mode: "browse" | "confirm" | "confirmed"; title: string; action_id: number | null; items: ShowcaseItem[] };

export type ChatMsg = {
  id: number;
  role: "user" | "assistant" | "staff" | "notice";
  text: string;
  data: {
    cards?: ChatCard[];
    showcase?: Showcase;
    type?: string;
    dinners?: { dinner_id: number; date: string; name: string; image: string }[];
  } | null;
  at: string;
};

export type ChatPayload = {
  chat_id: number;
  messages: ChatMsg[];
  ai_enabled: boolean;
  handed_off: boolean;
  /** Older APIs leave these out; treat missing as an open chat. */
  ended?: boolean;
  summary?: string | null;
};

export type TasteProfile = {
  likes: string[];
  dislikes: string[];
  spice_max: number;
  max_cook_minutes: number | null;
  household: string | null;
  notes: string[];
  quiz_done: boolean;
  updated_at: string;
  updated_by: string;
};

export type ProfilePayload = {
  profile: TasteProfile | null;
  chat_summaries: { id: number; date: string; summary: string }[];
  searchable_chunks: number;
  message?: string;
};

export type StaffSession = {
  staff: { name: string; role: string } | null;
  now: string;
  open_handoffs: number;
  ai_enabled: boolean;
};
