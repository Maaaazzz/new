import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:proofops_ai/main.dart';

void main() {
  testWidgets('ProofOpsApp renders splash screen', (WidgetTester tester) async {
    await tester.pumpWidget(const ProofOpsApp());
    expect(find.text('ProofOps AI'), findsOneWidget);
  });
}
