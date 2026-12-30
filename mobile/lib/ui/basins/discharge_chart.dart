import 'dart:math' show max;

import 'package:fl_chart/fl_chart.dart';
import 'package:flutter/material.dart';

import '../../models/forecast.dart';
import '../theme.dart';

/// How much water the river carried each day, against the flood threshold.
class DischargeChart extends StatelessWidget {
  const DischargeChart(this.forecast, {super.key});

  final Forecast forecast;

  @override
  Widget build(BuildContext context) {
    final series = forecast.dischargeSeries;
    if (series.isEmpty) {
      return const Center(
        child: Text(
          'No discharge data cached yet.\nConnect to the internet to load.',
          textAlign: TextAlign.center,
          style: TextStyle(color: AppColors.textMuted, fontSize: 13),
        ),
      );
    }

    final threshold = forecast.floodThreshold;
    return LineChart(
      LineChartData(
        minY: 0,
        // Room for the highest day and the threshold, with a little to spare.
        maxY: [threshold, ...series].reduce(max) * 1.15,
        gridData: const FlGridData(show: false),
        titlesData: const FlTitlesData(show: false),
        borderData: FlBorderData(show: false),
        extraLinesData: ExtraLinesData(
          horizontalLines: [if (threshold > 0) _thresholdLine(threshold)],
        ),
        lineBarsData: [
          LineChartBarData(
            spots: [
              for (final (day, discharge) in series.indexed) FlSpot(day.toDouble(), discharge),
            ],
            isCurved: true,
            color: AppColors.accent,
            barWidth: 3,
            isStrokeCapRound: true,
            dotData: const FlDotData(show: false),
            belowBarData: BarAreaData(show: true, color: AppColors.accent.withValues(alpha: 0.12)),
          ),
        ],
      ),
    );
  }

  static HorizontalLine _thresholdLine(double threshold) => HorizontalLine(
    y: threshold,
    color: AppColors.riskHigh.withValues(alpha: 0.5),
    strokeWidth: 1.5,
    dashArray: [6, 4],
    label: HorizontalLineLabel(
      show: true,
      alignment: Alignment.topRight,
      style: const TextStyle(color: AppColors.riskHigh, fontSize: 10, fontWeight: FontWeight.w600),
      labelResolver: (_) => 'Flood threshold',
    ),
  );
}
