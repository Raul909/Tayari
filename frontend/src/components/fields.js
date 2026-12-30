/** Labelled form fields. Extra props go to the input itself. */

function Field({ id, label, optional, hint, children }) {
  return (
    <div className="form-group">
      <label className="form-label" htmlFor={id}>
        {label}
        {optional && <span className="form-optional"> (optional)</span>}
      </label>
      {children}
      {hint && <p className="form-hint">{hint}</p>}
    </div>
  );
}

export function TextField({ id, label, optional, hint, type = 'text', onChange, ...input }) {
  return (
    <Field id={id} label={label} optional={optional} hint={hint}>
      <input id={id} type={type} className="form-input" onChange={(event) => onChange(event.target.value)} {...input} />
    </Field>
  );
}

export function TextAreaField({ id, label, optional, hint, className = 'form-textarea', onChange, ...input }) {
  return (
    <Field id={id} label={label} optional={optional} hint={hint}>
      <textarea id={id} className={className} onChange={(event) => onChange(event.target.value)} {...input} />
    </Field>
  );
}

/** `options` is a list of { value, label }. */
export function SelectField({ id, label, options, onChange, ...select }) {
  return (
    <Field id={id} label={label}>
      <select id={id} className="form-select" onChange={(event) => onChange(event.target.value)} {...select}>
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </Field>
  );
}
