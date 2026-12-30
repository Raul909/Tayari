import { useEffect } from 'react';

/**
 * Keeps one marker on the map for each of `items`.
 *
 * `describe` turns an item into { element, popupHtml? }. It must not change
 * between renders: every change of `describe` or `items` redraws the markers.
 */
export function useMarkers(map, items, describe) {
  useEffect(() => {
    if (!map || !items) return undefined;
    const { maplibregl, instance } = map;

    const markers = items.map((item) => {
      const { element, popupHtml } = describe(item);
      const marker = new maplibregl.Marker({ element }).setLngLat([item.longitude, item.latitude]);
      if (popupHtml) {
        marker.setPopup(new maplibregl.Popup({ offset: 10, closeButton: false }).setHTML(popupHtml));
      }
      return marker.addTo(instance);
    });

    return () => markers.forEach((marker) => marker.remove());
  }, [map, items, describe]);
}

/** The element of a marker. MapLibre positions it by its `transform`, so style that on a child. */
export function markerElement(className, title) {
  const element = document.createElement('div');
  element.className = className;
  element.title = title;
  return element;
}
