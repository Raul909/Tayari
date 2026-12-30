import { useEffect } from 'react';

/** Calls `onOutside` when the page is pressed anywhere outside `ref`, while `active`. */
export function useOutsideClick(ref, onOutside, active = true) {
  useEffect(() => {
    if (!active) return undefined;
    const onMouseDown = (event) => {
      if (ref.current && !ref.current.contains(event.target)) onOutside();
    };
    document.addEventListener('mousedown', onMouseDown);
    return () => document.removeEventListener('mousedown', onMouseDown);
  }, [ref, onOutside, active]);
}
