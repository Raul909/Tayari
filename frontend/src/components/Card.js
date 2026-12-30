/** A bordered block with an optional title, and an optional note beside the title. */
export default function Card({ title, aside, className = '', children }) {
  return (
    <div className={`card ${className}`.trim()}>
      {title && <CardHeader title={title} aside={aside} />}
      {children}
    </div>
  );
}

/** A heading row, for cards that hold more than one section. */
export function CardHeader({ title, aside, className = '' }) {
  return (
    <div className={`card-header ${className}`.trim()}>
      <h2 className="card-title">{title}</h2>
      {aside}
    </div>
  );
}
