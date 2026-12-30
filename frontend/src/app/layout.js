import '@/styles/index.css';
import { ToastProvider } from '@/components/Toast';
import { AuthProvider } from '@/features/account/AuthProvider';
import ConnectionStatus from '@/features/shell/ConnectionStatus';
import { GATE_SCRIPT } from '@/features/shell/gate-script';
import Navbar from '@/features/shell/Navbar';
import { API_BASE } from '@/lib/http';
import { MAP_STYLE_URL } from '@/lib/constants';

export const metadata = {
  title: 'Tayari — Multi-Hazard Early Warning',
  description:
    'Early warning and early action for wherever you are. Tayari scores flood, earthquake, tsunami, volcanic, storm, heat, wildfire, drought and landslide risk for any location on Earth, then explains what to do in your language.',
  keywords:
    'early warning, disaster, flood, earthquake, tsunami, volcano, cyclone, heatwave, wildfire, drought, landslide, hazard alerts, climate',
};

export const viewport = {
  themeColor: '#ffffff',
  width: 'device-width',
  initialScale: 1,
  // Cover notches/rounded corners; we pad with env(safe-area-inset-*) in CSS.
  viewportFit: 'cover',
  // Intentionally no maximumScale/userScalable lock — pinch-zoom stays available
  // for accessibility.
};

// Hosts the first screen depends on. Connecting to them early saves a whole
// connection setup on slow networks. In production the API is on this site's own
// origin (lib/http.js) and needs none.
const TILES_ORIGIN = new URL(MAP_STYLE_URL).origin;
const API_ORIGIN = API_BASE && new URL(API_BASE).origin;

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <head>
        <script dangerouslySetInnerHTML={{ __html: GATE_SCRIPT }} />
        {/* JavaScript switched off: go straight to the version that needs none. */}
        <noscript
          dangerouslySetInnerHTML={{ __html: '<meta http-equiv="refresh" content="0; url=/lite">' }}
        />
        <link rel="manifest" href="/manifest.json" />

        <link rel="preconnect" href={TILES_ORIGIN} crossOrigin="anonymous" />
        <link rel="dns-prefetch" href={TILES_ORIGIN} />
        {API_ORIGIN && <link rel="preconnect" href={API_ORIGIN} crossOrigin="anonymous" />}
      </head>
      <body>
        <AuthProvider>
          <ToastProvider>
            <a href="#main" className="skip-link">
              Skip to content
            </a>
            <noscript>
              <p className="noscript-note">
                This version of Tayari needs JavaScript.{' '}
                <a href="/lite">Use the simple version</a>, which works on any phone.
              </p>
            </noscript>
            <div className="app-layout">
              <Navbar />
              <ConnectionStatus />
              <main id="main" className="app-main">
                {children}
              </main>
            </div>
          </ToastProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
