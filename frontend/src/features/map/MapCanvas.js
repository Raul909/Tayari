import Icon from '@/components/Icon';

// Set inline because MapLibre's own stylesheet gives this element
// `position: relative`, which would collapse it.
const FILL = { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0, width: '100%' };

/**
 * The box a map from `useMap` is drawn in. `children` float over the map.
 *
 * Until the map is ready a placeholder fills the same box, so the largest thing
 * on the page paints at once and nothing moves when the map appears.
 */
export default function MapCanvas({ view, label, children }) {
  const { containerRef, status, start } = view;
  return (
    <div className="map-container" aria-label={label}>
      <div ref={containerRef} style={FILL} />
      {status !== 'ready' && (
        <div className="map-placeholder">
          <div className="map-placeholder-inner">
            <Placeholder status={status} onStart={start} />
          </div>
        </div>
      )}
      {children}
    </div>
  );
}

function Placeholder({ status, onStart }) {
  if (status === 'waiting') {
    return (
      <>
        <Icon name="map" size={36} className="map-placeholder-icon" />
        <p className="map-placeholder-text">The interactive map uses about 1&nbsp;MB of data.</p>
        <button type="button" className="btn btn-primary btn-sm" onClick={onStart}>
          Load map
        </button>
      </>
    );
  }
  if (status === 'failed') return <span className="map-placeholder-text">Map unavailable</span>;
  return (
    <>
      <div className="spinner" />
      <span className="map-placeholder-text">Loading map…</span>
    </>
  );
}
