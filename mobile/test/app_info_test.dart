import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:tayari_mobile/app_info.dart';

void main() {
  test('problem reports name the version that is built', () {
    final version = RegExp(r'^version: (.+)\+', multiLine: true);
    final pubspec = File('pubspec.yaml').readAsStringSync();
    expect(kAppVersion, version.firstMatch(pubspec)!.group(1));
  });
}
