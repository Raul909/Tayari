import { useEffect, useRef, useState } from 'react';
import Icon from '@/components/Icon';

/** A photo taken now or chosen from the device. `photo` is a File, or null. */
export default function PhotoField({ photo, onChange }) {
  const input = useRef(null);
  const preview = usePreview(photo);

  function pick(event) {
    const [file] = event.target.files;
    // Cleared so that choosing the same file again still counts as a change.
    event.target.value = '';
    if (file) onChange(file);
  }

  const openPicker = () => input.current.click();

  return (
    <>
      <input
        ref={input}
        type="file"
        accept="image/*"
        capture="environment"
        onChange={pick}
        hidden
        aria-label="Photo of the conditions"
      />
      {preview ? (
        <div>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={preview} alt="Your photo" className="report-photo-preview" />
          <div className="report-photo-actions">
            <button type="button" className="btn btn-ghost btn-sm" onClick={openPicker}>
              Retake
            </button>
            <button type="button" className="btn btn-ghost btn-sm" onClick={() => onChange(null)}>
              Remove
            </button>
          </div>
        </div>
      ) : (
        <button type="button" className="btn btn-ghost report-photo-btn" onClick={openPicker}>
          <Icon name="photo_camera" size={18} /> Take or choose a photo
        </button>
      )}
    </>
  );
}

/** A URL that shows a chosen file, released when it is no longer shown. */
function usePreview(file) {
  const [url, setUrl] = useState(null);

  useEffect(() => {
    if (!file) return undefined;
    const objectUrl = URL.createObjectURL(file);
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setUrl(objectUrl);
    return () => {
      URL.revokeObjectURL(objectUrl);
      setUrl(null);
    };
  }, [file]);

  return url;
}
