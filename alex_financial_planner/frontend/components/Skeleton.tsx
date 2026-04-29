export function SkeletonLine({ className = "" }: { className?: string }) {
  return (
    <div className={`h-4 bg-slate-700 rounded animate-pulse ${className}`} />
  );
}

export function SkeletonCard() {
  return (
    <div className="card space-y-4">
      <SkeletonLine className="w-1/3 h-6" />
      <SkeletonLine className="w-full" />
      <SkeletonLine className="w-5/6" />
      <SkeletonLine className="w-2/3" />
    </div>
  );
}

export function SkeletonTable({ rows = 5 }: { rows?: number }) {
  return (
    <div className="space-y-3">
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex gap-4">
          <SkeletonLine className="w-16" />
          <SkeletonLine className="flex-1" />
          <SkeletonLine className="w-24" />
          <SkeletonLine className="w-20" />
        </div>
      ))}
    </div>
  );
}
