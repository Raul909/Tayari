import { BASINS } from '@/lib/constants';

/**
 * The basin closest to a place.
 *
 * The API groups reports by river basin; a reporter should not have to know
 * which one they are in. Degrees are close enough to compare distances.
 */
export function nearestBasin({ latitude, longitude }) {
  const distance = (basin) => (basin.lat - latitude) ** 2 + (basin.lng - longitude) ** 2;
  return Object.values(BASINS).reduce((nearest, basin) =>
    distance(basin) < distance(nearest) ? basin : nearest
  );
}
