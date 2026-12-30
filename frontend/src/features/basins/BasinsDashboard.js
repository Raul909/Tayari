'use client';

import { useCallback, useEffect, useState } from 'react';
import { useToast } from '@/components/Toast';
import MapCanvas from '@/features/map/MapCanvas';
import { useMap } from '@/features/map/useMap';
import { useMarkers } from '@/features/map/useMarkers';
import { fetchReports } from '@/features/reports/reports-api';
import { describeBasin, describeReport } from './basin-markers';
import { fetchBasins } from './basins-api';
import BasinList from './BasinList';
import BasinPanel from './BasinPanel';
import { useBasinForecast } from './useBasinForecast';

const BASIN_ZOOM = 9;

/** East Africa, where all eight basins are. */
const openingMapOptions = () => ({ center: [42, 2], zoom: 5 });

/** The eight individually calibrated rivers, on a map with the community's reports. */
export default function BasinsDashboard() {
  const { basins, loading, error } = useBasins();
  const reports = useReports();
  const [selected, setSelected] = useState(null);
  const [role, setRole] = useState('general');
  const [language, setLanguage] = useState('en');
  const forecast = useBasinForecast(selected, { role, language });
  const mapView = useMap(openingMapOptions);
  const { flyTo } = mapView;

  const select = useCallback(
    (basin) => {
      setSelected(basin);
      // Only the languages spoken along this river are offered.
      setLanguage((current) => (basin.languages.includes(current) ? current : basin.languages[0]));
      flyTo(basin, BASIN_ZOOM);
    },
    [flyTo]
  );

  useMarkers(
    mapView.map,
    basins,
    useCallback((basin) => describeBasin(basin, () => select(basin)), [select])
  );
  useMarkers(mapView.map, reports, describeReport);

  const mapError =
    mapView.status === 'failed' &&
    'The map could not start (WebGL error). Please check your browser settings.';

  return (
    <div className="main-content">
      <MapCanvas view={mapView}>
        <BasinList
          basins={basins}
          loading={loading}
          error={error || mapError}
          selected={selected}
          onSelect={select}
        />
      </MapCanvas>

      {selected && (
        <BasinPanel
          basin={selected}
          forecast={forecast.forecast}
          loading={forecast.loading}
          role={role}
          onRoleChange={setRole}
          language={language}
          onLanguageChange={setLanguage}
          onClose={() => setSelected(null)}
        />
      )}
    </div>
  );
}

function useBasins() {
  const { notify } = useToast();
  const [state, setState] = useState({ basins: [], loading: true, error: null });

  useEffect(() => {
    fetchBasins()
      .then((basins) => setState({ basins, loading: false, error: null }))
      .catch(() => {
        const error =
          'Could not reach the Tayari API. Please check your connection or try again in a moment.';
        setState({ basins: [], loading: false, error });
        notify({ type: 'error', title: 'Connection failed', message: error });
      });
  }, [notify]);

  return state;
}

function useReports() {
  const [reports, setReports] = useState(null);

  useEffect(() => {
    fetchReports()
      .then(setReports)
      .catch(() => {
        /* the map works without them */
      });
  }, []);

  return reports;
}
