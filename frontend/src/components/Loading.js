/** A spinner in the middle of its container, with an optional line saying what is loading. */
export default function Loading({ label }) {
  return (
    <div className="loading-container">
      <div className="spinner" />
      {label && <span>{label}</span>}
    </div>
  );
}
