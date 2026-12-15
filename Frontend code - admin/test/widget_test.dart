import 'package:flutter_test/flutter_test.dart';
import 'package:admin_panel/main.dart';

void main() {
  testWidgets('admin app opens the admin landing page', (tester) async {
    await tester.pumpWidget(const AdminPanelApp());

    expect(find.text('Admin Panel'), findsOneWidget);
    expect(find.text('Welcome to the Admin Panel'), findsOneWidget);
    expect(find.text('Login'), findsOneWidget);
  });
}
