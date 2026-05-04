export default function LoadingShimmer({ count = 5 }) {
  return (
    <div className="incidents-list">
      {Array.from({ length: count }).map((_, i) => (
        <div key={i} className="shimmer shimmer-card" />
      ))}
    </div>
  );
}
