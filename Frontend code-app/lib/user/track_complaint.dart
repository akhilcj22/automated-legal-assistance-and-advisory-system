import 'package:flutter/material.dart';
import 'dart:convert';
import '../services/api_client.dart';

class UserComplaintsPage extends StatefulWidget {
  @override
  _UserComplaintsPageState createState() => _UserComplaintsPageState();
}

class _UserComplaintsPageState extends State<UserComplaintsPage> {
  List complaints = [];
  bool isLoading = true;
  @override
  void initState() {
    super.initState();
    _checkAuthentication();
  }

  Future<void> _checkAuthentication() async {
    final token = await ApiClient.readToken();
    if (token != null && token.isNotEmpty) {
      await fetchComplaints();
    } else if (mounted) {
      setState(() => isLoading = false);
    }
  }

  Future<void> fetchComplaints() async {
    final response = await ApiClient.get('/view_user_complaints');

    if (response.statusCode == 200) {
      setState(() {
        complaints = json.decode(response.body);
        isLoading = false;
      });
    } else {
      setState(() {
        isLoading = false;
      });
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Failed to load complaints. Please try again.')),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('User Complaints'),
      ),
      body: isLoading
          ? const Center(child: CircularProgressIndicator())
          : complaints.isEmpty
              ? const Center(child: Text('No complaints found'))
              : ListView.builder(
                  itemCount: complaints.length,
                  itemBuilder: (context, index) {
                    final complaint = complaints[index];
                    return Card(
                      margin: const EdgeInsets.all(8),
                      child: ListTile(
                        title: Text(complaint['subject']),
                        subtitle: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text("To: ${complaint['to_authority']}"),
                            Text("Status: ${complaint['status']}"),
                            const SizedBox(height: 4),
                            Text("Description: ${complaint['description']}"),
                          ],
                        ),
                      ),
                    );
                  },
                ),
    );
  }
}
