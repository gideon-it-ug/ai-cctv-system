import 'dart:async';
import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../models/event.dart';
import '../services/api_service.dart';
import '../services/auth_service.dart';
import '../services/notification_service.dart';
import 'login_screen.dart';

class EventFeedScreen extends StatefulWidget {
  const EventFeedScreen({super.key});

  @override
  State<EventFeedScreen> createState() => _EventFeedScreenState();
}

class _EventFeedScreenState extends State<EventFeedScreen> {
  List<Event> _events = [];
  bool _loading = true;
  String? _error;
  Timer? _timer;

  @override
  void initState() {
    super.initState();
    _loadEvents();
    _timer = Timer.periodic(const Duration(seconds: 5), (_) => _loadEvents());
    NotificationService.eventTick.addListener(_loadEvents);
    _setupPush();
  }

  @override
  void dispose() {
    _timer?.cancel();
    NotificationService.eventTick.removeListener(_loadEvents);
    super.dispose();
  }

  Future<void> _setupPush() async {
    await NotificationService.initialize();
    await NotificationService.registerDevice();
  }

  Future<void> _loadEvents() async {
    try {
      final events = await ApiService.fetchEvents();
      if (!mounted) return;
      setState(() {
        _events = events;
        _loading = false;
        _error = null;
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _error = 'Could not reach backend';
        _loading = false;
      });
    }
  }

  Future<void> _handleLogout() async {
    await NotificationService.unregisterDevice();
    await AuthService.logout();
    if (!mounted) return;
    Navigator.of(context).pushReplacement(
      MaterialPageRoute(builder: (_) => const LoginScreen()),
    );
  }

  Color _typeColor(String type) {
    switch (type) {
      case 'abandoned_object':
        return const Color(0xFFFF4757);
      case 'vehicle':
        return const Color(0xFF4DA3FF);
      case 'animal':
        return const Color(0xFFF5A524);
      case 'license_plate':
        return const Color(0xFFB388FF);
      default:
        return const Color(0xFF3DDC84);
    }
  }

  void _showImage(Event event) {
    if (event.imageUrl == null) return;
    showDialog(
      context: context,
      builder: (_) => Dialog(
        backgroundColor: Colors.black,
        insetPadding: const EdgeInsets.all(12),
        child: InteractiveViewer(
          child: Image.network(
            event.imageUrl!,
            errorBuilder: (_, __, ___) => const Padding(
              padding: EdgeInsets.all(24),
              child: Icon(Icons.image_not_supported, size: 48),
            ),
          ),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: const Color(0xFF12161B),
        title: const Text('🎥 Event Feed'),
        actions: [
          IconButton(
            icon: const Icon(Icons.logout),
            onPressed: _handleLogout,
          ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(child: Text(_error!, style: const TextStyle(color: Colors.redAccent)))
              : _events.isEmpty
                  ? const Center(child: Text('No events yet.'))
                  : RefreshIndicator(
                      onRefresh: _loadEvents,
                      child: ListView.builder(
                        padding: const EdgeInsets.all(12),
                        itemCount: _events.length,
                        itemBuilder: (context, index) {
                          final event = _events[index];
                          final time = DateFormat.yMMMd()
                              .add_jm()
                              .format(DateTime.parse(event.timestamp).toLocal());
                          final lines = <String>[event.detail, time];

                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: ListTile(
                              leading: event.imageUrl != null
                                  ? GestureDetector(
                                      onTap: () => _showImage(event),
                                      child: ClipRRect(
                                        borderRadius: BorderRadius.circular(6),
                                        child: Image.network(
                                          event.imageUrl!,
                                          width: 60,
                                          height: 60,
                                          fit: BoxFit.cover,
                                          errorBuilder: (_, __, ___) =>
                                              const Icon(Icons.image_not_supported),
                                        ),
                                      ),
                                    )
                                  : const Icon(Icons.camera_alt),
                              title: Text.rich(
                                TextSpan(
                                  children: [
                                    TextSpan(
                                      text: event.typeLabel.toUpperCase(),
                                      style: TextStyle(
                                        color: _typeColor(event.eventType),
                                        fontWeight: FontWeight.bold,
                                        fontSize: 12,
                                      ),
                                    ),
                                    TextSpan(text: '  ${event.cameraName}'),
                                  ],
                                ),
                              ),
                              subtitle: Text(lines.join('\n')),
                              isThreeLine: true,
                            ),
                          );
                        },
                      ),
                    ),
    );
  }
}