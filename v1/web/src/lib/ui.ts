// Shared class names so controls look the same everywhere (style guide: design/v1/00-style-guide.png).
const base =
  "inline-flex items-center justify-center gap-2 rounded-md border-[1.5px] font-medium no-underline transition-colors cursor-pointer " +
  "disabled:cursor-not-allowed disabled:border-transparent disabled:bg-[#e6e4de] disabled:text-[#9a978f]";

const variants = {
  primary: "border-transparent bg-green text-paper hover:bg-green-dark",
  outline: "border-green bg-transparent text-green hover:bg-leaf",
  ghost: "border-line-strong bg-transparent text-ink hover:bg-surface",
};
const sizes = { sm: "px-3.5 py-1.5 text-sm", md: "px-5 py-3", lg: "px-7 py-4 text-lg" };

export function btn(variant: keyof typeof variants = "primary", size: keyof typeof sizes = "md", extra = "") {
  return `${base} ${variants[variant]} ${sizes[size]} ${extra}`;
}

export const linkGreen =
  "font-medium text-green underline underline-offset-4 cursor-pointer bg-transparent border-0 p-0";
export const card = "rounded-md border border-line bg-surface p-7";
export const page = "mx-auto w-full max-w-[1240px] px-4 pt-10 pb-18 sm:px-6";
export const narrow = "mx-auto w-full max-w-[720px] px-4 pt-10 pb-18 sm:px-6";
