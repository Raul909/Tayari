/** The feeds and agencies an assessment draws on. */
export default function SourceList({ sources }) {
  return (
    <ul className="source-list">
      {sources.map((source) => (
        <li key={source}>{source}</li>
      ))}
    </ul>
  );
}
