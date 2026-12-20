import Link from "next/link";

export default function NotFound() {
  return (
    <div className="mx-auto w-full max-w-[720px] px-4 pt-10 pb-18 sm:px-6">
      <h1 className="mb-4 text-4xl">We couldn&apos;t find that page</h1>
      <Link href="/menu" className="font-semibold">
        See the dinner menu <span aria-hidden>→</span>
      </Link>
    </div>
  );
}
