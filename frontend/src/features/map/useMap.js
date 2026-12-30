import { useCallback, useEffect, useRef, useState } from 'react';
import 'maplibre-gl/dist/maplibre-gl.css';
import { MAP_STYLE_URL } from '@/lib/constants';
import { deviceTier } from './device-tier';
import { loadMapLibrary, whenIdle } from './load-map-library';

const FLIGHT_MS = 1400;

// A flat map that never tilts or turns: north stays up, and phones have less to draw.
const FLAT = { pitchWithRotate: false, dragRotate: false, maxPitch: 0 };

/**
 * An interactive map that loads itself when the device can afford it.
 * Show it with <MapCanvas view={…}>.
 *
 * `getOptions` returns the MapLibre options this map opens with (center, zoom,
 * padding). It is called when the map is created, so it can read what is only
 * known by then, and must not change between renders.
 *
 *   map     { maplibregl, instance } once markers can be added, else null
 *   status  'loading', 'waiting' (for a tap on `start`), 'ready' or 'failed'
 *   flyTo   move to a place
 */
export function useMap(getOptions) {
  const containerRef = useRef(null);
  const instanceRef = useRef(null);
  const [map, setMap] = useState(null);
  const [status, setStatus] = useState('loading');

  const start = useCallback(async () => {
    setStatus('loading');
    try {
      const maplibregl = await loadMapLibrary();
      // The page may have closed, or the map started, while the library loaded.
      if (!containerRef.current || instanceRef.current) return;

      const { padding, ...options } = getOptions();
      const instance = new maplibregl.Map({
        container: containerRef.current,
        style: MAP_STYLE_URL,
        cooperativeGestures: true,
        ...FLAT,
        ...options,
        ...deviceTier().mapOptions,
      });
      instanceRef.current = instance;
      if (padding) instance.setPadding(padding);
      instance.addControl(new maplibregl.NavigationControl(), 'bottom-right');
      instance.once('load', () => {
        setMap({ maplibregl, instance });
        setStatus('ready');
      });
    } catch (error) {
      console.error('Failed to start the map:', error);
      setStatus('failed');
    }
  }, [getOptions]);

  useEffect(() => {
    const { loadsByItself, idleTimeoutMs } = deviceTier();
    if (loadsByItself) return whenIdle(start, idleTimeoutMs);
    // What the device can afford is only known in the browser, after the first render.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setStatus('waiting');
    return undefined;
  }, [start]);

  useEffect(
    () => () => {
      instanceRef.current?.remove();
      instanceRef.current = null;
    },
    []
  );

  const flyTo = useCallback((place, zoom) => {
    instanceRef.current?.flyTo({
      center: [place.longitude, place.latitude],
      zoom,
      duration: FLIGHT_MS,
      essential: true,
    });
  }, []);

  return { containerRef, map, status, start, flyTo };
}
