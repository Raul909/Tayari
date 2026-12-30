/** A page's title, with what the page is for below it. */
export default function PageHeader({ title, children }) {
  return (
    <div className="page-header">
      <h1 className="page-title">{title}</h1>
      <p className="page-description">{children}</p>
    </div>
  );
}
