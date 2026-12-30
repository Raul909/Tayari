import {
  CategoryScale,
  Chart as ChartJS,
  Filler,
  Legend,
  LinearScale,
  LineElement,
  PointElement,
  Tooltip,
} from 'chart.js';
import { Line } from 'react-chartjs-2';

ChartJS.register(CategoryScale, LinearScale, PointElement, LineElement, Filler, Tooltip, Legend);

// Chart.js draws on a canvas, so it takes colours rather than the CSS variables.
const COLORS = {
  river: '#b7562f',
  riverFill: 'rgba(183, 86, 47, 0.08)',
  rangeFill: 'rgba(183, 86, 47, 0.07)',
  flood: '#C0432B',
  warning: '#B0812C',
  title: '#23211c',
  text: '#6b6558',
  axis: '#938c7e',
  grid: 'rgba(35, 33, 28, 0.06)',
  surface: '#ffffff',
  border: '#e5e1d8',
};

const SMALL = { size: 10 };

/** The top and bottom of the likely range: drawn as a band, not named. */
const RANGE_LABELS = ['Max', 'Min'];

const isRange = (label) => RANGE_LABELS.includes(label);

const OPTIONS = {
  responsive: true,
  maintainAspectRatio: true,
  aspectRatio: 1.8,
  interaction: { mode: 'index', intersect: false },
  plugins: {
    legend: {
      display: true,
      position: 'bottom',
      labels: {
        color: COLORS.text,
        font: SMALL,
        boxWidth: 12,
        padding: 10,
        filter: ({ text }) => !isRange(text),
      },
    },
    tooltip: {
      backgroundColor: COLORS.surface,
      titleColor: COLORS.title,
      bodyColor: COLORS.text,
      borderColor: COLORS.border,
      borderWidth: 1,
      cornerRadius: 8,
      padding: 10,
      titleFont: { weight: '600' },
      bodyFont: { size: 12 },
      callbacks: {
        label: ({ dataset, parsed }) =>
          isRange(dataset.label) ? null : `${dataset.label}: ${parsed.y?.toFixed(1)} m³/s`,
      },
    },
  },
  scales: {
    x: {
      grid: { color: COLORS.grid },
      ticks: { color: COLORS.axis, font: SMALL, maxRotation: 45, maxTicksLimit: 8 },
    },
    y: {
      grid: { color: COLORS.grid },
      ticks: { color: COLORS.axis, font: SMALL },
      title: { display: true, text: 'm³/s', color: COLORS.axis, font: SMALL },
    },
  },
};

function curve(label, data, style) {
  return { label, data, pointRadius: 0, tension: 0.3, ...style };
}

/** A dashed horizontal line at one river level. */
function levelLine(label, level, length, style) {
  return { label, data: Array(length).fill(level), fill: false, pointRadius: 0, pointHoverRadius: 0, ...style };
}

function chartData({ data: days, flood_threshold: flood, warning_threshold: warning }) {
  return {
    labels: days.map(({ date }) =>
      new Date(date).toLocaleDateString('en-GB', { day: 'numeric', month: 'short' })
    ),
    datasets: [
      curve('Max', days.map((day) => day.discharge_max), {
        borderColor: 'transparent',
        backgroundColor: COLORS.rangeFill,
        fill: '+1',
      }),
      curve('Min', days.map((day) => day.discharge_min), {
        borderColor: 'transparent',
        backgroundColor: 'transparent',
        fill: false,
      }),
      curve('Discharge (m³/s)', days.map((day) => day.discharge_mean), {
        borderColor: COLORS.river,
        backgroundColor: COLORS.riverFill,
        borderWidth: 2,
        fill: true,
        pointHoverRadius: 4,
        pointHoverBackgroundColor: COLORS.river,
      }),
      levelLine('Flood Threshold', flood, days.length, {
        borderColor: COLORS.flood,
        borderWidth: 1.5,
        borderDash: [6, 4],
      }),
      levelLine('Warning Level', warning, days.length, {
        borderColor: COLORS.warning,
        borderWidth: 1,
        borderDash: [4, 4],
      }),
    ],
  };
}

/** The river's discharge, measured and forecast, against its flood levels. */
export default function ForecastChart({ discharge }) {
  if (!discharge.data.length) {
    return <div className="loading-container">No discharge data available</div>;
  }
  return <Line data={chartData(discharge)} options={OPTIONS} />;
}
