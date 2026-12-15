class Event {
  final int id;
  final String cameraName;
  final String eventType;
  final double confidence;
  final int personCount;
  final String? plateNumber;
  final String? detectedClass;
  final String timestamp;
  final String? imageUrl;

  Event({
    required this.id,
    required this.cameraName,
    required this.eventType,
    required this.confidence,
    required this.personCount,
    this.plateNumber,
    this.detectedClass,
    required this.timestamp,
    this.imageUrl,
  });

  factory Event.fromJson(Map<String, dynamic> json) {
    return Event(
      id: json['id'],
      cameraName: json['camera_name'] ?? 'Unknown',
      eventType: json['event_type'] ?? 'unknown',
      confidence: (json['confidence'] as num?)?.toDouble() ?? 0.0,
      personCount: (json['person_count'] as num?)?.toInt() ?? 0,
      plateNumber: json['plate_number'],
      detectedClass: json['detected_class'],
      timestamp: json['timestamp'],
      imageUrl: json['image'],
    );
  }

  String get typeLabel {
    switch (eventType) {
      case 'person':
        return 'Person';
      case 'vehicle':
        return 'Vehicle';
      case 'animal':
        return 'Animal';
      case 'abandoned_object':
        return 'Abandoned object';
      case 'license_plate':
        return 'Plate';
      case 'motion':
        return 'Motion';
      default:
        return eventType;
    }
  }

  String get detail {
    final pct = '${(confidence * 100).toStringAsFixed(0)}% confidence';
    switch (eventType) {
      case 'person':
        return '$personCount ${personCount == 1 ? 'person' : 'people'} · $pct';
      case 'vehicle':
      case 'animal':
        return '${detectedClass ?? eventType} · $pct';
      case 'license_plate':
        return plateNumber ?? 'Unknown plate';
      case 'abandoned_object':
        return 'Unattended item';
      default:
        return pct;
    }
  }
}