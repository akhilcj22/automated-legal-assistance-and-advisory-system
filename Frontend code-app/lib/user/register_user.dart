import 'dart:convert';

import 'package:flutter/material.dart';

import '../services/api_client.dart';
import 'login_user.dart';

class SimpleRegisterScreen extends StatefulWidget {
  const SimpleRegisterScreen({super.key});

  @override
  State<SimpleRegisterScreen> createState() => _SimpleRegisterScreenState();
}

class _SimpleRegisterScreenState extends State<SimpleRegisterScreen> {
  final _fullNameController = TextEditingController();
  final _usernameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmPasswordController = TextEditingController();
  final _verificationCodeController = TextEditingController();

  bool _agreeToTerms = false;
  bool _verificationMode = false;
  bool _isLoading = false;
  String? _pendingUsername;

  @override
  void dispose() {
    _fullNameController.dispose();
    _usernameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _confirmPasswordController.dispose();
    _verificationCodeController.dispose();
    super.dispose();
  }

  void _showMessage(String message) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(content: Text(message)),
    );
  }

  String _responseMessage(httpResponse) {
    try {
      final data = jsonDecode(httpResponse.body);
      if (data is Map<String, dynamic>) {
        return (data['message'] ?? data['error'] ?? 'Request failed').toString();
      }
    } catch (_) {
      // Use a safe fallback for non-JSON server responses.
    }
    return 'Request failed. Please try again.';
  }

  Future<void> registerUser() async {
    final fullName = _fullNameController.text.trim();
    final username = _usernameController.text.trim();
    final email = _emailController.text.trim();
    final password = _passwordController.text;
    final confirmPassword = _confirmPasswordController.text;

    if (fullName.isEmpty || username.isEmpty || email.isEmpty ||
        password.isEmpty || confirmPassword.isEmpty) {
      _showMessage('Please fill all required fields');
      return;
    }
    if (username.length < 6) {
      _showMessage('Username must be at least 6 characters long');
      return;
    }
    final emailRegex = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$');
    if (!emailRegex.hasMatch(email)) {
      _showMessage('Enter a valid email address');
      return;
    }
    if (password.length < 10 || password.length > 128) {
      _showMessage('Password must be between 10 and 128 characters');
      return;
    }
    if (password != confirmPassword) {
      _showMessage('Passwords do not match');
      return;
    }
    if (!_agreeToTerms) {
      _showMessage('You must agree to the terms');
      return;
    }

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/register_user',
        authenticated: false,
        body: {
          'full_name': fullName,
          'username': username,
          'email': email,
          'password': password,
        },
      );
      if (!mounted) return;

      if (response.statusCode == 201 || response.statusCode == 503) {
        setState(() {
          _verificationMode = true;
          _pendingUsername = username;
          _isLoading = false;
        });
        _passwordController.clear();
        _confirmPasswordController.clear();
        _showMessage(_responseMessage(response));
      } else {
        setState(() => _isLoading = false);
        _showMessage(_responseMessage(response));
      }
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to connect to the server. Please try again.');
    }
  }

  Future<void> verifyEmail() async {
    final username = _pendingUsername;
    final code = _verificationCodeController.text.trim();
    if (username == null || !RegExp(r'^\d{6}$').hasMatch(code)) {
      _showMessage('Enter the six-digit verification code');
      return;
    }

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/confirm',
        authenticated: false,
        body: {'username': username, 'code': code},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      if (response.statusCode == 200) {
        _showMessage(_responseMessage(response));
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(builder: (_) => const UserLoginScreen()),
        );
      } else {
        _showMessage(_responseMessage(response));
      }
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to verify your email. Please try again.');
    }
  }

  Future<void> resendVerificationCode() async {
    final username = _pendingUsername;
    if (username == null) return;

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/request',
        authenticated: false,
        body: {'username': username},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      _showMessage(_responseMessage(response));
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to request a new code. Please try again.');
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
                    Text(
                      _verificationMode ? 'Verify Email Address' : 'Register',
                      style: const TextStyle(
                        fontSize: 24,
                        fontWeight: FontWeight.bold,
                        color: Colors.purple,
                      ),
                    ),
                    const SizedBox(height: 12),
                    if (_verificationMode) ...[
                      const Text(
                        'Enter the six-digit code sent to your registered email address. The code expires in 10 minutes.',
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 16),
                      TextField(
                        controller: _verificationCodeController,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        decoration: const InputDecoration(
                          labelText: 'Verification code',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : Column(
                              children: [
                                SizedBox(
                                  width: double.infinity,
                                  child: ElevatedButton(
                                    onPressed: verifyEmail,
                                    child: const Text('Verify Email'),
                                  ),
                                ),
                                TextButton(
                                  onPressed: resendVerificationCode,
                                  child: const Text('Resend verification code'),
                                ),
                              ],
                            ),
                    ] else ...[
                      TextField(
                        controller: _fullNameController,
                        decoration: const InputDecoration(
                          labelText: 'Full Name',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _usernameController,
                        decoration: const InputDecoration(
                          labelText: 'Username',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _emailController,
                        keyboardType: TextInputType.emailAddress,
                        decoration: const InputDecoration(
                          labelText: 'Email',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _passwordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Password (10–128 characters)',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _confirmPasswordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Confirm Password',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Checkbox(
                            value: _agreeToTerms,
                            onChanged: (value) {
                              setState(() => _agreeToTerms = value ?? false);
                            },
                          ),
                          const Expanded(
                            child: Text('Agree to Terms & Conditions'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: registerUser,
                                child: const Text('Register'),
                              ),
                            ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
);
    if (!emailRegex.hasMatch(email)) {
      _showMessage('Enter a valid email address');
      return;
    }
    if (password.length < 10 || password.length > 128) {
      _showMessage('Password must be between 10 and 128 characters');
      return;
    }
    if (password != confirmPassword) {
      _showMessage('Passwords do not match');
      return;
    }
    if (!_agreeToTerms) {
      _showMessage('You must agree to the terms');
      return;
    }

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/register_user',
        authenticated: false,
        body: {
          'full_name': fullName,
          'username': username,
          'email': email,
          'password': password,
        },
      );
      if (!mounted) return;

      if (response.statusCode == 201 || response.statusCode == 503) {
        setState(() {
          _verificationMode = true;
          _pendingUsername = username;
          _isLoading = false;
        });
        _passwordController.clear();
        _confirmPasswordController.clear();
        _showMessage(_responseMessage(response));
      } else {
        setState(() => _isLoading = false);
        _showMessage(_responseMessage(response));
      }
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to connect to the server. Please try again.');
    }
  }

  Future<void> verifyEmail() async {
    final username = _pendingUsername;
    final code = _verificationCodeController.text.trim();
    if (username == null || !RegExp(r'^\d{6}$').hasMatch(code)) {
      _showMessage('Enter the six-digit verification code');
      return;
    }

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/confirm',
        authenticated: false,
        body: {'username': username, 'code': code},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      if (response.statusCode == 200) {
        _showMessage(_responseMessage(response));
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(builder: (_) => const UserLoginScreen()),
        );
      } else {
        _showMessage(_responseMessage(response));
      }
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to verify your email. Please try again.');
    }
  }

  Future<void> resendVerificationCode() async {
    final username = _pendingUsername;
    if (username == null) return;

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/request',
        authenticated: false,
        body: {'username': username},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      _showMessage(_responseMessage(response));
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to request a new code. Please try again.');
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
                    Text(
                      _verificationMode ? 'Verify Email Address' : 'Register',
                      style: const TextStyle(
                        fontSize: 24,
                        fontWeight: FontWeight.bold,
                        color: Colors.purple,
                      ),
                    ),
                    const SizedBox(height: 12),
                    if (_verificationMode) ...[
                      const Text(
                        'Enter the six-digit code sent to your registered email address. The code expires in 10 minutes.',
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 16),
                      TextField(
                        controller: _verificationCodeController,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        decoration: const InputDecoration(
                          labelText: 'Verification code',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : Column(
                              children: [
                                SizedBox(
                                  width: double.infinity,
                                  child: ElevatedButton(
                                    onPressed: verifyEmail,
                                    child: const Text('Verify Email'),
                                  ),
                                ),
                                TextButton(
                                  onPressed: resendVerificationCode,
                                  child: const Text('Resend verification code'),
                                ),
                              ],
                            ),
                    ] else ...[
                      TextField(
                        controller: _fullNameController,
                        decoration: const InputDecoration(
                          labelText: 'Full Name',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _usernameController,
                        decoration: const InputDecoration(
                          labelText: 'Username',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _emailController,
                        keyboardType: TextInputType.emailAddress,
                        decoration: const InputDecoration(
                          labelText: 'Email',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _passwordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Password (10–128 characters)',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _confirmPasswordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Confirm Password',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Checkbox(
                            value: _agreeToTerms,
                            onChanged: (value) {
                              setState(() => _agreeToTerms = value ?? false);
                            },
                          ),
                          const Expanded(
                            child: Text('Agree to Terms & Conditions'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: registerUser,
                                child: const Text('Register'),
                              ),
                            ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
).hasMatch(code)) {
      _showMessage('Enter the six-digit verification code');
      return;
    }

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/confirm',
        authenticated: false,
        body: {'username': username, 'code': code},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      if (response.statusCode == 200) {
        _showMessage(_responseMessage(response));
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(builder: (_) => const UserLoginScreen()),
        );
      } else {
        _showMessage(_responseMessage(response));
      }
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to verify your email. Please try again.');
    }
  }

  Future<void> resendVerificationCode() async {
    final username = _pendingUsername;
    if (username == null) return;

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/request',
        authenticated: false,
        body: {'username': username},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      _showMessage(_responseMessage(response));
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to request a new code. Please try again.');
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
                    Text(
                      _verificationMode ? 'Verify Email Address' : 'Register',
                      style: const TextStyle(
                        fontSize: 24,
                        fontWeight: FontWeight.bold,
                        color: Colors.purple,
                      ),
                    ),
                    const SizedBox(height: 12),
                    if (_verificationMode) ...[
                      const Text(
                        'Enter the six-digit code sent to your registered email address. The code expires in 10 minutes.',
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 16),
                      TextField(
                        controller: _verificationCodeController,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        decoration: const InputDecoration(
                          labelText: 'Verification code',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : Column(
                              children: [
                                SizedBox(
                                  width: double.infinity,
                                  child: ElevatedButton(
                                    onPressed: verifyEmail,
                                    child: const Text('Verify Email'),
                                  ),
                                ),
                                TextButton(
                                  onPressed: resendVerificationCode,
                                  child: const Text('Resend verification code'),
                                ),
                              ],
                            ),
                    ] else ...[
                      TextField(
                        controller: _fullNameController,
                        decoration: const InputDecoration(
                          labelText: 'Full Name',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _usernameController,
                        decoration: const InputDecoration(
                          labelText: 'Username',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _emailController,
                        keyboardType: TextInputType.emailAddress,
                        decoration: const InputDecoration(
                          labelText: 'Email',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _passwordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Password (10–128 characters)',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _confirmPasswordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Confirm Password',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Checkbox(
                            value: _agreeToTerms,
                            onChanged: (value) {
                              setState(() => _agreeToTerms = value ?? false);
                            },
                          ),
                          const Expanded(
                            child: Text('Agree to Terms & Conditions'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: registerUser,
                                child: const Text('Register'),
                              ),
                            ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
);
    if (!emailRegex.hasMatch(email)) {
      _showMessage('Enter a valid email address');
      return;
    }
    if (password.length < 10 || password.length > 128) {
      _showMessage('Password must be between 10 and 128 characters');
      return;
    }
    if (password != confirmPassword) {
      _showMessage('Passwords do not match');
      return;
    }
    if (!_agreeToTerms) {
      _showMessage('You must agree to the terms');
      return;
    }

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/register_user',
        authenticated: false,
        body: {
          'full_name': fullName,
          'username': username,
          'email': email,
          'password': password,
        },
      );
      if (!mounted) return;

      if (response.statusCode == 201 || response.statusCode == 503) {
        setState(() {
          _verificationMode = true;
          _pendingUsername = username;
          _isLoading = false;
        });
        _passwordController.clear();
        _confirmPasswordController.clear();
        _showMessage(_responseMessage(response));
      } else {
        setState(() => _isLoading = false);
        _showMessage(_responseMessage(response));
      }
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to connect to the server. Please try again.');
    }
  }

  Future<void> verifyEmail() async {
    final username = _pendingUsername;
    final code = _verificationCodeController.text.trim();
    if (username == null || !RegExp(r'^\d{6}$').hasMatch(code)) {
      _showMessage('Enter the six-digit verification code');
      return;
    }

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/confirm',
        authenticated: false,
        body: {'username': username, 'code': code},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      if (response.statusCode == 200) {
        _showMessage(_responseMessage(response));
        Navigator.pushReplacement(
          context,
          MaterialPageRoute(builder: (_) => const UserLoginScreen()),
        );
      } else {
        _showMessage(_responseMessage(response));
      }
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to verify your email. Please try again.');
    }
  }

  Future<void> resendVerificationCode() async {
    final username = _pendingUsername;
    if (username == null) return;

    setState(() => _isLoading = true);
    try {
      final response = await ApiClient.post(
        '/email-verification/request',
        authenticated: false,
        body: {'username': username},
      );
      if (!mounted) return;
      setState(() => _isLoading = false);
      _showMessage(_responseMessage(response));
    } catch (_) {
      if (mounted) setState(() => _isLoading = false);
      _showMessage('Unable to request a new code. Please try again.');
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
                    Text(
                      _verificationMode ? 'Verify Email Address' : 'Register',
                      style: const TextStyle(
                        fontSize: 24,
                        fontWeight: FontWeight.bold,
                        color: Colors.purple,
                      ),
                    ),
                    const SizedBox(height: 12),
                    if (_verificationMode) ...[
                      const Text(
                        'Enter the six-digit code sent to your registered email address. The code expires in 10 minutes.',
                        textAlign: TextAlign.center,
                      ),
                      const SizedBox(height: 16),
                      TextField(
                        controller: _verificationCodeController,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        decoration: const InputDecoration(
                          labelText: 'Verification code',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 12),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : Column(
                              children: [
                                SizedBox(
                                  width: double.infinity,
                                  child: ElevatedButton(
                                    onPressed: verifyEmail,
                                    child: const Text('Verify Email'),
                                  ),
                                ),
                                TextButton(
                                  onPressed: resendVerificationCode,
                                  child: const Text('Resend verification code'),
                                ),
                              ],
                            ),
                    ] else ...[
                      TextField(
                        controller: _fullNameController,
                        decoration: const InputDecoration(
                          labelText: 'Full Name',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _usernameController,
                        decoration: const InputDecoration(
                          labelText: 'Username',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _emailController,
                        keyboardType: TextInputType.emailAddress,
                        decoration: const InputDecoration(
                          labelText: 'Email',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _passwordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Password (10–128 characters)',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      TextField(
                        controller: _confirmPasswordController,
                        obscureText: true,
                        decoration: const InputDecoration(
                          labelText: 'Confirm Password',
                          border: OutlineInputBorder(),
                        ),
                      ),
                      const SizedBox(height: 10),
                      Row(
                        children: [
                          Checkbox(
                            value: _agreeToTerms,
                            onChanged: (value) {
                              setState(() => _agreeToTerms = value ?? false);
                            },
                          ),
                          const Expanded(
                            child: Text('Agree to Terms & Conditions'),
                          ),
                        ],
                      ),
                      const SizedBox(height: 16),
                      _isLoading
                          ? const CircularProgressIndicator()
                          : SizedBox(
                              width: double.infinity,
                              child: ElevatedButton(
                                onPressed: registerUser,
                                child: const Text('Register'),
                              ),
                            ),
                    ],
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
