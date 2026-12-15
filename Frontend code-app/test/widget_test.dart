import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/main.dart';

void main() {
  testWidgets('citizen app opens the public landing page', (tester) async {
    await tester.pumpWidget(const ALaaSApp());

    expect(find.text('Welcome to ALaaS'), findsOneWidget);
    expect(find.text('Login as User'), findsOneWidget);
    expect(find.text('Login as Authority'), findsOneWidget);
    expect(find.text('Legal Assistant'), findsOneWidget);
  });
}
