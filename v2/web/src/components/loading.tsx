export function Loading() {
  return (
    <div className="mx-auto w-full max-w-[1240px] px-4 pt-10 sm:px-6" aria-busy="true">
      <div className="mb-4 h-4 w-48 animate-pulse rounded bg-line" />
      <div className="mb-8 h-12 w-96 max-w-full animate-pulse rounded bg-line" />
      <div className="h-64 animate-pulse rounded bg-line/60" />
    </div>
  );
}
