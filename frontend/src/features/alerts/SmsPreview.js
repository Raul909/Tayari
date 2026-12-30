import Card from '@/components/Card';

/** Characters in each part of a long SMS; the rest of the 160 joins the parts together. */
const SMS_PART_LENGTH = 153;

/** The exact text that will be sent. `message` comes from `useHazardAdvisory`. */
export default function SmsPreview({ message }) {
  const { data, loading, failed } = message;
  const text = data?.sms_text;

  return (
    <Card
      title="What they will receive"
      aside={loading && <span className="card-subtitle">Writing…</span>}
    >
      <div className={`sms-preview ${failed ? 'sms-preview--error' : ''}`}>
        {loading && <div className="spinner" />}
        {failed && 'Could not generate a preview.'}
        {!loading &&
          !failed &&
          (text || 'Choose a hazard and a place to see the exact message that will be sent.')}
      </div>

      {text && !failed && (
        <p className="form-hint">
          {text.length} characters — about {Math.ceil(text.length / SMS_PART_LENGTH)} SMS parts.
        </p>
      )}
    </Card>
  );
}
