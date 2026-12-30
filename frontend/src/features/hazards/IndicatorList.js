import Card from '@/components/Card';
import Icon from '@/components/Icon';

const TREND_ICONS = {
  rising: 'trending_up',
  falling: 'trending_down',
  steady: 'trending_flat',
};

/** The measurements behind an assessment. */
export default function IndicatorList({ indicators }) {
  return (
    <Card title="What this is based on">
      <dl className="indicator-list">
        {indicators.map(({ label, value, trend, detail }) => (
          <div className="indicator" key={label}>
            <dt className="indicator-label">{label}</dt>
            <dd className="indicator-value">
              {value}
              {trend && (
                <span className={`indicator-trend indicator-trend--${trend}`}>
                  <Icon name={TREND_ICONS[trend] || TREND_ICONS.steady} size={16} />
                  {trend}
                </span>
              )}
              {detail && <span className="indicator-detail">{detail}</span>}
            </dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}
