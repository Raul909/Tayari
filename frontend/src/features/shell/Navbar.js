'use client';

import { useCallback, useEffect, useState } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import Icon from '@/components/Icon';
import UserMenu from '@/features/account/UserMenu';
import FeedbackModal from '@/features/feedback/FeedbackModal';

// A hazard first, never a river basin: basins are a detail of the flood hazard
// and are reached from there.
//
// Icons are for the mobile tab bar only; the desktop bar stays text-only.
const LINKS = [
  { href: '/', label: 'My area', tabLabel: 'Area', icon: 'location_on' },
  { href: '/hazards', label: 'Hazards', icon: 'warning' },
  { href: '/alerts', label: 'Alerts', icon: 'notifications' },
  { href: '/report', label: 'Report', icon: 'photo_camera' },
];

/**
 * Top bar on desktop, top bar plus a bottom tab bar on phones.
 *
 * Four destinations, a feedback button and an account menu do not fit across a
 * 360 px phone, so there the destinations move to a fixed tab bar within reach
 * of a thumb. Nothing is hidden behind a gesture and no label is cut short.
 */
export default function Navbar() {
  const [showFeedback, setShowFeedback] = useState(false);
  const closeFeedback = useCallback(() => setShowFeedback(false), []);
  const pathname = usePathname();

  // Tells the gate script in the root layout that the app started, so it does
  // not offer the simple version to a browser that is merely slow.
  useEffect(() => {
    document.documentElement.setAttribute('data-ready', '1');
  }, []);

  const isActive = (href) => (href === '/' ? pathname === '/' : pathname.startsWith(href));

  return (
    <>
      <nav className="navbar">
        <Link href="/" className="navbar-brand">
          <div className="navbar-title">Tayari</div>
          <div className="navbar-subtitle">Multi-Hazard Early Warning</div>
        </Link>

        <div className="navbar-nav">
          <div className="navbar-links">
            {LINKS.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className={`nav-link ${isActive(link.href) ? 'active' : ''}`}
              >
                {link.label}
              </Link>
            ))}
          </div>

          <button
            type="button"
            onClick={() => setShowFeedback(true)}
            className="nav-link feedback-link"
            title="Provide feedback or report a bug"
            aria-label="Provide feedback"
          >
            <Icon name="chat_bubble" size={18} />
            <span className="feedback-text">Feedback</span>
          </button>
          <UserMenu />
        </div>

        {showFeedback && <FeedbackModal onClose={closeFeedback} />}
      </nav>

      {/* Phone navigation. Hidden above 768px, where the top bar has room. */}
      <nav className="tabbar" aria-label="Main">
        {LINKS.map((link) => (
          <Link
            key={link.href}
            href={link.href}
            className={`tabbar-item ${isActive(link.href) ? 'active' : ''}`}
            aria-current={isActive(link.href) ? 'page' : undefined}
          >
            <Icon name={link.icon} size={22} className="tabbar-icon" />
            <span className="tabbar-label">{link.tabLabel || link.label}</span>
          </Link>
        ))}
      </nav>
    </>
  );
}
