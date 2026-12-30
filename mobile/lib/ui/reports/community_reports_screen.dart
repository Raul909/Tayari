import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../models/basin.dart';
import '../../models/posted_report.dart';
import '../../providers/api_providers.dart';
import '../../providers/basin_provider.dart';
import '../../services/api/report_api.dart';
import '../theme.dart';
import 'report_card.dart';

/// Live feed of community reports from all basins, with advice threads so
/// coordinators and neighbours can respond with concrete guidance.
class CommunityReportsScreen extends ConsumerStatefulWidget {
  const CommunityReportsScreen({super.key});

  @override
  ConsumerState<CommunityReportsScreen> createState() => _CommunityReportsScreenState();
}

class _CommunityReportsScreenState extends ConsumerState<CommunityReportsScreen> {
  List<PostedReport>? _reports;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final reports = await ref.read(reportApiProvider).latest();
      if (!mounted) return;
      setState(() {
        _reports = reports;
        _error = null;
      });
    } catch (error) {
      if (mounted) setState(() => _error = ReportApi.describeError(error));
    }
  }

  void _replace(PostedReport updated) => setState(() {
    _reports = [
      for (final report in _reports ?? const <PostedReport>[])
        report.id == updated.id ? updated : report,
    ];
  });

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Community reports')),
    body: _content(),
  );

  Widget _content() {
    final error = _error;
    final reports = _reports;
    if (error != null) return _LoadingProblem(error, onRetry: _load);
    if (reports == null) return const Center(child: CircularProgressIndicator());
    if (reports.isEmpty) return const _NoReports();

    final basins = ref.watch(basinsStreamProvider).valueOrNull ?? const <Basin>[];
    final basinNames = {for (final basin in basins) basin.basinId: basin.name};
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.separated(
        padding: const EdgeInsets.all(12),
        itemCount: reports.length,
        separatorBuilder: (_, _) => const SizedBox(height: 10),
        itemBuilder: (_, index) {
          final report = reports[index];
          return ReportCard(
            key: ValueKey(report.id),
            report: report,
            basinName: basinNames[report.basinId] ?? report.basinId,
            onUpdated: _replace,
          );
        },
      ),
    );
  }
}

class _NoReports extends StatelessWidget {
  const _NoReports();

  @override
  Widget build(BuildContext context) => const Center(
    child: Text(
      'No reports yet.\nBe the first to report conditions in your basin.',
      textAlign: TextAlign.center,
      style: TextStyle(color: AppColors.textMuted),
    ),
  );
}

class _LoadingProblem extends StatelessWidget {
  const _LoadingProblem(this.message, {required this.onRetry});

  final String message;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => Center(
    child: Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          message,
          textAlign: TextAlign.center,
          style: const TextStyle(color: AppColors.textSecondary),
        ),
        const SizedBox(height: 12),
        ElevatedButton(onPressed: onRetry, child: const Text('Retry')),
      ],
    ),
  );
}
