import 'package:flutter/material.dart';

import '../services/api_client.dart';
import 'login_user.dart';

class ForgotPasswordScreen extends StatefulWidget {
  const ForgotPasswordScreen({super.key});

  @override
  State<ForgotPasswordScreen> createState() => _ForgotPasswordScreenState();
}

class _ForgotPasswordScreenState extends State<ForgotPasswordScreen> {
  final _usernameController = TextEditingController();
  final _codeController = TextEditingController();
  final _newPasswordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();

  bool _codeRequested = false;
  bool _isLoading = false;
  String? _message;
  String? _errorMessage;

  @override
  void dispose() {
    _usernameController.dispose();
    _codeController.dispose();
    _newPasswordController.dispose();
    _confirmPasswordController.dispose();
    super.dispose();
  }

  Future<void> _requestCode() async {
    if (_usernameController.text.trim().isEmpty) {
      setState(() => _errorMessage = 'Please enter your username.');
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
      _message = null;
    });

    try {
      final response = await ApiClient.post(
        '/password-reset/request',
        authenticated: false,
        body: {'username': _usernameController.text.trim()},
      );

      if (!mounted) return;
      if (response.statusCode == 200) {
        setState(() {
          _codeRequested = true;
          _message =
              'If the account exists, a reset code has been sent to its registered email address.';
        });
      } else {
        setState(() => _errorMessage = 'Unable to request a reset code. Please try again later.');
      }
    } catch (_) {
      if (mounted) {
        setState(() => _errorMessage = 'Unable to connect to the server. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _resetPassword() async {
    if (_codeController.text.trim().isEmpty) {
      setState(() => _errorMessage = 'Please enter the reset code.');
      return;
    }
    if (_newPasswordController.text != _confirmPasswordController.text) {
      setState(() => _errorMessage = 'Passwords do not match.');
      return;
    }
    if (_newPasswordController.text.length < 10) {
      setState(() => _errorMessage = 'Password must contain at least 10 characters.');
      return;
    }

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final response = await ApiClient.post(
        '/password-reset/confirm',
        authenticated: false,
        body: {
          'username': _usernameController.text.trim(),
          'code': _codeController.text.trim(),
          'new_password': _newPasswordController.text,
        },
      );

      if (!mounted) return;
      if (response.statusCode == 200) {
        await ApiClient.clearToken();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Password reset successfully. Please log in again.')),
        );
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(builder: (context) => const UserLoginScreen()),
        );
      } else {
        setState(() {
          _errorMessage = 'Invalid or expired reset code. Request a new code and try again.';
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() => _errorMessage = 'Unable to connect to the server. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
          image: DecorationImage(
            image: AssetImage('images/image.png'),
            fit: BoxFit.cover,
          ),
        ),
        child: Center(
          child: SingleChildScrollView(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Card(
                color: Colors.white.withOpacity(0.9),
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(20),
                ),
                elevation: 10,
                child: Padding(
                  padding: const EdgeInsets.all(20),
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Text(
                        'Reset Password',
                        style: TextStyle(
                          fontSize: 24,
                          fontWeight: FontWeight.bold,
                          color: Colors.purple,
                        ),
                      ),
                      const SizedBox(height: 20),
                      TextField(
                        controller: _usernameController,
                        enabled: !_codeRequested,
                        decoration: const InputDecoration(
                          labelText: 'Username',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      if (!_codeRequested)
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton(
                            onPressed: _isLoading ? null : _requestCode,
                            child: _isLoading
                                ? const CircularProgressIndicator()
                                : const Text('Send Reset Code'),
                          ),
                        ),
                      if (_codeRequested) ...[
                        TextField(
                          controller: _codeController,
                          keyboardType: TextInputType.number,
                          maxLength: 6,
                          decoration: const InputDecoration(
                            labelText: '6-digit reset code',
                            border: OutlineInputBorder(),
                          ),
                        ),
                        const SizedBox(height: 10),
                        TextField(
                          controller: _newPasswordController,
                          obscureText: true,
                          decoration: const InputDecoration(
                            labelText: 'New Password (minimum 10 characters)',
                            border: OutlineInputBorder(),
                          ),
                        ),
                        const SizedBox(height: 10),
                        TextField(
                          controller: _confirmPasswordController,
                          obscureText: true,
                          decoration: const InputDecoration(
                            labelText: 'Confirm New Password',
                            border: OutlineInputBorder(),
                          ),
                        ),
                        const SizedBox(height: 16),
                        SizedBox(
                          width: double.infinity,
                          child: ElevatedButton(
                            onPressed: _isLoading ? null : _resetPassword,
                            child: _isLoading
                                ? const CircularProgressIndicator()
                                : const Text('Reset Password'),
                          ),
                        ),
                        TextButton(
                          onPressed: _isLoading ? null : _requestCode,
                          child: const Text('Resend Code'),
                        ),
                      ],
                      if (_message != null) ...[
                        const SizedBox(height: 12),
                        Text(_message!, style: const TextStyle(color: Colors.green)),
                      ],
                      if (_errorMessage != null) ...[
                        const SizedBox(height: 12),
                        Text(_errorMessage!, style: const TextStyle(color: Colors.red)),
                      ],
                    ],
                  ),
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
