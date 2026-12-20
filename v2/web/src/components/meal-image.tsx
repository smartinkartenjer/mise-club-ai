import Image from "next/image";

import { withBase } from "@/lib/base-path";

/** A meal photo (AI-generated illustration, see the footer). Square-ish crops come from object-cover. */
export function MealImage({
  src,
  name,
  className = "",
  sizes = "(max-width: 640px) 100vw, 320px",
  priority = false,
}: {
  src: string;
  name: string;
  className?: string;
  sizes?: string;
  priority?: boolean;
}) {
  return (
    <div className={`relative overflow-hidden bg-line ${className}`}>
      <Image src={withBase(src)} alt={name} fill sizes={sizes} className="object-cover" priority={priority} />
    </div>
  );
}
