// Written for someone trying to find out if their valley is about to flood.
// "User denied Geolocation" is a fine console message and a poor thing to show
// them. Keyed by GeolocationPositionError.code.
const ERROR_MESSAGES = {
  1: 'Location access was blocked. Allow it in your browser settings, or search for your place instead.',
  2: 'Your location could not be determined. Search for your place instead.',
  3: 'Finding your location took too long. Search for your place instead.',
};

const OPTIONS = { enableHighAccuracy: false, timeout: 12000, maximumAge: 5 * 60 * 1000 };

/** Ask the browser where we are: { latitude, longitude }, or an Error fit to show. */
export function detectLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error('This browser cannot share a location. Search for your place instead.'));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) =>
        resolve({
          latitude: Number(coords.latitude.toFixed(4)),
          longitude: Number(coords.longitude.toFixed(4)),
        }),
      (error) => reject(new Error(ERROR_MESSAGES[error.code] || 'Could not get your location.')),
      OPTIONS
    );
  });
}
