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
